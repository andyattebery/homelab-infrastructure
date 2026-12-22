# What each guest's backups hold in PBS (2026-12-21)

Which backups fill the datastore on backup-01, so the next space question starts from numbers. Read from the index files,
read-only, on 2026-12-21. Sizes are estimates from 300 to 400 sampled chunks per figure.

| Set | Backups | Space only it holds |
|---|---|---|
| `nas-host-01/vm/201` media-01 | 25 | 3,026 GiB |
| `vm-host-01/vm/102` docker-01 | 25 | 868 GiB |
| `nas-host-01/vm/200` nas-01 | 25 | 692 GiB |
| `vm-host-01/vm/110` homeassistant | 25 | 230 GiB |
| `vm-host-01/vm/103` network-01 | 17 | 35 GiB |
| `nas-host-01/vm/203` network-03 | 17 | 21 GiB |
| `vm-host-01/ct/120` vdesktop-01 | 14 | 4 GiB |
| `vm-host-02/vm/130` claude-01 | 3 | 1 GiB |
| 101 and 202, since deleted | 48 | 28 GiB together |
| Templates 1000, 1001, 1002, since deleted | 59 | under 1 GiB together |

Per disk, what the newest backup holds against what only older ones hold:

| Disk | Size | Newest | Only in older backups |
|---|---|---|---|
| media-01 `scsi1` | 740 GB | 629 GiB | 2,050 GiB |
| media-01 `scsi0` | 192 GB | 76 GiB | 232 GiB |
| docker-01 `scsi1` | 128 GB | 95 GiB | 669 GiB |
| docker-01 `scsi0` | 128 GB | 15 GiB | 129 GiB |
| nas-01 `scsi1` | 32 GB | 25 GiB | 486 GiB |
| nas-01 `scsi0` | 128 GB | 22 GiB | 150 GiB |
| nas-01 `scsi2` | 64 GB | 1 GiB | 6 GiB |
| homeassistant `scsi0` | 128 GB | 28 GiB | 232 GiB |

What a shorter history would free:

| Drop every backup older than | All guests | media-01 alone |
|---|---|---|
| 35 days | 3.33 TiB | 1.86 TiB |
| 100 days | 2.66 TiB | 1.69 TiB |
| 190 days | 1.70 TiB | 0.93 TiB |

The user chose to keep the history as it is (2026-12-21).

## How it was measured

- A `.fidx` file is a 4,096-byte header, then one 32-byte digest per chunk. A `.didx` file has 40-byte entries, an 8-byte
  offset before each digest. They are under `/mnt/backups/pbs/ns/<node>/<vm|ct>/<number>/<time>/`.
- A chunk is `.chunks/<first four hex digits>/<digest>`. Reading all 447 index files takes 3 seconds. Looking up chunk sizes
  is the slow part on these disks, so sample.
