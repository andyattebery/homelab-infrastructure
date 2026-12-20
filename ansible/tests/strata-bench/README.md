# strata-bench harness

A container harness for `playbook-media-01-strata-bench.yaml`. It runs the **real** playbook, the same entry point and
files as on media-01, against a container that stands in for media-01, and for nas-host-01 in the playbook's tasks
delegated there. Only the machines' boundaries are stand-ins: `docker`, `systemctl`, `nvidia-smi` and `taskset` are
stubs, media-01's paths hold fixtures cut from real runs, and nas-host-01's sysfs and VM processes are fakes laid out as
the host's (2026-12-09).

It exists because this playbook restarts Strata, and a live run is not a test. On 2026-12-09 the playbook's first live
run stopped after one bench on an unquoted condition (`tasks/2026-12-08-strata-speed.md`). The checks before it had
tested copies of its tasks, not the playbook. No change to the playbook goes to media-01 until it passes here.

## Running it

```
cd ansible
tests/strata-bench/run.sh setup.yml verify-clean.yml
tests/strata-bench/run.sh setup.yml verify-fail.yml
tests/strata-bench/run.sh setup.yml verify-refuse.yml
tests/strata-bench/run.sh setup.yml verify-restore.yml
tests/strata-bench/run.sh setup.yml verify-single.yml
tests/strata-bench/run.sh setup.yml verify-sanity.yml
tests/strata-bench/run.sh setup.yml verify-host.yml
tests/strata-bench/run.sh setup.yml verify-nocheck.yml
tests/strata-bench/run.sh teardown.yml
```

Give `setup.yml` before each verify playbook: it recreates the container, so every scenario starts from production as
deployed. Requires Docker running locally and `community.docker` (in `requirements.yaml`). Each scenario takes about a
minute. The real playbook's own output is saved to `out/<scenario>.playbook.log` (`out/refuse-<case>.playbook.log`),
every task line of it, since a scenario's asserts only print it when they fail.

**Always go through `run.sh`.** It sets the two things that let the real playbook run here:
- `ANSIBLE_VAULT_PASSWORD_FILE`, the no-vault stub, so there is no 1Password prompt (see `tests/apt-sources/README.md`);
- `ANSIBLE_VARS_ENABLED=""`. With no vars plugin, `host_group_vars` never reads `ansible/group_vars/` or
  `ansible/host_vars/media-01/`, both vaulted, for the stand-in. The stand-in is named `media-01` so that the playbook's
  `hosts: media-01` targets it unchanged.

A verify playbook runs the real playbook as a command (`run-real.yml`), and that run inherits both settings.

## The scenarios

| playbook | arms, rounds | what it does to the stand-in | what must hold |
| --- | --- | --- | --- |
| `verify-clean.yml` | `fn` then `ib`, a | nothing | rc 0; both VALID, with their `fence:` lines; 5 files per run fetched, the CPU samples with a line per vCPU, the thread samples naming the containers and catching the stub bench's busy thread; "Production restored"; override gone; env and image as production; nothing fenced; the call log, reduced, reads `up fence fence fence bench-fna clear clear clear up bench-iba up`; the fence calls only on the three other containers; no `systemctl revert` |
| `verify-fail.yml` | `ib` then `fn`, ab | `fna` gets 21 timing lines | rc ≠ 0; stops at `fna`'s Report; round b never runs; `fna`'s fence cleared; `iba`/`fna` files kept; production restored; the reduced call log reads `up bench-iba up fence fence fence bench-fna clear clear clear up` |
| `verify-refuse.yml` | `ib` and `am` or a bad arm, a | a local label file; `bench-iba` on the host; an override present; a lowercase env name; a `fence_cpus` that is no CPU list | each stops at its own assert (the last on its `fence_cpus` condition), with no `compose up`, bench `exec` or `set-property` in the stub log |
| `verify-restore.yml` | `ib` then `am`, a | the restore's `up` starts another image | both runs VALID, then "CHECK THE RESTORE" fails the play |
| `verify-single.yml` | `ib`, a | nothing | a single bench: rc 0; iba VALID; its 5 files fetched; production restored; nothing fenced; the reduced call log reads `up bench-iba up` |
| `verify-sanity.yml` | `ib` then `am`, ab | `ama` scores 11 of 12, `amb` 10 of 12 | ama is recorded as not valid and the comparison goes on; ibb runs; amb stops it; rc ≠ 0; 20 files kept; production restored; the reduced call log reads `up bench-iba up bench-ama up bench-ibb up bench-amb up` |
| `verify-host.yml` | `ck`, `pn` then `ib`, a | nothing; nas-host-01 is the same container | rc 0; all three VALID with their `host:` lines: every CPU at 2800000 for cka, VM 201's vCPUs 0-12 on 0,4,8,12,1,5,9,13,2,6,10,14,3 and the other VM threads on 7,11,15,23,27,31 for pna, production for iba; the reduced call log reads `up bench-cka pin up bench-pna unpin up bench-iba up`; at the end every thread on 0-31 and every CPU at 3202938; production restored |
| `verify-nocheck.yml` | `ib` then `nc`, a, given as extra vars | nothing | an arm without `adapt_mid` gets no #4870 check: nca, whose `STRATA_ADAPT_MID=0` start has no #4870 line, is VALID with "switch lines: none"; rc 0; production restored |

`fn` runs first in `verify-clean.yml` so that `iba`'s gate depends on `fna`'s fence being cleared: without that clear,
`iba` stops at its gate. `verify-host.yml` orders `ck`, `pn`, `ib` for the same reason: each run's host check depends on
the run before having cleared its switch.

Two ansible-core 2.21.5 traps in the verify playbooks' regexes:
- in a template, a string literal keeps its backslashes, so a regex in a folded (`>-`) scalar takes one backslash, not
  two;
- in a conditional (`that`, `when`), string literals are decoded like Python's unicode-escape: `'\1'` becomes the
  character `\x01`. A `regex_replace` with a group reference goes in `vars`, and `that` compares its result.

## The stand-ins

- **`stubs/docker`** answers exactly the calls the playbook, `bench-run.sh`, `production-state.sh` and `fence.sh`
  make, from `/var/lib/stub/state.json`, and refuses any other. It handles `inspect`, `compose up`, the bench `exec` and
  `ps`.
  - A recreate appends an engine start block to the engine log, as the real engine does, with the switch lines the
    environment implies: the `#4870` line unless `STRATA_ADAPT_MID=0`, the tail-skip line, and the PcieAuto start at the
    cap.
  - The bench `exec` writes the report (`fixtures/report.md`, from a real VALID run) and appends that run's 22 timing
    lines (`fixtures/timing.log`). It keeps a CPU busy for 5 s, so the CPU sampler records at least two samples
    inside the bench window, which a rate needs, and the thread sampler sees a busy thread. It accepts only the client started
    under `taskset -c 13-23`, as `bench-run.sh` starts it; `faults.sanity` sets a run's sanity score.
- **`stubs/systemctl`:** `set-property --runtime` and `show` for the container scopes' `AllowedCPUs` and
  `EffectiveCPUs`, as `fence.sh`, `bench-run.sh`'s gate and `production-state.sh` call them.
  - An empty value clears the fence, as on systemd 259.
  - `revert` is refused. On media-01 every container scope carries runc's own runtime drop-ins, and `revert` would
    delete them.
- **`stubs/nvidia-smi`:** media-01's output formats (`fixtures/nvidia-smi-*`).
- **`stubs/taskset`:** `-c LIST CMD` runs CMD unpinned, since the container may have fewer than 24 CPUs; `-pc TID`
  and `-pc LIST TID` read and store a thread's list in `/var/lib/stub/affinity.json` (every CPU, 0-31, when never
  set), printing as util-linux 2.41 does.
- **nas-host-01** (`setup.yml`'s last play, the same container): a fake sysfs at `/var/lib/stub/sys` (32 CPUs, CPUs n
  and n+16 on core n, four L3 groups, `scaling_max_freq` = `cpuinfo_max_freq` = 3202938), which `run-real.yml` passes
  as `bench_host_sysfs`; and fake QEMU processes for VMs 200, 201 and 203 (`fixtures/fake-qemu.py`), whose threads
  carry QEMU's names, with pid files in `/run/qemu-server`.

Every stub call is appended to `/var/lib/stub/calls.log`, which the scenarios assert on.

## What it can't show

- Real Docker, systemd, the GPU, and timing.
- Each stub answers the way media-01 was observed to answer on 2026-12-09: a stub matches the formats it was cut from,
  and nothing more.
- The live runs carry their own gates (the bench script's checks, and the restore comparison), and those are what
  catch a difference on the host.
- The playbook's task `timeout` (2700 s) is not exercised here.
- No scenario has an image arm, so the settings backup (`run.yaml`'s first task) and the image override have not run
  here. The first image arm needs a scenario first.
- How nas-host-01's kernel takes a `scaling_max_freq` write, and the QEMU threads it creates while a switch is set
  (io_uring's workers start with every CPU allowed); `host-switch.py`'s check allows ±50 MHz and counts those workers
  apart, and the live run's checks are what show it.
