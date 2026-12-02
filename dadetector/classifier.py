"""Tiny on-device text classifier: hashed word + character n-grams -> logistic regression.

No pretrained model, no tokenizer files. The model is ~256K int8 weights stored sparsely in
rules/classifier.bin. The Rust core (core/src/classifier.rs) implements byte-for-byte the
same feature hashing, so both give the same probability.

Features for normalised text (engine.normalize):
  tokens  = maximal runs of [alphanumeric | '_' | Devanagari U+0900-U+097F]
  w:<tok>            word unigrams
  b:<tok1> <tok2>    word bigrams
  c:<gram>           character 3-5 grams of "<" + tok + ">"
Each distinct feature -> FNV-1a-32(utf8) % N bucket; binary presence, scaled by 1/sqrt(n).
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

N_BUCKETS = 1 << 18
MAGIC = b"DADC"


def fnv1a32(data: bytes) -> int:
    h = 0x811C9DC5
    for b in data:
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def _is_tok_char(c: str) -> bool:
    return c.isalnum() or c == "_" or "ऀ" <= c <= "ॿ"


def tokenize(norm_text: str) -> list[str]:
    toks, cur = [], []
    for c in norm_text:
        if _is_tok_char(c):
            cur.append(c)
        elif cur:
            toks.append("".join(cur))
            cur = []
    if cur:
        toks.append("".join(cur))
    return toks


def feature_strings(norm_text: str) -> list[str]:
    toks = tokenize(norm_text)
    feats = [f"w:{t}" for t in toks]
    feats += [f"b:{a} {b}" for a, b in zip(toks, toks[1:])]
    for t in toks:
        s = f"<{t}>"
        for n in (3, 4, 5):
            for i in range(len(s) - n + 1):
                feats.append(f"c:{s[i:i + n]}")
    return feats


def feature_indices(norm_text: str) -> list[int]:
    """Sorted distinct bucket indices."""
    return sorted({fnv1a32(f.encode("utf-8")) % N_BUCKETS for f in feature_strings(norm_text)})


class Classifier:
    def __init__(self, weights: list[float], bias: float):
        self.w = weights
        self.bias = bias

    def logit(self, norm_text: str) -> float:
        idx = feature_indices(norm_text)
        if not idx:
            return self.bias
        return self.bias + sum(self.w[i] for i in idx) / math.sqrt(len(idx))

    def prob(self, norm_text: str) -> float:
        z = self.logit(norm_text)
        return 1.0 / (1.0 + math.exp(-z))

    # ------------------------------------------------------------------ file format
    # "DADC" | u8 version=1 | 3 x u8 pad | u32 n_buckets | f32 scale | f32 bias | u32 nnz
    # | nnz x (u32 index, i8 weight)            (little-endian)
    @classmethod
    def load(cls, path: Path) -> "Classifier":
        data = path.read_bytes()
        if data[:4] != MAGIC or data[4] != 1:
            raise ValueError("not a DADC v1 classifier file")
        n, scale, bias, nnz = struct.unpack_from("<IffI", data, 8)
        if n != N_BUCKETS:
            raise ValueError(f"bucket count {n} != {N_BUCKETS}")
        w = [0.0] * n
        off = 24
        for _ in range(nnz):
            i, q = struct.unpack_from("<Ib", data, off)
            w[i] = q * scale
            off += 5
        return cls(w, bias)

    @staticmethod
    def save(path: Path, weights, bias: float) -> tuple[float, int]:
        """Quantise to int8 (symmetric, per-tensor) and write. Returns (scale, nnz)."""
        m = max(abs(float(x)) for x in weights) or 1.0
        scale = m / 127.0
        pairs = [(i, int(round(float(x) / scale))) for i, x in enumerate(weights)]
        pairs = [(i, q) for i, q in pairs if q != 0]
        buf = bytearray(MAGIC + bytes([1, 0, 0, 0]))
        buf += struct.pack("<IffI", N_BUCKETS, scale, float(bias), len(pairs))
        for i, q in pairs:
            buf += struct.pack("<Ib", i, q)
        path.write_bytes(bytes(buf))
        return scale, len(pairs)


_DEFAULT: Classifier | None = None


def default_classifier() -> Classifier | None:
    """Model shipped in rules/classifier.bin (None if it has not been trained yet)."""
    global _DEFAULT
    if _DEFAULT is None:
        from .signals import RULES_PATH

        p = RULES_PATH.parent / "classifier.bin"
        if p.exists():
            _DEFAULT = Classifier.load(p)
    return _DEFAULT
