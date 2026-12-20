# IQ3_S variants of Qwen3.8-Flash-Next on Hugging Face

Researched 2026-11-30, against Strata v0.2.23. **[I]** marks inference.

## Bottom line

- 84 Hugging Face repos hold Qwen3.8-Flash-Next IQ3_S files. Most are byte-identical copies, by the SHA-256 of each
  shard from the Hub API; the rest come down to the models below.
- For media-01's Strata, which runs the Docker image and switches with `strata-model`, two kinds are usable:
  - Strata's two catalog entries;
  - versions with edited weights that keep ISTA-DASLab's GSQ-RCO layout, run as custom builds.
- Variants built from an ordinary llama.cpp quant need a Strata pack built with `iq_pack.py --compat-bf16` from a
  source checkout. The image doesn't do that.
- Every usable one has the same RAM and VRAM footprint as today's IQ3_S.

## In Strata's catalog

| Model | Command | Size | Notes |
| --- | --- | --- | --- |
| ISTA-DASLab GSQ-RCO IQ3_S | `strata-model IQ3_S` | 83.6 GB | Today's model. |
| Swift 1.5 (UkisAI) | `strata-model --family swift IQ3_S` | ~84 GB (the repo holds two IQ3_S sets, 168 GB) | Thinks shorter at about the same quality, and has its own license (docs/MODELS.md). **[I]** IQ3_S is a catalog Swift size: the repo has the files, and MODELS.md says Swift matches the originals' sizes. The script's plan step confirms it. |

## The same layout with edited weights: custom builds

Command: `strata-model --path NAME --hf REPO --include "<the IQ3_S files>"`. Strata reports such files as "not exactly
a build Strata has tested; they have the layout of …" and records them as unverified (`strata_control/models.py`,
`_candidate_by_layout`). **[I]** They load as qwen (or Swift) IQ3_S. That rests on the GSQ-RCO file names, the
identical sizes and the identical second shard. Nothing here has been run.

| Repo | What it is, per its card | IQ3_S | Hub downloads | Likes | Copies |
| --- | --- | ---: | ---: | ---: | ---: |
| `SC117/Qwen3.8-Flash-Next-GSQ-RCO-abliterated-GGUF` | The refusal direction removed from the already-quantized GSQ-RCO file: 144 tensors across all 48 layers swapped. | 83.9 GB | 4.1M | 1,230 | 16 |
| `huihui-ai/Huihui-Qwen3.8-Flash-Next-abliterated-v2-GGUF` | Abliterated with remove-refusals-with-transformers. The IQ3_S sits in `swift-IQ3_S/`, so **[I]** it is built on Swift 1.5. Tagged Strata. Upstream measured this model's UD-Q4_K_XL build on Strata 0.1.64 (DETAILS.md:1644). | 83.7 GB | 1.27M | 323 | 7 |
| `DavidAU/Qwen3.8-Flash-Next-Turbo-Brilliance-50x-Reasoning-Instruct-GSQ-RCO-GGUF` | Weights differ from ISTA's; the card describes prompted reasoning and instruct modes. | 83.6 GB | 409k | 51 | 0 |
| `DavidAU/Qwen3.8-Flash-Next-Abliterated-Uncensored-Turbo-Brilliance-50x-Reasoning-Instruct-GSQ-RCO-GGUF` | The same, on SC117's abliterated file. | 83.9 GB | 210k | 242 | 5 |
| `SC117/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-abliterated-GGUF` | SC117's method applied to Swift 1.5. | 83.6 GB | 290k | 187 | 3 |
| `rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-q8g-GGUF` | Refusals removed by editing the quantized file. HarmBench: 194 of 240 complied, against 6 for the original (its card). | 83.9 GB | 34k | 10 | 0 |
| `rSalone/Qwen3.8-Flash-Next-GSQ-RCO-uncensored-L6-41-GGUF` | A sibling of q8g. | 84.5 GB | 11k | 4 | 0 |
| `slider-meister-pub/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-abliterated-IQ3_S-GGUF` | Another Swift abliteration. | 83.7 GB | 6k | 13 | 0 |

- "Hub downloads" is the API's `downloads` field.
- "Copies" counts other repos with identical IQ3_S files.

## Not with this deployment: they need a manual Strata pack

- `0bserverx/RVN-Qwen3.8-Flash-Next-Abliterated-Uncensored-GGUF` and
  `jimmy31chen/RVN-Qwen3.8-Flash-Next-Abliterated-Uncensored-IQ3_S-Strata`:
  - An ordinary llama.cpp IQ3_S, 88.9 GB.
  - jimmy31chen merges the shards into one file and ships a pack made with `iq_pack.py --compat-bf16` from Strata
    0.1.30. That pack is used with the engine's `--pack` flag, which is the docs/ORCA.md workflow.
  - Upstream ran an "RVN IQ3_S config" (DETAILS.md:1763).
- `jackjusko/Swift-1.5-Flash-Next-Heretic-ReverseEngineer`: ships a pre-built Strata pack, `compat-bf16.json`
  included.
- Ordinary llama.cpp IQ3_S quants:
  - repos: mradermacher's i1 quants (of the base model, of OrcaRouter's Uncensored, of Huihui v1), spiritfather
    cyberneurova, boxrunner, vultr, AesSedai;
  - their size is 88.9 GB, against GSQ-RCO's 83.6;
  - docs/ORCA.md: ordinary quantization "also compresses the hyperconnection, small attention and PLE projections,
    which Strata's kernels read as BF16". **[I]** Each needs the same conversion.

## Skipped

- **Byte-identical copies.**
  - 14 of ISTA's pack. Five of them are named "abliterated-GSQ-RCO-Strata", but their IQ3_S files are the unmodified
    original.
  - 16 of SC117's, 7 of Huihui v2, 5 of DavidAU's abliterated build, 3 of SC117's Swift abliteration, and one each of
    Swift 1.5 and Heretic V2.
  - dsfsfdff's build is SC117's Swift abliteration (its base model) split into 3 shards instead of 2, so its hashes
    differ.
- **Pruned or experimental:** 384Exp, K128/k192 Writing-RP, 512E Compact, gumbel256 Ko-Coder, Coder-320-PLE8, REAP
  Swift, REAM-60Pct, and iq3_s_turbo Starlight. **[I]** Strata's layout match keys on tensor count and expert formats,
  so these would load as something they aren't, or fail.
- **Layout unclear:**
  - dan9070's Swift abliteration with its PLE re-quantized to Q8 (109 GB);
  - tomngdev's 5-shard Swift 1.5 (159 GB).
- **Not models:** a 0.27 GB DFlash2 drafter, a lone PLE shard, and an MTP-head repack.
- **Qwen3-8B repos** the search also returned. That is a different, dense model.

## Notes for media-01

- Each download is ~84 GB. media-01's `data` pool had 201 GB free on 2026-11-30, after a 100 GB expansion: room for
  about two.
- The same-layout repos built on the original share its second shard byte for byte: the ~29 GB lookup table,
  SHA-256 `316b46f3a2db…`. That holds for ISTA, SC117, both DavidAU repos, both rSalone repos and slider-meister.
  Huihui v2 and SC117's Swift build carry their own.

## Open questions

- Does a same-layout custom build load and answer well on media-01? The first `strata-model --hf` run is the test.
  Strata's own advice is "Check a few answers before you rely on them".
- `strata-model` doesn't download only shard 1 and link the shared shard 2 into the folder, which would save ~29 GB per
  variant. That is possible: DOCKER.md says links work "when the links' targets are mounted too, and MODEL is set".
  It is not designed.

## Sources

- Hugging Face Hub API, read 2026-11-30:
  - model search with `filter=gguf`, `search=Qwen3.8-Flash-Next` and `search=Flash-Next`;
  - `filter=base_model:quantized:Qwen/Qwen3.8-Flash-Next`;
  - each repo's `?blobs=true`, for sizes and LFS SHA-256.
- Model cards: SC117, huihui-ai, jimmy31chen, DavidAU (Turbo-Brilliance), jackjusko, rSalone (q8g).
- Strata v0.2.23:
  - docs/MODELS.md, docs/ORCA.md, docs/DOCKER.md;
  - docs/DETAILS.md:1644 and :1763;
  - `terminal/strata_control/models.py` (`_candidate_by_layout`).
