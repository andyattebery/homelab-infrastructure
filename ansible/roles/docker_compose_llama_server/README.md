# docker_compose_llama_server

Deploys llama.cpp's OpenAI-compatible server, `llama-server`, serving one GGUF model pinned by revision and checksum,
through [docker_compose](../docker_compose/README.md). It was written for Home Assistant's voice assistant, which
reaches it through HA's core llama.cpp integration.

## Status: Production

## Required input

- `llama_server_model`: no default. A mapping:

  | Key | What |
  |---|---|
  | `repo` | The Hugging Face repo, `owner/name` |
  | `revision` | A full 40-character commit. Never a branch: a branch can move, and then the checksum stops matching |
  | `file` | The GGUF's path in the repo |
  | `sha256` | The file's SHA-256, as Hugging Face lists it (`lfs.oid` in the API's file tree) |

  If wrong:
  - A missing or malformed key fails the role's first task, before anything is written.
  - A wrong `sha256` fails the download.

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `llama_server_image` | `ghcr.io/andyattebery/llama-cpp-jetson` | Another image must keep upstream's layout: `llama-server` as the entrypoint, the CUDA backend in `/app`. |
| `llama_server_image_tag` | `server` (floating) | Callers pin a build, e.g. `server-b12648-cuda13.2`. A floating tag changes the engine, and with it the tool-call parsers, under you. |
| `llama_server_draft_model` | `{}` (none) | Same mapping as `llama_server_model`. Needed by the `draft-*` speculative types that use a separate model, such as `draft-dflash`; `draft-mtp` uses the model's own head. Set without `llama_server_spec_type`, it fails the first task. |
| `llama_server_spec_type` | `""` (no speculative decoding) | Passed to `--spec-type`. A type that needs a draft model but has none fails when the container starts, in its log. |
| `llama_server_context` | `8192` | `--ctx-size`. Too small for the longest prompt plus its reply, and requests fail with "exceeds the available context size". The KV cache for it is allocated at start-up, so too large fails to load on a small GPU. |
| `llama_server_reasoning` | `"off"` | `--reasoning`, the chat template's `enable_thinking` for requests that don't set it. See "Thinking". |
| `llama_server_parallel` | `1` | `--parallel`. Each slot has its own KV cache and prompt cache. |
| `llama_server_extra_args` | `[]` | A list, one element per argument, appended last. A string fails the first task. |
| `llama_server_extra_environment` | `{}` | Rendered into the compose file's `environment:`. |
| `llama_server_port` | `8080` | The host port. A port already in use fails `up`. |
| `llama_server_api_key` | `""` (no key) | With none, anyone who can reach the port can use the server. When set, it must be 16+ letters and digits, or the first task fails: it is written to the host's shared `.env` unquoted, and reaches the container as `LLAMA_API_KEY` from there (mode 0600), never through the compose file. |
| `llama_server_memory_limit` | `""` (none) | Compose's `mem_limit`. On a Jetson, see "On a Jetson". |
| `llama_server_nvidia` | `true` | `false` renders no `runtime:` and no device request. |
| `llama_server_gpu_device_request` | `true` | Read only when `llama_server_nvidia` is true. A device request needs dockerd's nvidia device driver; a host where that is missing fails `up` with `could not select device driver "nvidia"`. |
| `llama_server_models_directory_path` | `<docker_compose_dst_data_directory_path>/llama-server/models` | Where the GGUFs are kept. The default needs `docker_compose_dst_data_directory_path` set at play level, because the docker_compose role's own default is not visible before that role is included. Unset, the role fails on the undefined variable. |

## Example

From `playbook-turingpi-jetson.yaml`:

```yaml
- role: docker_compose_llama_server
  vars:
    llama_server_image_tag: server-b12648-cuda13.2
    llama_server_model:
      repo: unsloth/Qwen3-4B-Instruct-2507-GGUF
      revision: a06e946bb6b655725eafa393f4a9745d460374c9
      file: Qwen3-4B-Instruct-2507-Q4_K_M.gguf
      sha256: 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597
    llama_server_extra_args: ["--fit", "off", "--cache-ram", "0"]
    llama_server_extra_environment:
      GGML_CUDA_ENABLE_UNIFIED_MEMORY: "1"
    llama_server_memory_limit: 6500m
    llama_server_gpu_device_request: false
  tags: llama_server
```

## The image

The default image is [llama-cpp-jetson](https://github.com/andyattebery/llama-cpp-jetson): llama.cpp's own server
image, rebuilt for a Jetson. Its repo says why it exists and when to retire it.
- **Fixed:** the entrypoint is `llama-server`, and its health check probes `localhost:8080/health`.
- **What the role always passes:** `--host 0.0.0.0 --port 8080`. Upstream's built-in default port is 9931.

## The command

The role renders llama-server's whole argv into the compose file (`vars/main.yaml`):
- `--model /models/<file>` and `--ctx-size`;
- `--n-gpu-layers all` and `--flash-attn on`;
- `--parallel` and `--reasoning`;
- the speculative-decoding flags, when set;
- `llama_server_extra_args`, last.

Values do not go through the shared `.env` (unlike `docker_compose_wyoming_faster_whisper`'s extra params), so an
argument may contain spaces or `#`. Only the image, tag, port, models directory and API key are `.env` values, named
`LLAMA_SERVER_*`: env names are host-global ([docker_compose](../docker_compose/README.md), "The shared `.env`").

## Models

- **Downloaded before `up`:** each GGUF comes from `https://huggingface.co/<repo>/resolve/<revision>/<file>`, checked
  against its `sha256`.
- **Downloaded once:** a file already there with the right checksum is not fetched again (`get_url`'s documented
  behaviour), so switching back to a model already used is fast.
- **Temporary files:** the partial download lives in the models directory (`tmp_dest`), not the remote user's
  temporary directory. A multi-GB file never has to fit there.
- **Mount:** read-only at `/models`.
- **Nothing is deleted.** A model the role stops using stays on disk until removed by hand.

## Thinking

Home Assistant's llama.cpp integration sends only `model`, `messages`, `tools`, `max_tokens`, `top_p`, `temperature`
and `stream` (HA core 2026.11.2, `components/llama_cpp/entity.py:371-384`). It cannot ask for thinking to be off. A
reasoning model therefore thinks before every answer, and HA never speaks that thinking: it reads only the reply text.
`--reasoning off` sets the chat template's `enable_thinking` for such requests. That is why it is the default.

## Speculative decoding

The main model checks every drafted token, so a draft changes speed and not the answer.
- **The gain** depends on how many draft tokens are accepted. llama-server reports that in its log and in each
  response's `timings`.
- **Memory:** a separate draft model, as `draft-dflash` uses, costs its own memory on top of the main model's.

## On a Jetson

- **GPU access:** `runtime: nvidia` alone gives the container the GPU (`llama_server_gpu_device_request: false`). The
  device request needs dockerd's nvidia device driver, which a freshly provisioned host lacks until dockerd restarts.
- **JetPack 7.2 memory traps:** llama.cpp's defaults (`--fit on`, `--cache-ram 8192`) lead to NvMap allocator crashes
  and OOM kills. Pass `--fit off --cache-ram 0` in `llama_server_extra_args` and set
  `GGML_CUDA_ENABLE_UNIFIED_MEMORY: "1"` in `llama_server_extra_environment`
  ([NVIDIA forum t/380334](https://forums.developer.nvidia.com/t/nvmap-allocator-crash-on-jetson-orin-nano-running-llama-cpp-vlm-gemma-3-4b-root-cause-found-jetpack-7-2-7-2-1/380334)).
- **Memory is shared:** the 8 GB on an Orin Nano is shared by the CPU and the GPU, and an oversized CUDA allocation
  can reboot the board. `llama_server_memory_limit` bounds the container's CPU-side memory, but may not see GPU
  allocations, so size the model and the context to fit.
- **CUDA compatibility libraries:** the image must not carry them. JetPack's container toolkit panics on them before
  the container starts. llama-cpp-jetson removes them; other images may not.

## Home Assistant

- **Connection:** add HA's llama.cpp integration with base URL `http://<host>:<llama_server_port>/v1`, and the API key
  if one is set. Its setup test-calls the server with a dummy tool and checks whether streaming works.
- **Context:** the context window is set here (`llama_server_context`), not in HA.
