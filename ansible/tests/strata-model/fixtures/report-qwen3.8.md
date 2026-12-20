# Strata standard benchmark: NVIDIA RTX A4000

## Results

Protocol `strata-qwen38-thinking-v1-draft.1` (draft), run `20261209T163719Z-94f63b38`, started 2026-12-09T16:37:19Z. **Status: complete.**
- GPU: NVIDIA RTX A4000 (16.0 GiB dedicated)
- OS: Ubuntu 24.04.5 LTS 7.0.0-44-generic; drivers: gpu-driver 595.112.07; runtime: cuda 13.2
- Strata commit: `209be8e612f987e3f1ccb76f74e2dd16368106eb`; engine 0.1.73; release build
- Model: qwen3.8-flash-next-iq3_s; quantization IQ3_S; revision not measured; source revision not measured
- Files: `Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S-00001-of-00002.gguf` `4c1eb2ceb4915e11...`; `Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S-00002-of-00002.gguf` `316b46f3a2dbd68c...`
- Context 131072 tokens; server capacity 1 slot(s)
- Sampling: temperature 1.0, top_p 0.95, top_k 20, min_p 0.0, presence_penalty 0.0, repetition_penalty 1.0, reasoning_effort xhigh; thinking on, preserved
| short | n/a | 53.8 (47.5-55.3) n=3 | 0.63 (0.49-0.67) n=3 | 2.05 (2.01-4.04) n=3 | 7.2 (7.2-8.0) n=3 | 0/3 |
| prompt-4k | 1466.0 (1431.1-1467.4) n=3 | 47.3 (45.8-49.0) n=3 | 2.83 (2.83-2.90) n=3 | not measured | 13.6 (13.3-14.1) n=3 | 3/3 |
| prompt-16k | 1707.7 (1675.1-1776.4) n=3 | 47.8 (43.9-49.7) n=3 | 9.64 (9.28-9.83) n=3 | 15.84 (15.84-15.84) n=1 | 20.5 (19.9-20.9) n=3 | 3/3 |
Sanity checks: **12 of 12**.
corpus `e75eff8b9feea04f...`
- No request failed.
- The server had answered no request before this run (a freshly loaded engine).
