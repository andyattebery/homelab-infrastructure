# docker_compose_strata

Deploys [Strata](https://github.com/Niko1221/Strata), a local LLM server for large MoE models (Qwen3.8-Flash-Next, Qwen4
and others) with OpenAI- and Anthropic-compatible APIs. It runs from the published NVIDIA image, behind the host's Traefik.

## Status: Production

## Required input

- `strata_api_key`: no default.
  - It must be 16 or more letters and digits. Anything else fails the role's first task before anything is written.
  - Clients send it as `Authorization: Bearer <key>`.
  - The character set is restricted so that the value stands in the host's shared `.env` without quotes: the
    benchmark scripts (`files/media-01/strata-bench/`) read it there with `sed`.

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `strata_image_tag` | `latest-cuda13` | A flavor that does not match the card makes the container exit 3 at start ("the engine in this image does not match"). `cuda13` needs driver ≥ 580. |
| `strata_aliases` | `[]` | Other names every model answers to, written into `run-defaults.json` (see "Aliases"). A client that sends a model's own id stops working when `strata-model` loads another model; one that sends an alias does not. |
| `strata_models` | `{}` | The models `strata-model` knows by name: a name, and the `strata-model` arguments it stands for (see "Names"). A name that isn't letters, digits, dots, underscores and hyphens, or arguments with anything but those, slashes and spaces, fail the role before anything is written. A size Strata doesn't know is only noticed by `strata-model`, which changes nothing. |
| `strata_context` | empty: "the largest that fits" | The window of every model that isn't given its own (see "Windows"). For Qwen3.8-Flash-Next, past its trained 262,144 tokens, "fits" means YaRN rope scaling, which upstream calls experimental. Set it. |
| `strata_parallel` | empty: fit to the card | More than the card holds shrinks the expert cache. |
| `strata_vision` | `"off"` | `off` refuses every picture with an error. `cpu` reads them on the processor: ~1 GiB of RAM, a few seconds and up to 300 tokens a picture (Strata 0.2.29 `serve/server.py`, `DEFAULT_MAX_TOKENS`). `gpu`, on one NVIDIA card, starts the reader at the first picture and stops it 2 minutes after the last: the expert cache is built in segments, ~2% slower text even without pictures (upstream, RTX A6000), and gives the reader ~2 GiB while it runs (`apply_vision_defaults`). `on` is `cpu` on a card under 24 GB. A model's first start with pictures on downloads its picture reader, ~0.9 GB. |
| `strata_tune` | `skip` | `quick` takes up to ~20 minutes, once, on the first start. |
| `strata_set` | empty | Space-separated `KEY=VALUE` pairs, each passed to `strata launch --set`. An unknown name is a warning, not a refusal, so a typo silently does nothing. |
| `strata_model_script_path` | `/usr/local/bin/strata-model` | Where `strata-model` is installed. Off the users' `PATH`, it has to be run by its full path. |
| `strata_pool_cores` | empty: the engine's own count and placement | `STRATA_POOL_CORES`, in Strata's list syntax (`1-12`, `0,2,4,6`, `2-14:2`): one CPU expert-pool worker per listed logical processor. Anything but digits, commas, hyphens and colons fails the role's second task. A list the engine cannot read is logged (`--pool-cores: …; the pool uses its default placement`) and ignored, so check the start-up line `N pool workers on logical processors …`. Upstream calls the setting experimental. See "The CPU pool and the PCIe share". |

## Example

From the calling playbook, with `strata_api_key` set in that host's `host_vars`:

```yaml
- role: docker_compose_strata
  vars:
    strata_context: 128k
    strata_models:
      qwen3.8: "--preset docker --family qwen --context 256k IQ3_S"
      qwen4: "--family qwen4-35b-a3b --context 1048576 --drafting mtp UD-Q4_K_XL"
    strata_set: "ple-io=direct"
    strata_pool_cores: "1-12"
    strata_aliases: [strata]
  tags: strata
```

The model is not a role input. See "Changing the model".

## Changing the model

`strata-model`, installed in `/usr/local/bin`, chooses the model on the host:

```sh
strata-model                                  # the current choice, the names, and usage
strata-model qwen4                            # a model by name (strata_models)
strata-model IQ3_XXS                          # a size from Strata's catalog
strata-model --family unsloth UD-IQ4_XS       # another family's size
strata-model --path NAME                      # your own files (see "Custom builds and Hugging Face")
```

- **Where the choice lives.** The script writes `FAMILY`, `MODEL`, `MODEL_PATH`, `PRESET`, `CONTEXT` and `DRAFTING` to
  `strata-model.env`, beside the compose file. The service reads that file through `env_file:`, so every way of starting
  the stack keeps the choice: this role's `up`, `dc` and `dcup`. The role never writes the file, and `environment:` must
  never name those six: Docker's compose reference says `environment:` overrides `env_file` "even if those values are
  empty or undefined".
- **Without the file**, the container gets no `MODEL`, and Strata starts the model saved in its preset (`docker`). The
  launcher loads the preset's family, model and model path, and only `--model` or `--model-path` replaces them
  (Strata v0.2.23 `strata_cli/launch/cmd.py`, `settings_from_args`). On a host with no preset yet, Strata picks a model
  for the card and its log says which.
- **What a switch does:**
  1. Strata's own `launch --plan` checks the choice first, inside the running container. A name it doesn't know exits
     2 and lists the sizes it knows, with a "Did you mean" when one is close, and nothing changes. If the container
     isn't running, or restarts during the check, the switch goes ahead unchecked. That is how a bad state is recovered:
     a model that keeps crashing would otherwise cut the check off and block the switch away from it.
  2. The script writes the file, then runs `docker compose … up --detach --force-recreate strata`. There is no pull,
     so the engine stays the same; this role's runs still pull. There is no `--remove-orphans` either: every stack in
     the compose directory shares one project.
  3. It waits until the container is healthy. A restart, an exit or `unhealthy` ends the wait with exit 1 and a pointer
     to `docker logs`.
- **The model files stay.** A model already in `/data` loads without a download. The first use of a catalog model
  downloads it, up to 188 GB for Unsloth's Q8_0. Upstream's docs show no command that deletes a catalog model.
- **Clients that name the model** get `404 model_not_found` from Strata v0.2.23 when they send another Strata model's
  id (`terminal/serve/server.py`, `check_model`). An alias avoids that.
- **The other settings this role passes apply to every model.** `strata_set` and `strata_pool_cores` may have been
  chosen for one model; a caller's comments should say which.
- **Run it as the compose user, not with sudo.** It reads `DOCKER_DATA_DIRECTORY` from the shared `.env` (that key
  only), and `--hf` needs that user's uv.

### Names

`strata_models` gives models names. The role writes them to `strata-models.conf`, beside the compose file, one per line.
When `strata-model`'s only argument is a name, the rest of its line takes its place: with the example above,
`strata-model qwen4` is `strata-model --family qwen4-35b-a3b --context 1048576 --drafting mtp UD-Q4_K_XL`.
- Any other word is a size in Strata's catalog, as without names.
- Changing a name's arguments changes nothing until someone runs `strata-model` with it again.

### Presets

Strata saves each launch under a preset name. Since 0.2.29 it refuses to start a model under a name another model used
(`refuse_other_models_launch`, `strata_cli/launch/runner.py`). The container exits on that, and Docker restarts it into
the same refusal. So `strata-model` gives every choice a preset of its own:
- the family and the size, or the size alone: `qwen4-35b-a3b-ud-q4_k_xl`, `iq3_xxs`;
- for `--path`, the path: `path-mine`. Your own files under a catalog size's name are another model to Strata.

`--preset NAME` overrides that. It is for a model that already has a preset under another name, as the first one a host
ran does: `docker`, the image's default. Strata keeps 48 characters of a name, so `strata-model` refuses a longer one:
two models cut to the same name would be refused just like two under one name.

### Windows

`strata_context` is the window of a model that isn't given its own. The role writes it to
`${DOCKER_DATA_DIRECTORY}/strata-config/defaults.env`. `strata-model --context SIZE` writes a model's own to
`strata-model.env`, which the service reads second, so it wins.

- **A big window costs memory whether or not a chat fills it.** Qwen4 takes ~10.6 KB of RAM a token for the
  conversation and ~1.5 KB of VRAM for its index: 10.3 and 1.5 GiB at 1M (Strata v0.2.29, `strata_control/qwen4_fit.py`
  and `engine/src/core/layer.cpp`).
- **A client that pins its window in its own settings doesn't follow a switch.** One that reads `context_length` from
  `/v1/models` does.
- **A client may refuse a small one.** Hermes Agent starts no chat under 64,000 tokens.

### Drafters

A drafter guesses the next few tokens, so that the model writes several at a time. `strata-model --drafting mtp`,
`dflash2` or `off` sets a model's `DRAFTING`. Without it, Strata uses one that is already on disk.

**Name Qwen4's: `--drafting mtp`.** Strata fetches its draft layer (~1.7 GB) only at the model's first start (0.2.29
`setup.py`, `qwen4_defer_drafter`). If that fetch fails, or the first start is cut off once the model's own files are down,
no later start fetches it, and only `docker logs` says so. A layer that is named is fetched at a later start
(`runner.py`, `mac_qwen4_layer_needed`).

## Custom builds and Hugging Face

Strata's engines run seven model families:
- Qwen3.8-Flash-Next and its variants;
- Qwen4-35B-A3B;
- Qwen3.6-35B-A3B;
- Ornith-1.5-35B-A3B;
- HY-4 Flash;
- Inkling-2-Mini;
- Ling-3.2-Air.

Other files of those families run as custom builds: "your own fine-tunes, merges and other quantizations of a model
Strata runs" (docs/TERMINAL_LAUNCH.md, `--model-path`). Strata runs them as the closest published size, and reports
them as "not exactly a build Strata has tested" (`strata_control/models.py`).

```sh
strata-model --path NAME --hf OWNER/REPO --include "*IQ3_S*"   # download into <data dir>/strata-models/NAME, then switch
strata-model --path NAME                                       # switch back to it later
```

- **Downloads:**
  - The files go to `${DOCKER_DATA_DIRECTORY}/strata-models`, a folder this role creates as the compose user and
    mounts read-only at `/models`.
  - `--hf` runs Hugging Face's CLI through uv: `uvx --from huggingface_hub==2.5.0 hf download … --local-dir …`. It
    uses `uvx` on `PATH`, or else `mise exec -- uvx`.
  - It shows hf's `--dry-run` summary and asks before downloading. With no terminal it needs `--yes`.
  - That dry run creates the folder and hf's `.cache/huggingface` bookkeeping, though it downloads nothing. If the
    script stops before the download and the folder is new, it removes that `.cache` and the then-empty folder again.
  - A gated repo needs the user's `HF_TOKEN` or a saved `hf auth login`.
  - A stopped download resumes when the same command runs again.
- **Folders:** `--path` takes a folder holding the model files, or one file. Many GGUF repos keep each quantization
  in a subfolder, and when exactly one subfolder holds model files, the script uses it. Anything else stops before
  the switch. The image's entrypoint makes the same check, and exits when it fails.
- **Not every file set runs as-is.** Files from an ordinary llama.cpp quantization need a Strata pack built with
  `iq_pack.py --compat-bf16` from a source checkout, which this image can't build (upstream docs/ORCA.md). Files made
  with ISTA-DASLab's GSQ-RCO pipeline have the layout of a catalog size.
- **Deleting** a download is `rm -r` on its folder: the files belong to the compose user. Strata's prepared pack for it,
  inside `/data`, stays behind.

## Aliases

`strata_aliases` writes `{"aliases": [...]}` to `${DOCKER_DATA_DIRECTORY}/strata-config/run-defaults.json`, which the
compose file mounts read-only at `/data/config/strata/run-defaults.json`.
- Strata reads `run-defaults.json` beside its `launch-presets` folder, under the image's `XDG_CONFIG_HOME=/data/config`.
- It applies the file to every launch, below a model's own settings (docs/TERMINAL_LAUNCH.md, "Defaults for every
  launch"). `/v1/models` then lists each alias with `alias_of`.
- A change restarts the container, because Strata reads the file only at start.
- The role owns the file. Its content is always `strata_aliases`, an empty list included.
- It is a file and not `strata_set` because `--set` carries only one server option, `idle-unload`. An `aliases=…`
  pair would reach the engine as an unknown flag and crash-loop it (v0.2.23 `strata_cli/launch/runner.py`,
  `SERVER_CONFIG_OPTIONS`).
- To check that an alias took, run `strata-model` with no arguments. Once Strata is healthy, it lists what Strata
  serves, aliases included. It reads `/v1/models` the way the image's health check does, with the key read inside the
  container and never printed. The server's own `[strata] model aliases:` line doesn't reach `docker logs`.

## What Strata needs

Upstream's own sizing (`setup.py` and docs/DETAILS.md at commit `baf16363`):

- **VRAM: all of it.**
  - ~5 GB for the dense weights, buffers and a 32K KV window, and ~1 GB for the MTP draft layer.
  - The rest becomes an expert cache. More VRAM only makes it faster; it never lowers the RAM needed.
  - Keep a little free: one run with 0 MiB free decoded 7x slower.
- **RAM: every expert, page-locked**, plus 10 GB beside them. Below that, low-RAM mode reads experts from the SSD, "much
  slower".
  - Qwen3.8-Flash-Next IQ3_S is 50.3 GB of experts.
  - From 64K of context the KV cache lives in RAM, at ~13.7 KB per token with 8-bit KV.
  - A conversation cache takes up to 8 GiB of what is left after loading. With RAM to spare it takes more: 40% of what
    is left, and at most a quarter of all RAM (v0.2.29 `strata_control/conversation_cache_size.py`).
- **No container memory limit.** The engine plans from `/proc/meminfo`, and upstream says not to set one.

## The n-gram table moves into RAM on its own

The model's 28.8 GB n-gram table is read from the SSD by default, but two rules can move it into RAM:
- setup does it when `MemTotal` reaches the model's need plus the table plus 16 GB (~107 GB for IQ3_S);
- the engine does it when the machine has room for the table plus 8 GiB (`STRATA_PLE_AUTO_RAM`).

Either costs 28.8 GB of RAM for a prompt-speed gain of a few percent to ~20%. The image tag floats, so either rule can
change in a release. A caller that needs a predictable RAM footprint pins it: `strata_set: "ple-io=direct"`. An
explicit `--ple-io` always wins.

## The key leaks its first 10 characters

Strata's masking shows the first 10 characters of the key (`strata_cli/launch/access.py`, `mask_key`, and
`harness.py`, `mask`). That masked form appears in:
- the launch summary, which is the container's stdout, so `docker logs strata` is not shareable;
- the env lines of `strata connect <app>`, plain or JSON.

Read those for specific lines only, never in full. `docker inspect strata` without `--format` prints the whole `API_KEY`.
The image's health check and `strata bench` read the key themselves, and `strata bench` redacts it from every file it
writes.

## Settings persist in `/data`

The entrypoint saves the env settings as a preset in the volume, one preset for each model (see "Presets"). New settings
replace the saved ones, and tuning results are kept. Recreate the container (re-run the role) to change one. The model
and its window are the exception: `strata-model` sets them (see "Changing the model"). `STRATA_POOL_CORES` is an
exception too: the engine reads it from its environment and it is never saved, so an empty `strata_pool_cores` brings
back the engine's own pool at the next recreate.

`--set` pairs merge into the preset and never leave it (`strata_cli/launch/cmd.py`). A pair dropped from `strata_set`
therefore stays in the preset of every model that ran with it.

## The CPU pool and the PCIe share

The experts missing from VRAM are either copied over PCIe and run on the GPU, or computed by the CPU pool. When no
`--pcie-frac` is given, the engine refines that share from the pool's measured speed (PcieAuto, Strata v0.2.13
`src/program/generate.cpp`): a faster pool gets a smaller share. A `strata_pool_cores` chosen for speed therefore
counts on PcieAuto staying on. On one NVIDIA card it is off when:
- `--pcie-frac` is set, through `strata_set` or a saved tuning result;
- `STRATA_PCIE_FRAC_DEFAULT=old` is in the environment;
- the server answers more than one request at once (`strata_parallel` above 1).

A request that carries its own `pcie_frac` keeps it, and a tuning result that saves one sends it with every request.
Strata's tuner (`strata_tune`) saves one only with `TUNE_ALLOW_SMALL=1`, which this role does not pass. For
Qwen3.8-Flash-Next it has no worker-count candidate on a CPU without efficiency cores (`strata_control/tune_knobs.py`).

## First start

The first start downloads the model anonymously from Hugging Face: tens of GB, resumable if interrupted. With no model
chosen yet, that is the model Strata picks for the card; `strata-model` chooses another. The health check reports
`starting`, not `unhealthy`, for up to 2 h while it downloads and loads.

## Updates

The engine is part of the image. `strata update` inside the container is not the update path: pull a new tag and
recreate. Diun reports new digests of the floating tag. A new engine can make old tuning results less useful; a start
with `TUNE` set and `RETUNE=1` measures again.

Some families have an engine of their own (Qwen4's is `q4_lite`). At each start of one, Strata downloads any newer
engine into the container, ~700 MB that the next recreate throws away
([#8839](https://github.com/Niko1221/Strata/issues/8839)). The compose file points `STRATA_UPDATE_FEED` at nothing to
stop that, and Strata then runs the engine in the image.

## Tests

- `cd ansible && .venv/bin/pytest roles/docker_compose_strata/tests/ -q`: the script, against stubs.
- `tests/test.yml`: the role, with a scratch directory for the host. `ansible/tests/README.md` has the command.

## Traefik

The default rule routes `strata.<domain_name>` from the service name. Strata always requires a key. With the key set,
requests through Traefik pass Strata's DNS-rebinding host check: this deployment answers by name with no
`STRATA_ALLOWED_HOSTS`. If a client ever gets `403 Host … not allowed`, that variable in the compose environment is the
fix (upstream docs/LLAMA_SWAP.md). Traefik v3's default `writeTimeout` and `responseHeaderTimeout` are 0, so long generations are not
cut off.

## Not done here

- Strata's Prometheus `/metrics` endpoint is not scraped.
- The `docker/smoke-test.sh` in Strata's repo starts its own container. Beside this one, that would pin a second set of
  experts on the same card.
