# Strata standard benchmark: NVIDIA RTX A4000

Protocol `strata-qwen38-thinking-v1-draft.1` (draft), run `20261207T215413Z-9b2aad42`, started 2026-12-07T21:54:13Z. **Status: complete.**

## Hardware and software

- GPU: NVIDIA RTX A4000 (16.0 GiB dedicated)
- CPU: Intel(R) Xeon(R) W-2133 CPU @ 3.60GHz; RAM: 127.7 GiB
- Storage of the model files: ssd Samsung SSD 870 EVO 1TB (sata)
- OS: Windows 10.0.26100; drivers: gpu-driver 597.30; runtime: cuda 13.2
- Strata commit: `e654c31512de7dce66cd767c210ffb28d8e26fb9`; engine 0.1.76; release build

## Model and configuration

- Model: qwen4-35b-a3b-ud-q4_k_xl; quantization UD-Q4_K_XL; revision not measured; source revision not measured
- Files: `Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf` `c70ce391c1a6bb46...`; `Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf` `419b93856e79a6f2...`
- Context 1048576 tokens; server capacity 1 slot(s)
- Sampling: temperature 1.0, top_p 0.95, top_k 20, min_p 0.0, presence_penalty 0.0, repetition_penalty 1.0, reasoning_effort xhigh; thinking on, preserved
- Engine options: `config.json`; chat template: `provenance/chat_template.jinja`

## Results

| Case | Prompt tok/s | Decode tok/s | TTFT s | First answer s | Total s | Capped |
| --- | --- | --- | --- | --- | --- | --- |
| short | n/a | 104.2 (91.2-106.9) n=3 | 0.53 (0.25-1.62) n=3 | not measured | 6.1 (5.0-6.5) n=3 | 3/3 |
| prompt-4k | 2514.7 (2496.3-2572.3) n=3 | 96.7 (82.8-100.2) n=3 | 1.66 (1.61-1.67) n=3 | not measured | 7.0 (6.8-7.8) n=3 | 3/3 |
| prompt-16k | 2823.5 (2771.6-2882.8) n=3 | 100.8 (79.9-103.7) n=3 | 5.84 (5.74-5.95) n=3 | not measured | 10.9 (10.9-12.1) n=3 | 3/3 |

Sanity checks: **10 of 12**.

| Case | Result | Reason |
| --- | --- | --- |
| I2 | fail | the answer is not one strict JSON value (Expecting value: line 1 column 1 (char 0)) |

## Failures, exclusions and limitations

- No request failed.
- The server had answered no request before this run (a freshly loaded engine).
