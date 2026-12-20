# strata-model harness

A container harness for `playbook-media-01-strata-model.yaml`. It runs the **real** playbook, the same file and entry point
as on media-01, against a container that stands in for media-01. Run a changed playbook here before it goes to the host: a
run there recreates Strata, and is not a test.

## Running it

```
cd ansible
tests/strata-model/run-all.sh                             # every scenario, one line per run of the playbook
tests/strata-model/run-all.sh fail                        # one of them
tests/strata-model/run.sh setup.yml verify-fail.yml       # the same, with all of its output
tests/strata-model/run.sh teardown.yml
```

It needs Docker running and `community.docker` (in `requirements.yaml`). All four scenarios take about five minutes.
Everything the runs print is saved in `out/`: `out/<run>.log` is one run of the playbook, `out/verify-<scenario>.log` a
scenario.

**Always go through `run.sh` or `run-all.sh`.** They set the two things that let the real playbook run here:
- `ANSIBLE_VAULT_PASSWORD_FILE`, the no-vault stub, so there is no 1Password prompt (`tests/apt-sources/README.md`);
- `ANSIBLE_VARS_ENABLED=""`. With no vars plugin, the vaulted `group_vars/` and `host_vars/media-01/` are never read for the
  stand-in, which is named `media-01` so that the playbook's `hosts: media-01` targets it unchanged.

**Tear it down before running the Strata role's own test** (`roles/docker_compose_strata/tests/test.yml`). That one looks
for a container whose name contains `strata`, finds this stand-in, and fails trying to restart it.

Give `setup.yml` before each verify playbook: every scenario starts from Strata on Flash-Next, healthy, with no choice made.

## What is real and what isn't

- **Real:** the playbook; `strata-model`, copied from the role; and `strata-models.conf`, rendered by the role's template
  from the names in `playbook-media-01.yaml`. So a change to any of the three is tested here.
- **A stub:** `docker` (`stubs/docker`). It answers only the calls the script and the playbook make, and refuses any other.
  Like Strata, it rejects a second benchmark on one engine start, and its container log shows the first 10 characters of a
  (fake) API key. The Python that the script runs inside Strata's container is run for real, against a server that wants
  that key.
- **The users:** Ansible logs in as `deploy`, a plain user with sudo, and Strata's files are readable only by root. So a task
  run as the wrong user shows.

`/var/lib/stub/faults.json` sets what goes wrong in a run: `stubs/docker` lists the faults.

## The scenarios

| Playbook | What runs | What must hold |
| --- | --- | --- |
| `verify-round-trip.yml` | Qwen4 with a benchmark, then Flash-Next with one. On the way there, the file Strata keeps its key in is empty | Both exit 0 and do exactly "check, recreate, benchmark". Each leaves its own choice in `strata-model.env`, its window included, owned by the plain user. The benchmark's result lines are printed, and the rest of its report isn't |
| `verify-again.yml` | Qwen4 with a benchmark, again with another, then without | The second restarts Strata first. The third changes nothing |
| `verify-refuse.yml` | No model, a bad label, no names file, an unknown model, a used label (its folder, then its log), the override there, an unhealthy Strata | Each stops at its own task, with Strata left alone |
| `verify-fail.yml` | Strata refuses Qwen4; Qwen4 keeps dying; it lacks its draft layer, or the card is too full for it, or it lost a layer it once had; its benchmark doesn't finish, or finishes with a failed request; Strata doesn't answer to `strata`. Then Flash-Next doesn't start either, twice, and then does | Each failure says why and fails the play, with Strata on Flash-Next if the run had switched it, and left alone if not. With Flash-Next failing too, it says so and tries nothing else. Asking for Flash-Next again recovers |

Every run also checks that the first 10 characters of the fake key aren't in the playbook's output.

## Seeing a check fail

`STRATA_MODEL_PLAYBOOK=<file>` makes the scenarios run that file instead of the real playbook: a copy with one line broken,
which the scenario must notice. A check that hasn't been seen failing isn't evidence.

## What it can't show

- Real Docker, a real download, and timing. The playbook's two-hour and 45-minute limits never run out here, and over this
  harness's Docker connection the 45-minute one would wait for the benchmark to end anyway.
- That Strata still answers the way the stub does. Its formats are from Strata 0.2.28 and 0.2.29 (2026-12-10).
