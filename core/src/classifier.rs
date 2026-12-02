//! Tiny hashed n-gram logistic-regression classifier. Mirrors `dadetector/classifier.py`
//! exactly (same tokeniser, same FNV-1a hashing, same int8 weights), see that file for the
//! feature definition and file format.

pub const EMBEDDED_MODEL: &[u8] = include_bytes!("../../rules/classifier.bin");
pub const N_BUCKETS: u32 = 1 << 18;

#[derive(Debug)]
pub struct Classifier {
    weights: Vec<i8>, // dense, N_BUCKETS bytes = 256 KB
    scale: f64,
    bias: f64,
}

fn fnv1a32(data: &[u8]) -> u32 {
    let mut h: u32 = 0x811C_9DC5;
    for &b in data {
        h ^= b as u32;
        h = h.wrapping_mul(0x0100_0193);
    }
    h
}

fn is_tok_char(c: char) -> bool {
    c.is_alphanumeric() || c == '_' || ('\u{0900}'..='\u{097F}').contains(&c)
}

pub fn tokenize(norm: &str) -> Vec<String> {
    let mut toks = Vec::new();
    let mut cur = String::new();
    for c in norm.chars() {
        if is_tok_char(c) {
            cur.push(c);
        } else if !cur.is_empty() {
            toks.push(std::mem::take(&mut cur));
        }
    }
    if !cur.is_empty() {
        toks.push(cur);
    }
    toks
}

/// Sorted, distinct bucket indices for already-normalised text.
pub fn feature_indices(norm: &str) -> Vec<u32> {
    let toks = tokenize(norm);
    let mut idx: Vec<u32> = Vec::with_capacity(toks.len() * 12);
    let mut buf = String::new();
    let push = |s: &str, idx: &mut Vec<u32>| idx.push(fnv1a32(s.as_bytes()) % N_BUCKETS);
    for t in &toks {
        buf.clear();
        buf.push_str("w:");
        buf.push_str(t);
        push(&buf, &mut idx);
    }
    for w in toks.windows(2) {
        buf.clear();
        buf.push_str("b:");
        buf.push_str(&w[0]);
        buf.push(' ');
        buf.push_str(&w[1]);
        push(&buf, &mut idx);
    }
    for t in &toks {
        let chars: Vec<char> = std::iter::once('<').chain(t.chars()).chain(std::iter::once('>')).collect();
        for n in 3..=5 {
            if chars.len() < n {
                continue;
            }
            for win in chars.windows(n) {
                buf.clear();
                buf.push_str("c:");
                buf.extend(win.iter());
                push(&buf, &mut idx);
            }
        }
    }
    idx.sort_unstable();
    idx.dedup();
    idx
}

#[derive(Debug)]
pub struct ModelError(pub String);

impl std::fmt::Display for ModelError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "invalid classifier model: {}", self.0)
    }
}

impl std::error::Error for ModelError {}

impl Classifier {
    pub fn from_bytes(data: &[u8]) -> Result<Self, ModelError> {
        let err = |m: &str| ModelError(m.to_string());
        if data.len() < 24 || &data[..4] != b"DADC" || data[4] != 1 {
            return Err(err("bad header"));
        }
        let u32_at = |o: usize| u32::from_le_bytes(data[o..o + 4].try_into().unwrap());
        let f32_at = |o: usize| f32::from_le_bytes(data[o..o + 4].try_into().unwrap());
        let n = u32_at(8);
        if n != N_BUCKETS {
            return Err(err("bucket count mismatch"));
        }
        let scale = f32_at(12) as f64;
        let bias = f32_at(16) as f64;
        let nnz = u32_at(20) as usize;
        if data.len() < 24 + nnz * 5 {
            return Err(err("truncated"));
        }
        let mut weights = vec![0i8; n as usize];
        for k in 0..nnz {
            let o = 24 + k * 5;
            let i = u32_at(o) as usize;
            if i >= weights.len() {
                return Err(err("index out of range"));
            }
            weights[i] = data[o + 4] as i8;
        }
        Ok(Self { weights, scale, bias })
    }

    pub fn embedded() -> Self {
        Self::from_bytes(EMBEDDED_MODEL).expect("embedded classifier.bin must be valid")
    }

    pub fn logit(&self, norm: &str) -> f64 {
        let idx = feature_indices(norm);
        if idx.is_empty() {
            return self.bias;
        }
        let s: f64 = idx.iter().map(|&i| self.weights[i as usize] as f64 * self.scale).sum();
        self.bias + s / (idx.len() as f64).sqrt()
    }

    pub fn prob(&self, norm: &str) -> f64 {
        1.0 / (1.0 + (-self.logit(norm)).exp())
    }
}
