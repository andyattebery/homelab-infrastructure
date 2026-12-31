# htpc-zinc

Checks Qwen4 on htpc-01 without touching htpc-01: ZINC's tasks in `playbook-htpc-01.yaml`, its Quadlet unit, llama-swap's settings, `gpu-mode`, the
sleep check, the block on the faulty RAM, and the benchmark playbook with its client.

```sh
cd ansible
tests/htpc-zinc/run.sh                      # everything but the client: two minutes
tests/htpc-zinc/run.sh serving unit         # only these cases
.venv/bin/pytest tests/htpc-zinc/ -q        # files/htpc-01/zinc/engine-bench.py: half a minute
```

It needs Docker running. The first run downloads Podman's image (680 MB) and llama-swap (26 MB).

## What is real and what isn't

| | Real | A stand-in |
| --- | --- | --- |
| `run.sh` | the playbooks, the role `podman_quadlet` with `pqup`, systemd, the service that Podman 6.2.1's generator makes of the unit, llama-swap with its config, the sleep check, `gpu-mode status`, `engine-bench.py` | `podman` (`stubs/zinc-podman`): it starts llama-swap in place of the container, and plays the image and the download. ZINC (`stubs/zinc`, `stand_in_server.py`) |
| `run.sh gpu_mode` (`cases.sh`) | `gpu-mode.sh` switching modes, the command of `block-faulty-ram.service` | `systemctl` (`stubs/systemctl`), the card |
| pytest | `engine-bench.py` | the server |

The stand-ins refuse any call they don't know. ZINC's answers have the shape of 0.7.0's own.

## What it can't show

- That the image can be built, and that ZINC runs in it. On a PC with Docker, `docker build --platform linux/amd64` with `files/htpc-01/zinc/Containerfile`
  and then `--entrypoint /usr/local/bin/zinc ... --version` shows the first half: a missing library is named there.
- Anything of the card, the speeds, or how long loading takes.
- That the network block works (it only checks that systemd has it), and `chattr +C` on the models' folder.

## Seeing a case fail

`PLAYBOOK=`, `BENCH=` and `FILES=` take a changed copy of the playbooks or of `files/htpc-01`; the playbooks have to lie in `ansible/`. To change what the deploy
installs, copy all of `ansible/`. On 2026-12-31 each of these turned its own cases red and no other: no `apiKeys`, no `preload`, no default for thinking, a sleep check
that looks for llama-swap, `pqup` pulling local images, and no deletion of earlier images.
