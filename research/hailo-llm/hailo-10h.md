# Hailo-10H and LLMs (2026-11-24)

Part of [README.md](README.md). Which LLMs run on a Hailo-10H, and how fast? **[I]** marks
inference.

## The chip and how it's sold

- **What it is:** Hailo's generative-AI accelerator.
  - 40 TOPS at INT4, or 20 at INT8.
  - 2.5 W typical.
  - Hailo announced general availability on 2025-07-22.
- **Memory:** unlike the Hailo-8, it has DRAM on the module.
  - Hailo's blog (Jul 2025) says "the entire LLM pipeline is offloaded to the accelerator".
  - It sizes a 1.5B model with a 2K-token KV cache at "approximately 1.2GB of memory when using
    4-bit weights".
- **Sold as:**
  - An M.2 Key M module: 4 or 8 GB LPDDR4/4X, PCIe Gen3 x4, x86 or ARM host, Linux or Windows. The
    product page lists 2242 and 2280 sizes.
  - The Raspberry Pi AI HAT+ 2 for the Pi 5, with 8 GB (released 2026-01-15).
  - The ASUS UGen300, a USB accelerator.

## Which models run

### Hailo's prebuilt models: the only supported path

The list is Hailo's GenAI Model Zoo. Its v5.5.0 release (2026-11-01, HailoRT 5.5.0) has:
- **9 LLMs, from 1B to 4B:**
  - Llama 3.2 1B;
  - at 1.5B: Qwen2, Qwen2.5, Qwen2.5-Coder and DeepSeek-R1-Distill-Qwen;
  - a function-calling Qwen2-1.5B, which is a LoRA adapter;
  - Qwen3 1.7B;
  - Gemma 4 E2B;
  - Qwen3-4B-Instruct-2507.
- **3 VLMs:** Qwen2-VL-2B, Qwen3-VL-2B and Qwen3-VL-4B.
- **Whisper** tiny, base, small and medium.

How to run them:
- C++ and Python APIs cover every model.
- `hailo-ollama`, an Ollama-compatible REST server, covers most of the LLMs, for example `qwen3:4b`
  and `gemma4:e2b`. It also has an OpenAI-compatible `/v1/chat/completions` endpoint.
- Tool calling arrived in v5.5.0, on `/api/chat` and `/v1/chat/completions`:
  - The model's chat template must declare tool support, or the request gets HTTP 400.
  - The server is stateless, so clients resend the full history and the tools list on every
    request.
  - Gemma 4 E2B has no tool calling through hailo-ollama.

The list changes between releases. The release page shows day and month only; the years follow
from the release order.
- **v5.2.0** (2026-01-08) added Llama 3.2 1B and the function-calling Qwen2, and removed Llama 3.2
  3B.
- **v5.3.0** (2026-04-15) added Qwen3-1.7B and Qwen3-VL-2B.
- **v5.5.0** (2026-11-01) added Qwen3-4B, Qwen3-VL-4B, Gemma 4 E2B, Whisper-Medium and tool
  calling.

### Your own model: not supported

- **Hailo staff (Feb 2026):**
  - "For time being only the supported list of models work with hailo-ollama".
  - "For time being the compilation is intended for the regular non GenAI models".
- **Community:** [l-nmch/hailo-10h-llm-compiler](https://github.com/l-nmch/hailo-10h-llm-compiler)
  (Aug 2026, MIT licence).
  - It drives DFC 5.3.0's LLM flow. Its README calls that flow "undocumented" and "the same flow
    Hailo uses internally to produce its official generative-AI HEFs".
  - It is validated end to end on one model, TinyStories-LLaMA2-25M (25M parameters).
  - In its v0.1.0, LLaMA2, Qwen2/2.5, Qwen3 and Mistral checkpoints from 15M to 500M parameters
    compiled and served, but multi-token generation degraded. Later versions report coherent
    generation for the 25M model only.
  - Models with a hidden size of 576 or more (for example Qwen2.5-0.5B) degrade even without the KV
    cache.
  - Its KV cache defaults to 128 tokens and is fixed at compile time.
  - It publishes no speed figures.

**[I]** Running anything outside Hailo's list is a research project for now.

### Context length

- Every LLM and VLM in the zoo has a 2048-token context.
- Hailo's blog (Jul 2025) gives Qwen2-1.5B's KV cache as "2048 tokens (~1536 words)".
- The same blog says context costs memory: "each 1K tokens of context adds additional 256MB in
  Llama2-7B when using 8-bit quantization for activations".
- I found no way to raise the context of a prebuilt model. **[I]** The community compiler fixes its
  KV-cache size at compile time, so a longer context probably needs a recompiled HEF.

## Speeds

### Hailo's figures

These come from GenAI Model Zoo `docs/MODELS.rst`, v5.5.0, read 2026-11-24. The page doesn't state
the host, prompt length or output length. Every row has a context of 2048.

| Model | Scheme | Load (s) | TTFT (s) | Decode (tok/s) | Smallest DRAM |
|---|---|---|---|---|---|
| Llama3.2-1B-Instruct | A8W4 | 3.56 | 0.35 | 9.82 | 2 GB\* |
| Qwen2.5-Coder-1.5B-Instruct | A8W4 | 4.08 | 0.32 | 8.13 | 4 GB |
| Qwen2-1.5B-Instruct | A8W4 | 3.99 | 0.32 | 8.02 | 4 GB |
| DeepSeek-R1-Distill-Qwen-1.5B | A8W4 | 5.57 | 1.45 | 7.59 | 4 GB |
| Qwen2.5-1.5B-Instruct | A8W4 | 5.68 | 0.37 | 7.32 | 4 GB |
| Qwen2-1.5B-Instruct-Function-Calling-v1 | A8W4 | 5.87 | 0.40 | 6.97 | 4 GB\* |
| Gemma4-E2B-Instruct | A16W4 | 12.5 | 0.55 | 5.47 | 4 GB\* |
| Qwen3-1.7B-Instruct | A8W4 | 6.06 | 0.62 | 4.72 | 4 GB |
| Qwen3-4B-Instruct-2507 | A16W4 | 18.23 | 1.53 | 2.07 | 8 GB |
| Qwen2-VL-2B-Instruct (VLM) | A8W4 | 8.0 | 1.01 | 7.13 | 4 GB\* |
| Qwen3-VL-2B-Instruct (VLM) | A16W4 | 8.05 | 1.47 | 4.89 | 4 GB\* |
| Qwen3-VL-4B-Instruct (VLM) | A16W4 | 21.98 | 3.59 | 2.29 | 8 GB |

\* Needs `optimize_memory_on_device` at that DRAM size.

- **Whisper**, from the zoo's "TPS" column:

  | Model | TPS |
  |---|---|
  | Tiny | 47.4 |
  | Base | 25.2 |
  | Small | 10.44 |
  | Medium | 4.44 |

- **Hailo's blog differs slightly.** For Qwen2-1.5B (Jul 2025) it gives 289 ms to first token for 96
  input tokens, 9.45 tok/s, and 2.1 W average.
- **Launch claim against now:**
  - At launch (Jul 2025), EE Times reported Hailo's own demos of "several 2B language and
    multi-modal models", with "a time-to-first-token below 1 second" and "a throughput above 10
    tokens per second".
  - No model in the current zoo reaches 10 tok/s.
  - EE Times also reported that the original 7B / 5 W target "was based on simulation of the same
    silicon".

### Independent measurements (Pi 5 8 GB + AI HAT+ 2)

None of these runs Qwen3 or Gemma 4 on the 10H. I found no independent test of the v5.5.0 models.

**[rs3390/pi5-hailo10h-llm-bench](https://github.com/rs3390/pi5-hailo10h-llm-bench)** (2026-11-23):
- Setup: HailoRT and Model Zoo 5.1.1. `hailo-ollama` on the HAT against Ollama on the CPU.
- Model: Llama 3.2 3B, temperature 0, at most 200 output tokens.

| Prompt | First token, HAT / CPU | Decode, HAT / CPU |
|---|---|---|
| one line | 1.06 s / 0.18 s | 2.65 / 6.57 tok/s |
| paragraph | 1.09 s / 0.66 s | 2.66 / 5.77 tok/s |
| ~400 words | 6.12 s / 14.61 s | 2.66 / 5.26 tok/s |

Pi CPU load was 0.1–0.4% on the HAT runs and 100% on the CPU runs.

**schwab.sh** (2026-01-25): `hailo-ollama`, 15 minutes per model.

| Model | Decode (tok/s) |
|---|---|
| qwen2:1.5b | 8.03 |
| qwen2.5-coder:1.5b | 7.94 |
| deepseek_r1_distill_qwen:1.5b | 6.83 |
| qwen2.5-instruct:1.5b | 6.76 |
| llama3.2:3b | 2.65 |

**Jeff Geerling** (2026-01-15): ran every model Hailo had released, plus the same models on the
Pi's CPU.
- His verdict: "The Pi's built-in CPU trounces the Hailo 10H. The Hailo is only close, really, on
  Qwen2.5 Coder 1.5B."
- The 10H runs at up to 3 W. The Pi's SoC can draw up to 10 W.

**Raspberry Pi blog, written by Hailo** (2026-02-25): a 96-token prefill on Qwen2.5-1.5B (4-bit)
took 2039 ms on the Pi 5's CPU (llama.cpp) and 320 ms on the 10H.

**arXiv 2610.20136** (2026-10-14), Qwen2-VL-2B on a Pi 5. Offloading to the 10H, compared with the
Pi's CPU:
- "cuts energy per generated token by about two-thirds";
- "leaves the host CPU largely free";
- "avoids the thermal throttling that the CPU backend reaches in sustained use".

The 10H's advantages are time to first token on long prompts, power, and leaving the CPU free.
Decode speed is not one of them.

### Easy to misread

**codesota.com** lists Llama 3 8B at 11 tok/s and Phi-2 at 19 tok/s on the 10H.
- Its source is faceofit.com, and the page says the figures were "not independently re-run".
- Neither model is in Hailo's GenAI zoo.

## On a Raspberry Pi

- **The Pi docs install an older release.** They install `hailo-h10-all` with Model Zoo 5.1.1 (read
  2026-11-24).
  - That release predates everything that v5.2.0 to v5.5.0 added: Llama 3.2 1B, Qwen3, Gemma 4 and
    tool calling.
  - The schwab.sh figures above come from that older release. v5.2.0 renamed two of its tags
    (`qwen2.5-instruct:1.5b`, `deepseek_r1_distill_qwen:1.5b`) and removed `llama3.2:3b`.
- **One package per Pi.** `hailo-h10-all` and `hailo-all` (for Hailo-8/8L) "can't co-exist".

## Not covered

- Independent tests of the v5.5.0 models.
- Whether a prebuilt model's 2048-token context can be raised.
- Running two models at once on one module, for example Whisper and an LLM.
- Prices.

## Sources

Hailo:
- [Hailo-10H M.2 module](https://hailo.ai/products/ai-accelerators/hailo-10h-m-2-ai-acceleration-module/)
- [Blog: LLM on Hailo-10H, 2025-07-29](https://hailo.ai/blog/bringing-generative-ai-to-the-edge-llm-on-hailo-10h/)
- [GenAI Model Zoo](https://github.com/hailo-ai/hailo_model_zoo_genai), with its
  [MODELS.rst](https://github.com/hailo-ai/hailo_model_zoo_genai/blob/main/docs/MODELS.rst),
  [CHANGELOG.rst](https://github.com/hailo-ai/hailo_model_zoo_genai/blob/main/docs/CHANGELOG.rst) and
  [releases](https://github.com/hailo-ai/hailo_model_zoo_genai/releases)
- [ASUS UGen300](https://hailo.ai/resources/industries/personal-compute/asus-ugen300-powered-by-hailo-10h-on-device-ai-anywhere/)
- [Forum: Hailo-Ollama Server with bigger model support?](https://community.hailo.ai/t/hailo-ollama-server-with-bigger-model-support/18644)
- [Forum: I compiled an LLM for the hailo-10h](https://community.hailo.ai/t/i-compiled-an-llm-for-the-hailo-10h/19685)

Press:
- [EE Times, 2025-07-22](https://www.eetimes.com/llms-in-2-5-watts-hailo-targets-lower-power-market/)

Raspberry Pi:
- [AI software docs](https://www.raspberrypi.com/documentation/computers/ai.html)
- [When and why you might need the AI HAT+ 2](https://www.raspberrypi.com/news/when-and-why-you-might-need-the-raspberry-pi-ai-hat-plus-2/)

Independent:
- [rs3390/pi5-hailo10h-llm-bench](https://github.com/rs3390/pi5-hailo10h-llm-bench)
- [schwab.sh benchmarks](https://www.schwab.sh/blog/hailo-ai-hat-benchmarks/)
- [Jeff Geerling](https://www.jeffgeerling.com/blog/2026/raspberry-pi-ai-hat-2/)
- [arXiv 2610.20136](https://arxiv.org/abs/2610.20136)
- [l-nmch/hailo-10h-llm-compiler](https://github.com/l-nmch/hailo-10h-llm-compiler)
- [codesota.com](https://www.codesota.com/embedded-ai/hailo-10h-llms)
