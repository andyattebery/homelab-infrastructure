# How much the Mac's data changes

Measured on macbook-pro-01 on 2026-12-21, from the sizes and dates of files in the home folder. Only totals were read out. Caches, cloud storage folders, OrbStack and the personal folder the backup leaves out aren't counted.

**About 15 GB of files change in an average week, and 9 GB in a typical one.** Nearly all of it is new files. Older files being rewritten come to about 1.1 GB a day.

| | |
|---|---|
| To back up | 331 GB, 1.11 million files |
| Files changed on an average day | about 8,000 |
| Changed in 13 weeks | 194 GB |
| Average week | 14.9 GB |
| Median week | 9.1 GB |
| Busiest week | 92 GB, in early October |
| Last 30 days | 37 GB |
| Older files rewritten in a day | 1.1 GB |
| Files over 1 GB in the last 90 days | 14, totalling 108 GB |

## What the backup measured

**Until 22:25 on 2026-12-23 every run stored one folder's listing of 532 MB, whatever changed.** It's the listing of `~/Library/Containers`, where every sandboxed app has a folder. In an attribute of that folder, `com.apple.data-container-personality`, macOS keeps the app's icon and name: 443 MB in 336 folders here. restic puts attributes into the listing, and stores a changed listing again as a whole. In every backup until then, something in one of the 900 folders had changed. restic 0.20.0 has no setting for it. A fix is planned for a later repository format ([#3643](https://github.com/restic/restic/issues/3643), [#21775](https://github.com/restic/restic/issues/21775)).

| Backup | Stored | Without that listing |
|---|---|---|
| 2026-12-23, 09:20, 35 seconds after the one before | 591 MB | 59 MB |
| 10:00 | 789 MB | 257 MB |
| 11:00 | 1,161 MB | 629 MB |
| 12:00, the first with 188 GB more left out | 637 MB | 104 MB |
| 12:05 | 540 MB | 7 MB |
| 22:32, the first without `~/Library/Containers` | 21 MB | |
| 22:33 | 2 MB | |
| 2026-12-24, 00:00 to 17:00, 18 hourly ones | 73 MB on average, from 16 to 306 MB | |
| 12:30, only `~/Library/Containers` | 788 MB | 256 MB |

**Leaving out what comes back by itself** ([design.md](design.md#left-out-because-it-comes-back)) cut the files' share. Before, most of it was a few databases that are rewritten all the time: a menu bar monitor's history, macOS's usage records, a hidden photo library, a feed reader and a sync tool's index. Those are left out now. What's left is mostly Messages, Mail's index and Claude Code's records.

**So that folder is backed up by itself, once a day** ([design.md](design.md#the-mac)). The daily backup stored 535 MB the first time, nearly all of it the listing, and the hourly ones store what changed. On 2026-12-24, 10 of 18 stored less than 50 MB, and at their average a day comes to 1.7 GB [I].

**The listings pile up in two places,** on backup-01 and in restic's cache on the Mac, `~/Library/Caches/restic`. After seven backups the cache was 4.0 GB. A week of hourly ones would have been up to 89 GB; a week of daily ones is under 4 GB, until the cleanup.

## What history costs

- **A new file** takes its space once. If it's deleted, it keeps that space until the last backup or snapshot holding it goes. That's about the same in every tool.
- **A rewritten file** is where they differ. ZFS snapshots of plain copies store it whole again, about 1.1 GB per snapshot. restic, Borg and Arq store less.

For plain copies with ZFS snapshots:

| Kept | Old versions | With today's 331 GB |
|---|---|---|
| 30 daily | 33–70 GB | up to 400 GB |
| 30 daily and 6 monthly | 40–430 GB | up to 760 GB |
| 30 daily and 12 monthly | 46–820 GB | up to 1.15 TB |

The low end is if nothing is deleted. The high end is if as much is deleted as added: a typical month for the first row, the 13-week average for the others. After a month like October, the first row would reach 160 GB. restic would come in up to about 50 GB lower, before compression.

## What the numbers miss

- **Deleted files don't show up,** so real churn is higher. Moved and renamed files don't show up either.
- **13 weeks is as far back as this goes.** Before late September most weeks show 2 GB or less. Either older files have been deleted, or something changed on the Mac then.
- **673 files or folders couldn't be read,** which could include Mail and Messages.
- **The daily figure for rewritten files is one day's.** The same files seem to change every day, since a whole week shows only 1.3 GB of them.

## Measuring again

Replace `<folder>` with the one the backup leaves out. This prints totals only.

```bash
find ~ -type f -mtime -91 -not -path "*/Library/Caches/*" -not -path "*/Library/CloudStorage/*" -not -ipath "*orbstack*" -not -path "$HOME/<folder>/*" -print0 2>/dev/null | xargs -0 stat -f '%m %B %b' 2>/dev/null | awk -v now="$(date +%s)" '{w=int((now-$1)/604800); if(w<0)w=0; t[w]+=$3; if(now-$1<86400 && now-$2>86400) r+=$3} END {for(i=0;i<13;i++) printf "%.1f ", t[i]*512/1e9; printf "GB per week, newest first; %.1f GB of older files rewritten in the last day\n", r*512/1e9}'
```
