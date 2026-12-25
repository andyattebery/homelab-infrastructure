# Other tools considered

Researched 2026-12-19 to 2026-12-21. **[I]** marks inference. Web pages weren't checked word for word. Arq and restic have their own documents.

## Tools that store backups as deduplicated files

All of these add files instead of editing one image, so an interrupted backup doesn't damage older ones.

| | Borg 1.4 | Kopia | Duplicacy | Plakar |
|---|---|---|---|---|
| Version | 1.4.5, 2026-07-19 | 0.23.1, 2026-06-16 | 3.3.1, November 2026 | 1.1.8, 2026-10-20 |
| Mac app | Vorta, a cross-platform app | KopiaUI | paid web interface | `plakar ui`, a separate download |
| Reclaiming space | `compact` rewrites large segment files | rewrites partly used packs, no setting | deletes only | removes pack files |
| Checking | `check --verify-data` | `snapshot verify` | `check` | `check` |
| Mac metadata | all of it, per its docs | drops extended attributes and tags, in older reports | stores attributes | restore drops extended attributes and ACLs |
| Server can refuse deletes | until something compacts the repository | partly | no | partly |
| Why not | see below | a May 2026 bug could lose data ([#5371](https://github.com/kopia/kopia/issues/5371)); no repair command | one maintainer; no mount | very new, and loses metadata ([#356](https://github.com/PlakarKorp/integrations/issues/356)) |

**Borg 1.4 with Vorta** came closest of these. Vorta is a signed app with Borg built in. It's eight years old, and about 15 people have worked on it since May 2026. It can start at login, catch up on missed backups, keep the Mac awake during one, and ask for Full Disk Access (read in its source at v0.12.2). Its scheduled check reads everything stored, for every version ([Borg's docs](https://github.com/borgbackup/borg/blob/1.4.5/docs/usage/check.rst.inc)), and `extract --dry-run` can test a restore unattended ([docs](https://github.com/borgbackup/borg/blob/1.4.5/docs/usage/extract.rst.inc)). Against it:
- **It hides blocked files.** Vorta counts a backup with warnings as a success ([code](https://github.com/borgbase/vorta/blob/v0.12.2/src/vorta/scheduler/execution.py#L26-L27)). Making it stricter would raise false alarms, because Borg also warns when a file changes while it's being read.
- Its scheduler was rewritten between August and November 2026. 0.12.2 fixed skipped days and interrupted backups counted as good ([release](https://github.com/borgbase/vorta/releases/tag/v0.12.2)).
- Borg reads live files, with no APFS snapshot.
- The file list for a restore took one user 10 minutes, with several million files ([#2094](https://github.com/borgbase/vorta/issues/2094)).
- The Borg 2 rewrite will need new repositories, and is still a beta ([changelog](https://borgbackup.readthedocs.io/en/stable/changes.html)).

## A plain copy, versioned by ZFS snapshots

With CCC making the copy, this is the fallback if restic doesn't work out ([mac-copy-apps.md](mac-copy-apps.md)). Its extra space is about 1 GB per snapshot kept ([churn.md](churn.md)).

With rsync making the copy it's ruled out. It needs a script and a scheduler, and over SSH it drops creation dates.

## Mac apps

CCC, ChronoSync and SuperDuper! are compared in [mac-copy-apps.md](mac-copy-apps.md).

| | Price | Why not |
|---|---|---|
| Retrospect 20.0.1 | unclear | a business client and server product, owned by a creditor since 2023 |
| Acronis True Image | $49.99–124.99 a year | a subscription; stores one proprietary container |

## Other options

- **A PBS client for macOS:** there's no official one. A community port from November 2026 skips Mac metadata ([GitHub](https://github.com/Marvo2011/proxmox-backup-client-mac)).
- **Backblaze, IDrive, CrashPlan:** cloud services, not the homelab.
- **backup-01 pulling files with rsync:** needs Remote Login with Full Disk Access on the Mac, and has the same metadata limits as a plain copy.
- **Snapshotting after each Time Machine backup, as TrueNAS does:** custom work on Debian, and it still recovers rather than prevents.
