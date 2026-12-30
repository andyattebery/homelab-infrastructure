# Qwen4-35B-A3B on media-01's Strata

Researched 2026-12-10, against Strata v0.2.29, and measured on media-01 the same day. **[I]** marks inference.

**The questions:**
- How fast and how good is Qwen4 on media-01's RTX A4000, against the Qwen3.8-Flash-Next IQ3_S it runs today?
- Is it worth deploying, and how should the two be switched?

## Bottom line

- **Worth it as a second model, not as the replacement.**
  - On this card it writes 2× as fast and reads prompts 1.6× to 1.8× as fast.
  - It takes 1M tokens at once, against 256K, and recalls long conversations better.
  - Nobody who tested both on everyday tasks measured a difference.
  - It is clearly worse at coding and hard reasoning.
- **Run the UD-Q4_K_XL build with a 1M window.** None of the builds worth running fits the card whole, and speed falls
  slowly as they grow. This is the size where growing stops bringing them closer to the full-size model.
- **`strata-model qwen4` and `strata-model qwen3.8` switch between them** on media-01.
- **Strata loses some of Qwen4's tool calls.** Hermes asks again by itself. Other agents may stop mid-task.

## The two models

| | Qwen3.8-Flash-Next IQ3_S | Qwen4-35B-A3B UD-Q4_K_XL |
| --- | ---: | ---: |
| Parameters (active per token) | 125B (6B) | 35B (3B) |
| Weights + n-gram table | 54.8 + 28.8 GB | 24.7 + 11.5 GB |
| Disk, once Strata has prepared it | 84 GB | about 66 GB |
| Largest window it was trained for | 256K | 1M |
| Window here | 256K | 1M |
| Experts on the A4000 | 4,341 of 24,576 | 4,463 of 10,240 |
| RAM for experts and conversation | 54 GB | ~33 GB |

Qwen released Qwen4-35B-A3B on 2026-12-03. Strata has run it since 0.2.26 (2026-12-04), and runs no other Qwen4 model.

## Speed

**Measured on media-01 on 2026-12-10:** one run of Strata's standard benchmark each, on Strata 0.2.29 and a freshly loaded
engine. Qwen4 had its 1M window. Flash-Next had 128K, where it has had 256K since 2026-12-11. Each figure is the median of
three.

| | Flash-Next IQ3_S | Qwen4 UD-Q4_K_XL | |
| --- | ---: | ---: | ---: |
| Writing, short prompt | 54 tok/s | 118 tok/s | 2.2× |
| Writing, 4K prompt | 53 tok/s | 105 tok/s | 2.0× |
| Writing, 16K prompt | 52 tok/s | 106 tok/s | 2.0× |
| Reading a 4K prompt | 1,475 tok/s | 2,592 tok/s | 1.8× |
| Reading a 16K prompt | 1,722 tok/s | 2,800 tok/s | 1.6× |
| Wait for the first word, 16K prompt | 9.6 s | 5.9 s | |

- **Neither run had a failed request.** Qwen4 passed 11 of the 12 sanity checks, Flash-Next all 12.
- **Qwen4 is as fast here as on another RTX A4000,** which wrote at 112, 104 and 103 tok/s with a 64K window and its n-gram
  table in RAM ([#8710]). media-01 has a 1M window and the table on its SSD, so neither costs any speed that shows.
- **Flash-Next is no slower on 0.2.29.** Its engine is the same one, 0.1.73. Its eight runs before the upgrade wrote at 56,
  49 and 51 tok/s, with Strata's profiling on, which slows writing a little.
- **On everyday prompts Qwen4 also uses fewer tokens:** 854 against 1,910 in one test with thinking on ([#9243]), 921
  against 1,299 in another ([note.com]). On Artificial Analysis's hard set it used 12% more.

## Quality

Each row is one tester's result for both models.

| Test | Qwen4 | Flash-Next | Tester |
| --- | ---: | ---: | --- |
| **Everyday:** 550 mixed tasks | 92.7% | 93.2% | [#9243] |
| 79 coding and agent tasks | 76 | 75 | [RX 9070 XT report] |
| 250 questions: science, math, instructions | 218 | 223 | [note.com] |
| **Long context:** recall at 16K-256K | 98% | 91% | [#9243] |
| **Coding and hard reasoning:** LiveCodeBench v6 | 71.2 | 86.9 | ISTA-DASLab |
| GPQA Diamond | 87.5 | 92.9 | ISTA-DASLab |
| 42 LiveCodeBench problems | 26 | 37 | [#7950] |
| 903 short coding problems, thinking off | 718 | 761 | [#7950] |
| Artificial Analysis index | 24.7 | 28.5 | Artificial Analysis |
| FrontierCode 2.0 | 16.1 | 27.1 | Artificial Analysis |
| **Agents:** DeepSWE 1.1 | 61.8 | 58.7 | Qwen |
| AutomationBench | 57.9 | 55.9 | Artificial Analysis |
| Terminal-Bench 4.1 | 21.2 | 24.2 | Artificial Analysis |
| APEX Agents 1.1 | 59.0 | 61.0 | Mercor |

Qwen4 is UD-Q4_K_XL in the [#9243] and [#7950] rows, and GSQ-RCO-IQ3_XXS in ISTA-DASLab's. Flash-Next is media-01's
exact build only in ISTA-DASLab's. The rest are other builds, or the full-size models.

- **Everyday work:** too close to call.
- **Long conversations: Qwen4.** Flash-Next's misses were mostly about the latest of several changed values: 42% right,
  against 100%. A personal assistant gets that kind of question.
- **Coding and hard reasoning: Flash-Next.** The gap is widest on hard code, but short problems show it too.
- **Agent benchmarks** split two each way.

## The 1M window

**It's a real advantage over Flash-Next, and it costs no speed that shows.**

- **Recall holds up.** In a long-text test, this build got 94% to 100% at every length, 97% at 1M tokens included
  ([#9243]). Flash-Next got 91% at each, up to its 256K limit.
- **Hermes chats can run almost three times as long.** By default Hermes summarizes a chat at 197K tokens with a 256K
  window, and at 524K with a 1M one.
- **On the card it takes 1.3 GiB more than a 128K window.** The conversation itself is kept in RAM (10.3 GiB), which
  media-01 can spare with Qwen4 loaded. Its index is on the card. So 4,463 of the 10,240 experts fit there, where 128K
  would leave room for about 5,100 [I].
- **A very long chat is slow to start.** Reading 500K tokens takes about 4 minutes, and 1M about 9 [I]. After that each
  turn reads only what's new, until Strata restarts or switches models.
- **It also writes more slowly that deep.** An RTX 3090 went from 141 tok/s to 98 at 900K tokens ([RTX 3090 report]).

**It stays at 1M.** The bar was writing at 80 tok/s on media-01, and it does 106. A 256K window would give back 1.1 of the
1.3 GiB.

## Lost tool calls

Qwen4 sometimes writes a tool call inside its thinking. Strata takes it for thinking, so the client gets an empty reply
and no call ([#8057]). 0.2.29 has no fix. Strata 0.2.35 and later recover these calls ([#10174]), and media-01 has run 0.2.35
since 2026-12-22. [PR #8073] was closed unmerged.

- **How often:** 17 of 80 turns when one 170K-token agent prompt was replayed on 0.2.29. 0 of 40 short turns on 0.2.28.
  Very long chats don't look worse: on an earlier release it was 4 of 40 turns at 49K tokens, and 6 of 40 at 170K.
- **In Hermes:** one user logged 407 calls with no stall (on 0.2.28, [#8174]). Hermes takes an empty reply as a failed
  turn: it nudges the model after a tool call, then asks for completion up to twice more
  (`agent/turn_empty_response.py`, in v0.23.1, v0.23.6 and v1.0.0). So a lost call costs a re-ask.

## Which build

**UD-Q4_K_XL, because it's the size where growing stops helping.** The question is how much speed to trade for answers
closer to the full-size model's. None of these fits the card whole, so they all wait on RAM sometimes.

| Build | Size | Writing on an A4000, 16K prompt ([#8710]) | Picks the same next token as the full-size model (Strata's test) |
| --- | ---: | ---: | ---: |
| UD-IQ3_XXS | 17.2 GB | | 96.4% |
| UD-IQ4_XS | 20.5 GB | 115 tok/s | 97.1% |
| **UD-Q4_K_XL** | **24.7 GB** | **103 tok/s** | **97.7%** |
| UD-Q5_K_XL | 27.8 GB | | 97.9% |
| UD-Q6_K_XL | 30.5 GB | | 97.8% |
| UD-Q8_K_XL | 40.5 GB | | 98.0% |

- **For it:** speed falls slowly up to here. Strata keeps the most-used experts on the card. The A4000 had room for only
  49% of this build's, but the one it needed was there 94% of the time. It still wrote twice as fast as Flash-Next.
- **Against it:** the closer match hasn't been shown to give better answers. UD-Q4_K_XL was level with GSQ-RCO-IQ3_XXS
  over 825 everyday tasks ([#9243]), and with UD-Q3_K_XL over 903 coding problems ([#7950]).
- **GSQ-RCO-IQ3_XXS (15.5 GB) is the runner-up, as the fast one.** It should write 20-30% faster [I]. Its makers
  measured no loss over five benchmarks: 76.1, against the full-size model's 75.9. But Strata hasn't run the test above
  on it, and a test of first words put it further from the original than UD-Q4_K_XL ([#9243]). Until 0.2.29 it also
  returned some empty answers (16 of 60 requests; 0 of 220 since).
- **Going bigger gives up the speed for almost nothing.** With 16 GB of cards, UD-Q6_K_XL wrote at about half
  GSQ-RCO-IQ3_XXS's speed ([#8814]). At that speed, all Qwen4 has left over Flash-Next is its window.

**It stays.** The bar was writing at 80 tok/s on media-01, and it does 106. Under that, GSQ-RCO-IQ3_XXS would have been next.

## Switching

**`strata-model`, with a name for each model:** `strata-model qwen4` and `strata-model qwen3.8` on media-01. From the Mac,
`ansible/playbook-media-01-strata-model.yaml` does the same, and can benchmark the result.
- The script sets the model in Strata's environment and recreates the container. One image holds both engines, and
  Flash-Next loads in 54 s. Qwen4's first switch took 10 minutes, its download included.
- The choice survives reboots, image updates and playbook runs.

**Four changes made it work:**
- **A preset per model.** Strata saves each launch under a preset name, and the container used one name, `docker`, for every
  model. Since 0.2.29 Strata refuses to start a model under a name another model used (`refuse_other_models_launch`,
  `terminal/strata_cli/launch/runner.py:1053`). The container exits, and Docker restarts it into the same refusal. The
  image's `PRESET` setting gives each its own.
- **A window per model.** One setting covered them all, and 1M is past what Flash-Next was trained for.
- **Qwen4's draft layer, by name.** Strata fetches it only at the model's first start, so a first start that's cut off loses
  it for good, and Qwen4 then writes more slowly. Named (`--drafting mtp`), it is fetched at a later start.
- **Hermes reading the window from Strata.** Its config pinned 128K. Without the pin, it asks Strata at each new chat. With
  Qwen4 loaded, it logged `strata -> 1048576 tokens (detected)`. It needs nothing else: it sends `strata`, an alias of
  whichever model is loaded.

**Ruled out:**
- **Choosing the model inside Hermes.** Strata loads one model at a time, so it would take llama-swap in front with
  control of Docker. Hermes's model is also pinned in its managed config.
- **Both loaded at once.** Each takes the whole A4000. The B580 has 12 GB and does the transcoding.

## What would change this

- **Qwen4 as the everyday model:** Flash-Next isn't missed in Hermes. The other condition, a fix for the
  lost tool calls, is met.
- **Dropping Qwen4:** the re-asks for lost tool calls eat the speed.

## Open questions

- How long a very long chat takes to read on media-01.
- How often Hermes meets a lost tool call. Its log marks each re-ask "Empty response after tool calls" or "Thinking-only
  response".
- Whether Qwen4's n-gram table belongs in RAM. `ple-io=direct` keeps it on the SSD for every model, because Flash-Next
  needs the RAM. With Qwen4 loaded there is room, but the other A4000 had the table in RAM and was no faster.

## Sources

Strata at v0.2.29, and `main` at `7db50583`: `docs/QWEN4_35B.md`, `docs/DOCKER.md`, `tools/docker/`,
`terminal/strata_control/qwen4_family.py` and `qwen4_fit.py`, `terminal/strata_cli/launch/runner.py`,
`engine/src/core/layer.cpp`; release notes 0.2.25-0.2.29. Hermes Agent v0.23.1, v0.23.6 and v1.0.0: `agent/model_metadata.py`,
`agent/context_compressor.py`. Model cards: Qwen/Qwen4-35B-A3B, Unsloth's GGUF, and ISTA-DASLab's for both models.
Artificial Analysis, Qwen and Mercor scores via [eesel.ai](https://www.eesel.ai/blog/qwen-4-35b-a3b-review).

[#7950]: https://github.com/Niko1221/Strata/issues/7950
[#8057]: https://github.com/Niko1221/Strata/issues/8057
[#8174]: https://github.com/Niko1221/Strata/issues/8174
[#8710]: https://github.com/Niko1221/Strata/issues/8710
[#8814]: https://github.com/Niko1221/Strata/issues/8814
[#9243]: https://github.com/Niko1221/Strata/pull/9243
[#10174]: https://github.com/Niko1221/Strata/issues/10174
[PR #8073]: https://github.com/Niko1221/Strata/pull/8073
[RTX 3090 report]: https://github.com/Niko1221/Strata/tree/main/docs/bench-results/2026-12-04-community-rtx-3090-qwen4-35b-a3b-ud-q4-k-xl
[RX 9070 XT report]: https://github.com/Niko1221/Strata/tree/main/docs/bench-results/2026-12-05-community-rx-9070-xt-linux-hip
[note.com]: https://note.com/ai_0049/n/n2ebb5550f681
