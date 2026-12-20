# Hailo-8 and LLMs (2026-11-24)

Part of [README.md](README.md). Which LLMs can run on a Hailo-8, and how fast? **[I]** marks
inference.

## Summary

**None. No LLM runs on a Hailo-8, either officially or in any community attempt I could find.**
- Hailo staff said "the Hailo-8 doesn't support LLMs directly" (Jan 2025). Asked about running a
  larger language model on it, a later reply said "I'm afraid that's not possible" (Mar 2025). Both
  pointed to the Hailo-10H.
- Hailo's generative-AI stack, the GenAI Model Zoo and `hailo-ollama`, requires a Hailo-10H. The
  Raspberry Pi docs title their LLM section "Run LLMs on Raspberry Pi 5 (AI HAT+ 2 only)".
- I found no token rate for any LLM on a Hailo-8. People asked on the forum about Phi-3 mini and
  Llama 3 8B on a Hailo-8/8L, and none of them reported a result.

**Two language-adjacent models do run on it:**
- **Whisper tiny and base** (speech-to-text). Measured on a Hailo-8L with 10 s of audio:
  - The encoder takes ~31 ms.
  - The autoregressive decoder takes 1258 ms on the chip, against 100 ms on the Pi 5's CPU. Hailo's
    compiled decoder has no KV cache.
- **The vision encoder of Qwen3-VL-2B**, listed at 4.59 FPS. The language-model half of that VLM
  still has to run somewhere else.

**The Hailo part that runs LLMs is the Hailo-10H:** see [hailo-10h.md](hailo-10h.md).

## Why a Hailo-8 can't hold an LLM

- **There is no DRAM.**
  - Hailo's product page headline: "26 TOPS Performance with Fully Integrated Memory – No External
    DRAM Required".
  - The product brief: "Does not require external memory".
  - The network runs from on-chip memory. I found no published figure for its size.
- **Models too big for the chip are swapped in over PCIe.** The Dataflow Compiler splits such a
  model into "contexts", which HailoRT loads one at a time.
  - Klaus_Koschinsky, speaking for Hailo in a Hailo-8L thread (Jun 2024): an LLM "would require
    100+ context switches. This would require lot of work and RAM from the host."
  - The same reply on the 10H: it "has a DDR interface and a local DDR memory on the module to free
    the host from the context switch management."
- **Hailo's CTO (Dec 2025):** "if the workload is only vision-related, Hailo-8/8L eliminate
  external memory needs entirely". In the same post: "Generative AI workloads inherently require
  more memory, and systems that run them will continue to rely on external DRAM."
- **The software is split along the same line:**
  - The GenAI Model Zoo lists a "Hailo-10H module" as a prerequisite. Its badge shows HailoRT
    5.5.0.
  - hailo-whisper: "Use DFC v3.x for Hailo-8/8L, or DFC 5.x for Hailo-10H."
  - On a Pi, `hailo-all` (Hailo-8/8L) and `hailo-h10-all` (10H) "can't co-exist".

## What does run on a Hailo-8

### Whisper tiny and base (speech-to-text)

- **hailo-apps support.** The `speech_recognition` app runs `base` and `tiny` on Hailo-8, Hailo-8L
  and Hailo-10H. `tiny.en` runs on the 10H only. It needs HailoRT 4.20+ and uses separate encoder
  and decoder HEFs.
- **What runs where.** Hailo staff (Jan 2026): for Hailo-8, the decoder's embeddings were removed at
  conversion and run on the host CPU. "All the other operators run on the accelerator."
- **Larger Whisper sizes.** Hailo staff (Nov 2025): "For Hailo-8, larger models may be supported,
  but of course the FPS will be limited". The GenAI zoo's Whisper Small and Medium are Hailo-10H
  builds.
- **Speeds.** Hailo publishes none for Hailo-8. The only measurements I found are a community
  benchmark ([ktomanek/edge_whisper](https://github.com/ktomanek/edge_whisper)):
  - Hardware: Hailo-8L on a Pi 5 (16 GB).
  - Test: Whisper tiny, English, 10 s of audio.

| Encoder on | Decoder on | Encoder | Decoder | Total | WER |
|---|---|---|---|---|---|
| Hailo-8L | Pi 5 CPU | 31 ms | 100 ms | 131 ms | 34.7% |
| Hailo-8L | Hailo-8L | 33 ms | 1258 ms | 1291 ms | 34.5% |
| Pi 5 CPU (ONNX) | Pi 5 CPU (ONNX) | 118 ms | 108 ms | 226 ms | 33.6% |
| FasterWhisper int8, CPU only | | | | 1101 ms | 30.7% |

The first row's label in the source reads "ONNX encoder, Hailo decoder". Its location column and the
author's text put the encoder on the Hailo and the decoder on the CPU, and the table above follows
those.

The author's explanation: "Hailo's version of the decoder doesn't support KV caching leading to
significant inefficiencies in every autoregressive decoding step". Whisper's decoder is a small
autoregressive transformer, the same shape as an LLM. On the chip it is about 12× slower than on the
Pi's CPU.

### Qwen3-VL-2B vision encoder

- The GenAI zoo has an "Image Encoders only" table. It lists `Qwen3-VL-2B-vision` as A8W8,
  targeting "Hailo10h, Hailo8", at 4.59 FPS.
  - The table doesn't say which chip the FPS figure comes from.
  - It is the only encoder in the table built for Hailo-8.
- The encoder turns an image into tokens. The 2B language model that reads those tokens has no
  Hailo-8 build. I found no Hailo app that pairs the Hailo-8 encoder with an LLM running on the
  CPU.

## Ceiling if an LLM were forced onto it [I]

Nobody has published a measurement, so this section is arithmetic.
- Take a model bigger than the on-chip memory. With no DRAM, its weights are streamed from host
  RAM.
- Each generated token passes through every layer, so every weight crosses PCIe once per token:

    decode tok/s ≤ PCIe bandwidth ÷ weight bytes

| Link | Line rate | Ceiling per GB of weights |
|---|---|---|
| PCIe Gen3 x4 | ~3.9 GB/s | ~3.9 tok/s |
| PCIe Gen3 x1 (Pi 5 at Gen3) | ~1.0 GB/s | ~1 tok/s |
| PCIe Gen2 x1 (Pi 5 at Gen2) | ~0.5 GB/s | ~0.5 tok/s |

- **Scale:** a 1B-parameter model at 8-bit weights is ~1 GB.
- **Supporting measurement:** a forum post (May 2026, Hailo-8) timed swapping in `resnet_v1_50` at
  ~5.6 ms. The poster says this "aligns closely with the maximum bandwidth of a PCIe Gen3 x4
  connection".
- **What the ceiling leaves out:**
  - compute;
  - host-side context management;
  - the missing KV cache, which the edge_whisper author blames for the 12× decoder slowdown above.
- **For comparison:** the Pi 5's CPU alone decodes Llama 3.2 3B at 5.3–6.6 tok/s (see
  [hailo-10h.md](hailo-10h.md)).

## Easy to misread

Hailo's Hailo-8 product page links a community smart-home add-on that connects to "a Hailo-powered
Ollama server".
- Any such server runs its LLM on a Hailo-10H, since no LLM runs on a Hailo-8.
- Hailo's own Ollama server, `hailo-ollama`, is part of the 10H-only GenAI zoo.

## Not covered

- Whisper timings on a Hailo-8 (non-L). The edge_whisper numbers are from a Hailo-8L.
- Which chip the 4.59 FPS figure for the Qwen3-VL-2B encoder was measured on.
- The size of the Hailo-8's on-chip memory. I found no published figure.

## Sources

Hailo:
- [Product page](https://hailo.ai/products/ai-accelerators/hailo-8-ai-accelerator/)
- [Product brief, 04/23](https://hailo.ai/wp-content/uploads/2023/12/hailo8_product_brief_3.23.pdf)
- [CTO blog on DRAM, 2025-12-30](https://hailo.ai/blog/dram-shortage-in-edge-ai-doing-more-with-less/)
- [GenAI Model Zoo](https://github.com/hailo-ai/hailo_model_zoo_genai) and its
  [MODELS.rst](https://github.com/hailo-ai/hailo_model_zoo_genai/blob/main/docs/MODELS.rst)
- [hailo-apps speech_recognition](https://github.com/hailo-ai/hailo-apps/blob/main/hailo_apps/python/standalone_apps/speech_recognition/README.md)
- [hailo-whisper](https://github.com/hailocs/hailo-whisper)

Hailo community forum:
- [Running local LLM using Hailo-8L](https://community.hailo.ai/t/running-local-llm-using-hailo-8l/1093)
- [Convert a language model from onnx to hef](https://community.hailo.ai/t/convert-a-language-model-from-onnx-to-hef/8495)
- [Hailo-8 M.2 for text and speech inference](https://community.hailo.ai/t/inquiry-about-hailo-8-m-2-capabilities-for-text-and-speech-inference/12625)
- [Whisper ASR pipeline](https://community.hailo.ai/t/automatic-speech-recognition-pipeline-with-whisper-model/13127), with
  [page 2](https://community.hailo.ai/t/automatic-speech-recognition-pipeline-with-whisper-model/13127?page=2)
- [Context switching latency](https://community.hailo.ai/t/context-switching-latency-on-hailo-10h/19342)

Raspberry Pi:
- [AI software docs](https://www.raspberrypi.com/documentation/computers/ai.html)

Independent:
- [ktomanek/edge_whisper](https://github.com/ktomanek/edge_whisper)
