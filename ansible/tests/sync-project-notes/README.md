# sync-project-notes rehearsal

Runs the **real** `playbook-sync-project-notes.yaml` against three real Syncthings in containers, which stand in for the Mac, nas-01 and
claude-01. Run a changed playbook here first: on the real machines it handles the only up-to-date copy of the notes.

## Running it

```
cd ansible
tests/sync-project-notes/run.sh                  # every scenario, side by side, about a minute
tests/sync-project-notes/run.sh both-ways        # one of them, with its lines as they come
```

It needs a running Docker daemon, `jq` and git, and the internet the first time, for the image. It touches no host, none of the real notes and not
the Mac's own Syncthing. The containers are on a network with no way out, so none of them announces itself to Syncthing's servers. Everything the
runs print is saved in `out/`.

`run.sh` keeps the vault and `group_vars/` out of it, as `tests/strata-model/run.sh` does, and passes the playbook its `machines` with the
containers' names and scratch folders. The rest of the playbook runs as it is, nas-01's versioning included.

## The scenarios

| Scenario | What runs | What must hold |
| --- | --- | --- |
| `first-sync` | Two runs, with 24 MB of notes over a slowed connection | The Mac only sends until both copies are complete, and the first run ends only then. The Mac's files are as they were. The second run changes nothing |
| `both-ways` | A file made, changed and deleted; a change while the Mac only sends; claude-01 off for a while; the same note changed on both while they are apart | Each change reaches the others, but not a Mac that only sends. nas-01 keeps what was deleted. A conflict leaves the older version as a copy, and `scripts/notes-sync-check.sh` names it |
| `refuse` | A new folder on claude-01 with a file in it; a project whose `tasks/` git doesn't ignore | The run stops at the right task, with nothing paired or shared |
| `stopped` | claude-01's `tasks/` wiped, then the Mac's; a `.stfolder` made by hand; the Mac's disk nearly full | A wiped folder deletes nothing elsewhere, and the way back in `docs/claude-01.md` fills it again. The hand-made `.stfolder` does delete everywhere, which is why the docs warn against it. `scripts/notes-sync-check.sh` says when a folder has stopped, and when a change couldn't be written |
| `rebuilt` | claude-01 with a new identity and empty folders | One run pairs it and fills it. The Mac's files are as they were |

## Seeing a check fail

`PLAYBOOK=<file>` runs that file instead of the real playbook: a copy with one task taken out, which the scenario must notice. The copy needs a
`files` folder beside it, or a link to `ansible/files`. A check that hasn't been seen failing isn't evidence.

## What it can't show

- The playbook's own `machines`: `run.sh` puts the containers in its place. A variable in it that one of the real machines doesn't have shows only
  in a real run, which then stops before it adds a folder.
- The Mac's own Syncthing app: its stand-in is the same Linux image as the others.
- Cloning a project on claude-01. The stand-in project has no `origin`, so that task is skipped.
- The network between the real machines, and how long 50,000 files take.
