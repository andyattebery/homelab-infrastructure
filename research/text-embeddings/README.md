# Text embeddings: which model, and on which node

Researched and tested 2026-12-15 for Karakeep (v0.36.0), with other uses later. **[M]** measured, and by whom ("here" is this
homelab). **[C]** a vendor's claim. **[I]** inference.

## Answer

`pplx-embed-v1-4b` on `turingpi-rk1-02`'s four Cortex-A76 cores, through llama.cpp, on port 8080
(`ansible/playbook-turingpi-rk1.yaml`, `--tags embeddings`).
- **The family:** Karakeep sends raw text, so the model has to work without a prompt. This is the strongest open family built to.
- **The 4B over the 0.6B:** it met all eight marks set before the test, and the 0.6B met six. It takes 28 s for a page instead of 5,
  in the background.
- **The node:** it has memory and fast cores to spare.
- **The NPU** wasn't worth a conversion for this ("The NPU" below).

## What Karakeep sends

Read from its source at v0.36.0. The endpoint settings and cutoffs are the same from v0.33.1.
- **One vector per bookmark, no chunking:** title, type, tags, summary, description, then up to 3,000 characters of content. One
  user's log shows 1,200–5,000 characters, about 300–1,250 tokens. A long context window buys nothing.
- **A new bookmark is embedded before it is tagged,** so its first text has no tags in it.
- **No prefix or instruction** on the bookmark or the search, and no setting for one.
- **Two fixed cutoffs:** semantic search drops what is under 0.2 cosine. Tag suggestions use bookmarks at 0.5 or more, compared
  bookmark to bookmark.
- **Three search modes:** Keyword, which is the default, Hybrid and Semantic. Only the last two use the vectors. Hybrid merges
  both lists, so a page under the cutoff is still found by its words.
- **60 s per embedding job** by default (`EMBEDDING_JOB_TIMEOUT_SEC`).

## Results on turingpi-rk1-02

llama.cpp v1.1.1, 8-bit GGUFs, four threads on the four A76 cores [M, here, 2026-12-15].
- **Pages:** 40 English Wikipedia articles in ten groups of four related subjects, in Karakeep's format.
- **Searches:** one per page, half questions and half 2–3 keywords, none using a word of the title. Five more were about nothing in
  the set. All were written before the first run.

| | 0.6B | 4B |
|---|---|---|
| One page (635–826 tokens), median | 5.1 s | 28 s |
| 1,017 tokens | 7.5 s | 41 s |
| About 3,200 tokens | 50–52 s | 199 s |
| One search, median | 0.07 s | 0.49 s |
| Its own memory, after the longest text | 1.8 GiB | 5.8 GiB |

Three other models got the same pages and searches on a Mac, since ranking doesn't depend on the machine. "Raw" is how Karakeep sends a
search. "Instructed" puts the instruction in front that those models are trained with:

| | Right page first, of 40 | Right page under 0.2 | Related pairs over 0.5, of 60 | Pages over 0.2 per search, median of 40 | Off-topic searches, best score |
|---|---|---|---|---|---|
| pplx 0.6B, raw | 38 | 3 | 25 | 3 | 0.08–0.12 |
| **pplx 4B, raw** | **39** | **0** | **34** | **4** | **0.11–0.18** |
| Qwen3-Embedding-0.6B, raw | 34 | 0 | 55 | 40 | 0.34–0.45 |
| Qwen3-Embedding-0.6B, instructed | 38 | 0 | 55 | 13.5 | 0.21–0.27 |
| Qwen3-Embedding-4B, raw | 40 | 0 | 41 | 22.5 | 0.22–0.28 |
| Qwen3-Embedding-4B, instructed | 39 | 0 | 41 | 9 | 0.15–0.23 |
| Octen-Embedding-4B, raw | 38 | 0 | 46 | 31 | 0.23–0.32 |
| Octen-Embedding-4B, instructed | 39 | 0 | 46 | 25.5 | 0.20–0.29 |

- **Every model had the right page in its top three, every time.** The three 4Bs tie at putting it first. Forty pages can't separate them.
- **pplx 4B is the one that fits Karakeep's 0.2 cutoff.** A search for something that isn't there finds nothing, and about 4 pages are
  listed instead of 22–31.
- **The 0.6B's two missed marks:** three right pages scored 0.17–0.19, all for 2–3-word searches, and under half the related pairs
  counted as similar.
- **Unrelated pairs over 0.5:** none of 720, except 5 with Qwen3-0.6B.
- **The check that the test can fail:** with the right answers shuffled, no search had its page in the top three.
- **Perplexity's last step makes no difference.** Its own pipeline applies `tanh` and rounds to 8 bits, which llama.cpp doesn't. The
  first page was the same for all 40 searches.
- **The first real run:** 415 bookmarks of 27 to 2,535 tokens took 3 h 19 min, about 29 s each. None failed.
- **The server takes one text at a time.** A Hybrid or Semantic search waits for the page being embedded, up to about 30 s.
- **Time grows faster than length:** three times the text takes nearly five times as long on the 4B.

## Models

**On raw text, most leaders fall apart.** MTEB's code gives Nemotron no prefix on symmetric tasks, which is how Karakeep would call
it. Qwen's figures are with its instructions [M, MTEB results repo]:

| Tasks shared | Nemotron-3-Embed-1B, raw | Qwen3-Embedding-0.6B | Qwen3-Embedding-4B |
|---|---|---|---|
| Clustering (12) | 8.2 | 36.8 | 44.4 |
| Classification (19) | 36.5 | 59.4 | 67.6 |
| Sentence similarity (4) | 40.1 | 70.6 | 83.6 |

- **Nemotron with its prefixes** is the best small retriever: 81.5 on RTEB's 13 private tasks, against 78.4 for
  Qwen3-Embedding-8B and 71.2 for Qwen3-0.6B (recomputed from the raw results).
- **Its 8B copes better raw:** mean reciprocal rank 0.859, against 0.893 with prefixes, over 38 queries [M, openclaw#182842].
- **Qwen3-Embedding without its instruction:** 19 of 40 keyword searches found the right note, against 31 with it. The 8B went from
  33 to 13 [M, gbrain#5691]. Qwen's own estimate is a 1–5% loss [C].

**Models that need no prompt:**

| Model | MMTEB retrieval, 18 tasks [C] | LMEB, 22 tasks [M, one third party] | Real web queries, R@10 [C, Perplexity] |
|---|---|---|---|
| pplx-embed-v1-4b | 69.9 | not run | 16.3 |
| pplx-embed-v1-0.6b | 66.4 | 57.9 | 14.8 |
| Granite-311M-multilingual-r2 | 64.8 | 51.3 | not run |
| BGE-M3 | 56.5 | 50.9 | 11.4 |
| *Qwen3-Embedding-4B, with its instruction* | *70.3* | *53.3* | *11.9* |
| *Qwen3-Embedding-0.6B, with its instruction* | *65.1* | *54.6* | *10.5* |

- The last column is 9,380 real English searches against 7.5 million web pages, on Perplexity's own benchmark.
- **Granite is out on its similarity range:** its card shows 0.68–0.78 for unrelated text, so Karakeep's cutoffs would stop
  filtering.
- **4B against 0.6B:** recall@10 of 0.658, 0.652 and 0.637 against 0.652, 0.641 and 0.618, on three tasks over 5,954 production
  queries. Nemotron-1B led with 0.663, 0.655 and 0.643. Zep ran it as an NVIDIA early-access partner and doesn't say how it
  prompted the models [M, Zep].
- **Similarity range on raw text:** the 0.6B's best hit scored 0.41–0.69 when right and 0.17–0.35 when wrong. Qwen3-0.6B's wrong
  ones scored 0.41–0.59, above Karakeep's 0.2 [M, K. Ryan, 16 searches over 72 documents].

**The model files:**
- `mykor`'s GGUFs of both sizes carry `attention.causal = false` and mean pooling, which llama.cpp reads. `bowang0911`'s conversion
  carries neither ([docker_compose_llama_server](../../ansible/roles/docker_compose_llama_server/README.md), "Embeddings on a CPU").
- The 0.6B at 8-bit matches full precision on nDCG@10 over three sets (0.817, 0.708, 0.901) [M, oneiron#1275, in its own engine]. A
  4-bit ONNX file changed 5 of 36 top-3 results [M, cognee#6829], so stay at 8-bit.

## Hosts

| | `turingpi-rk1-02` | `turingpi-jetson-01` |
|---|---|---|
| Free memory, before this | 13.9 of 16 GB [M, here] | 1,864 MiB beside the voice LLM [M, here, 2026-11-23] |
| Shares it with | Immich ML, on the NPU | Home Assistant's voice LLM, on the same GPU |

- **The Jetson is faster but full.** A 4B reads 610 tokens/s there at 25 W [M, Turing Pi], against 26 here. Running short of memory
  there restarts the voice assistant.
- **`turingpi-rk1-01`'s** fast cores run speech-to-text.
- **8-bit is also the fastest on these cores,** 1.3–1.5 times 4-bit K-quants [M, Turing Pi].

## The NPU

Converting a model for the RK3588's NPU is possible. For Karakeep it isn't worth it, even with Immich's machine learning moved off the
node: it buys speed in the background, not better results. There are two ways in.

**Rockchip's LLM runtime (RKLLM)** works in 8-bit on all three cores. It reads left to right only, which fits Qwen3-Embedding,
Octen-Embedding and harrier. It doesn't fit `pplx-embed` or Nemotron, which read both ways.
- **About twice the CPU's speed.** On RK3588 boards with this node's driver version, Qwen3-0.6B read 281 tokens/s, ±15% [M, anguoyang],
  and a 4B took 16.7 s for 746 tokens [M, KiwiPi]. The CPU here does 143 tokens/s on a 0.6B, and 28 s for such a page on a 4B.
  Rockchip's own table is more optimistic.
- **The candidates tie with pplx 4B** in the table above, and let far more pages over Karakeep's cutoff.
- **It needs two things of our own:** a conversion and a server. Qwen3-Embedding is converted already
  (`happyme531/Qwen3-Embedding-RKLLM`), but its author hasn't tested its precision. `GatekeeperZA/RKLLM-API-Server` has a server to
  start from.

**Rockchip's general toolkit (RKNN)** can take a model that reads both ways. `kev-rk3588-256-fp16` is a Qwen3-0.6B, which is what
`pplx-embed-v1-0.6b` is built on, and Firefly publishes BGE-M3 for the same chip.
- **One text is no faster than on the CPU.** A graph has a fixed length, and a shorter text is padded to it. One NPU core took 413 ms at
  128 tokens, 853 ms at 256 and 4.42 s at 1,024 [M, kev's report]. On a model of the same size, the CPU here takes 5 s for a page and 0.07 s for a
  search.
- **The faster settings gave wrong answers.** All three cores on one text was 1.39 times faster and got 14 of 50 right. 8-bit
  scored 0.38–0.44 in simulation, where that project wanted 0.97, so it was never built [M, kev's report].
- **The 4B** would be about 8 GB at 16-bit, and about 36 s per 1,024 tokens [I].

**For both:**
- **Bulk work is where the NPU would pay:** about twice the CPU's speed with RKLLM, or three texts at once with RKNN, one per core, at about
  2.4 GB of memory each.
- **Immich would have to leave this NPU.** rknn-llm#315 and rknn-toolkit2#384 (driver 0.9.8) report failures and hangs when several
  models run at once.
- **The open-source driver** needs a mainline kernel, and Immich needs the vendor one. It did 45 tokens/s at 3,633 tokens, against 78
  for llama.cpp on the same chip's CPU [M, royalcat].

## Other uses

The server speaks OpenAI's `/v1/embeddings`, so any app with a setting for that address can use it. It reads about 29 tokens/s, which
suits small collections that change slowly: a 100-page PDF is roughly half an hour [I]. Read from each project's docs or source on
2026-12-16; none of these is set up.

| Use | How | Catch |
|---|---|---|
| An MCP client such as Claude searches the bookmarks | Karakeep's own MCP server: `search-bookmarks` with `searchMode` `semantic` or `hybrid` (default `fts`). Needs a Karakeep API key | What it finds goes to the client's model |
| Search a folder of Markdown notes from an MCP client | `knowledge-base-mcp-server`, `EMBEDDING_PROVIDER=openai` and `OPENAI_BASE_URL` | Slow once: about 4 h per 400,000 tokens |
| Long-term memory for Hermes Agent | Its Mem0 plugin in `oss` mode: Strata picks out the facts, this server embeds them (`openai_base_url` in the embedder's settings) | Hermes's egress fence needs an opening, and Mem0 sends telemetry unless `MEM0_TELEMETRY=false` |
| Documents in Open WebUI | Settings, Documents: engine OpenAI, or `RAG_OPENAI_API_BASE_URL` | Changing the model means indexing again |
| Local Deep Research's library | Library, Embedding Settings: an OpenAI-compatible address | Its default, `gte-modernbert-base`, is smaller and already built in |
| Onyx | Its LiteLLM provider, in Index Settings | It runs its own model servers already |

- **One text at a time, in order.** An app that sends a whole batch fills the queue, and Karakeep's Hybrid searches wait behind it, for
  minutes if the batch is large [I]. Index large things when nobody is searching.
- **Text only.** Immich's photo search uses its own picture model.

## What would change the answer

- **Karakeep gains prefix settings:** Nemotron-3-Embed-1B becomes the best retriever that fits.
- **Something much larger than bookmarks needs indexing:** the NPU becomes worth a conversion.
- **The voice LLM leaves the Jetson:** the same model file runs there many times faster [I], with compatible vectors.

## Sources

- **Karakeep v0.36.0:** `embeddingsWorker.ts`, `inference.ts`, `bookmarks.ts`, `tagging.ts`, `bookmark-search.ts`; issues #2991, #3185,
  #3186
- **Models:** [pplx-embed-v1](https://huggingface.co/perplexity-ai/pplx-embed-v1-0.6b) and its
  [paper](https://arxiv.org/abs/2602.11151); [Nemotron 3 Embed](https://huggingface.co/nvidia/Nemotron-3-Embed-1B-BF16) and its
  [paper](https://arxiv.org/abs/2612.02850); [Qwen3-Embedding](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B);
  [Octen-Embedding](https://huggingface.co/Octen/Octen-Embedding-4B);
  [Granite R2](https://huggingface.co/ibm-granite/granite-embedding-311m-multilingual-r2)
- **Benchmarks:** [MTEB results](https://github.com/embeddings-benchmark/results);
  [Zep](https://blog.getzep.com/evaluating-nemotron-3-embed-for-agent-memory/);
  [K. Ryan](https://kirkryan.co.uk/comparing-embedding-models-for-rag-ollama-qwen3-vs-perplexity-pplx-embed-a-side-by-side-evaluation/);
  [gbrain#5691](https://github.com/garrytan/gbrain/issues/5691);
  [openclaw#182842](https://github.com/openclaw/openclaw/issues/182842);
  [oneiron#1275](https://github.com/oneiron-dev/oneiron/pull/1275); [cognee#6829](https://github.com/topoteretes/cognee/pull/6829)
- **Jetson:** [Turing Pi's Orin Nano figures](https://turingpi.com/jetson-orin-nano-8gb-llm-benchmark/)
- **RK3588:** [Turing Pi's RK1 figures](https://turingpi.com/llm-inference-benchmarks-rk3588-gguf-quantization/);
  [royalcat/rocket-inference](https://github.com/royalcat/rocket-inference);
  [kev-rk3588-256-fp16](https://huggingface.co/ylian2025/kev-rk3588-256-fp16), its `REPORT.md`;
  [Firefly's BGE-M3](https://huggingface.co/t-firefly/bge-m3-rknn2-rk3588);
  [Rockchip's LLM benchmark](https://github.com/airockchip/rknn-llm/blob/main/benchmark.md);
  [anguoyang's Qwen3-0.6B](https://huggingface.co/anguoyang/qwen3-0.6b-rkllm-rk3588);
  [KiwiPi's Qwen3.5-4B](https://kiwipi.com/blog/qwen3-5-4b/);
  [GatekeeperZA/RKLLM-API-Server](https://github.com/GatekeeperZA/RKLLM-API-Server);
  [Qwen3-Embedding for RKLLM](https://huggingface.co/happyme531/Qwen3-Embedding-RKLLM);
  [rknn-llm#315](https://github.com/airockchip/rknn-llm/issues/315);
  [rknn-toolkit2#384](https://github.com/airockchip/rknn-toolkit2/issues/384)
- **Other uses:** Karakeep v0.36.0 `apps/mcp/src/bookmarks.ts`;
  [knowledge-base-mcp-server](https://github.com/jeanibarz/knowledge-base-mcp-server); Hermes Agent's
  [memory providers](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/memory-providers.md)
  and [Mem0's plugin](https://github.com/mem0ai/mem0/tree/main/integrations/hermes-plugin-mem0);
  [Open WebUI's settings](https://github.com/open-webui/docs/blob/main/docs/reference/env-configuration.mdx); Local Deep Research's
  [library guide](https://github.com/LearningCircuit/local-deep-research/blob/main/docs/library-and-rag.md);
  [Onyx's index settings](https://docs.onyx.app/admins/advanced_configs/search_configs)
- **llama.cpp v1.1.1:** `tools/server/README.md`, `tools/server/server-context.cpp`, `common/common.cpp`
