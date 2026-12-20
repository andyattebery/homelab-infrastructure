# LLMs on Hailo accelerators (2026-11-24)

Which LLMs run on a Hailo-8 and on a Hailo-10H, and how fast? Researched 2026-11-24 from Hailo's
product pages, forum, GitHub repos and GenAI Model Zoo, the Raspberry Pi docs, and independent
benchmarks. Nothing was run on any host. **[I]** marks inference.

- [hailo-8.md](hailo-8.md): why the Hailo-8 runs no LLM, what it does run, and the speed ceiling
  if an LLM were forced onto it.
- [hailo-10h.md](hailo-10h.md): the Hailo-10H's model list and speeds (Hailo's and independent),
  custom models, context length, and hardware.

## Bottom line

**Hailo-8: no LLMs.**
- It has no DRAM. Weights live on the chip, and a model that doesn't fit is swapped in from the host
  over PCIe, one context at a time.
- Hailo says it doesn't support LLMs and points to the 10H.
- Two language-adjacent models do run on it:
  - Whisper tiny and base;
  - the vision encoder of Qwen3-VL-2B.
- The only measured autoregressive decoder I found on this chip family is Whisper tiny's, on a
  Hailo-8L. On the chip it is about 12× slower than on a Pi 5's CPU.

**Hailo-10H: only Hailo's prebuilt list, 1B–4B models at about 2–10 tok/s.**
- **The list:** 9 LLMs and 3 VLMs in GenAI Model Zoo v5.5.0. Hailo's decode figures:

  | Model | Decode (tok/s) |
  |---|---|
  | Llama 3.2 1B (fastest) | 9.82 |
  | the 1.5B models | 7.0–8.1 |
  | Gemma 4 E2B | 5.47 |
  | Qwen3-1.7B | 4.72 |
  | Qwen3-4B (8 GB module only) | 2.07 |

- **Context:** every model has a 2048-token context.
- **Your own models:** compiling your own LLM isn't supported. A community compiler exists, but it
  has only been shown working on a 25M-parameter model.
- **Against the Pi's CPU:** independent Pi 5 tests found the Pi's own CPU decodes about twice as fast
  on the same model. The 10H gets to the first token faster on long prompts, uses less power, and
  leaves the CPU idle.
