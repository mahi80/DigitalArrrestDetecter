# Scam-judge benchmark: classifier vs small LLMs

Held-out set: `data/eval.jsonl`, 90 hand-written lines (45 scam, 45 normal) in English, Hinglish and Hindi,
including hard negatives (real police verification, people discussing scams, family money transfers).
It is written separately from the training templates and never trained on.

Run on GitHub Actions CPU runners (4 vCPU), `llm-bench` workflow, December 2026. The LLMs are used
zero-shot with the prompt in `bench/llm_bench.py`, temperature 0.

| Judge | F1 (all) | EN | Hinglish | Hindi | Precision | Recall | Unparsed replies | Latency / line (median) | RAM |
|---|---|---|---|---|---|---|---|---|---|
| **Hashed n-gram classifier (42 KB file)** | **0.86** | 0.82 | 0.94 | 0.83 | 0.82 | 0.91 | 0 | **0.2 ms** (Python) | ~0.3 MB |
| Rules + classifier engine, single line, score ≥ 25 | 0.65 | 0.70 | 0.64 | 0.56 | 0.71 | 0.60 | 0 | 0.4 ms | – |
| Qwen2.5-1.5B-Instruct Q4_K_M (llama.cpp) | 0.61 | 0.67 | 0.59 | 0.53 | 0.71 | 0.53 | 0 | 1.18 s | 2,099 MB |
| Qwen3-0.6B Q8_0 (llama.cpp, /no_think) | 0.60 | 0.50 | 0.68 | 0.59 | 0.56 | 0.64 | 0 | 0.69 s | 922 MB |
| BitNet b1.58 2B4T i2_s (bitnet.cpp) | 0.60 | 0.63 | 0.50 | 0.67 | 0.49 | 0.76 | 20 | 2.74 s | 1,386 MB |
| Qwen2.5-0.5B-Instruct Q4_K_M (llama.cpp) | 0.59 | 0.58 | 0.72 | 0.29 | 0.54 | 0.67 | 32 | 0.43 s | 613 MB |

RAM is the server process's peak RSS (VmHWM), which includes the model, KV cache (2,048-token context) and runtime.

## What this means

- **Ship the classifier, not an LLM, as the always-on judge.** On this task it is more accurate than every
  small LLM tried, ~3,000–10,000x faster, and uses about 1/3,000th of the memory.
- **Zero-shot small LLMs are weak here.** All four land at F1 ≈ 0.6. BitNet and Qwen2.5-0.5B often ignored
  the JSON format (20 and 32 unparsable replies). BitNet's memory advantage on paper (0.4 GB non-embedding)
  did not show end-to-end: 1.4 GB peak, and it was the slowest.
- **The engine's single-line score is lower than the classifier's on purpose.** It is tuned for whole calls
  (stages build up over time) and is conservative on one isolated line.

## Caveats

- The eval set is small (90 lines) and written by one person. The classifier was trained on in-domain
  templates, while the LLMs were zero-shot. A fine-tuned 0.5B model could close the gap, but it would still
  cost ~600 MB and ~0.4 s per line.
- The real next step for accuracy is **real data**: transcripts of reported digital-arrest calls
  (news footage, I4C / bank fraud teams) to replace the templates.
