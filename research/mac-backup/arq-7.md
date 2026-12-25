# Arq 7: how it behaves

Researched 2026-12-19 and 2026-12-20, for Arq 7.54 on macOS. **[I]** marks inference. Web pages came through a summarizing fetch tool and weren't checked word for word. "RN" is the [Mac release notes](https://www.arqbackup.com/download/arqbackup/arq7_release_notes.html). "Third-party" marks tools that worked out Arq's format on their own, mainly [arq-purge](https://github.com/theontho/arq-purge), tested on Arq 7.54 backups, and [arq-backup-tui](https://github.com/neoocean/arq-backup-tui), tested up to 7.44.1.

## Version and licence

- **7.54 was released on 2026-12-16** ([homepage](https://www.arqbackup.com/)). There were at least 27 releases in 2026, and there's no Arq 8.
- **$59.99 per computer,** with a year of updates, then $25 a year ([pricing](https://www.arqbackup.com/documentation/arq7/English.lproj/arq7Pricing.html)).

## What it writes at the destination

From the [data format](https://www.arqbackup.com/documentation/arq7/English.lproj/dataFormat.html) doc and Arq's own restorer, `arq_restore` ([GitHub](https://github.com/arqbackup/arq_restore)), unless marked.

- **Layout:** one folder per backup plan, holding small settings files, "packs" of small items and folder listings, larger chunks on their own, and one small record file per backup. The database lives on the Mac, not at the destination.
- **It never edits a file it has written.** Each file is uploaded under another name, then renamed into place (7.0.0.88). Only a few small settings files are rewritten, probably at each backup [I].
- **It can't rearrange data.** Every reference is a pack's path plus a byte offset and length (`arq7restore/Arq7BlobLoc.m`). Moving a chunk would mean rewriting everything that points at it. Neither release-note page mentions repacking or touching stored files.
- **It deletes whole files.** Thinning and the storage limit delete record files. Cleanup then deletes the packs and chunks nothing needs. A pack stays until all of it is unneeded, so some dead data remains. Nobody has published how much.
- **Pack sizes** (third-party, 117,934 packs): about 4–5 MB for small items and listings, and 41 MB for larger data.
- **Chunks:** a plan created in Arq 7.44.1 stored a 41 MB file as a 40,000,000-byte piece plus the rest (third-party). No release note since then mentions chunking, and the docs describe no setting. So new plans probably store files under 40 MB whole, and larger ones in 40 MB pieces [I].
- **Compression and encryption:** LZ4, then AES-256 with HMAC-SHA256.
- **A run that finds no changes saves nothing** (7.0.0.72).

## SFTP

Arq's docs have no SFTP page. These come from the release notes and Arq's blog.
- **Keys:** ed25519 works. RSA probably fails against Debian 13. Arq uses libssh2 1.10 (7.19.9), which signs RSA keys only the old way, and OpenSSH has refused that since version 8.8 [I].
- **Rename errors:** OpenSSH's basic SFTP rename won't replace an existing file ([sftp-server.c](https://github.com/openssh/openssh-portable/blob/V_10_0_P1/sftp-server.c)). In a third-party test of 7.54 to a Linux ZFS server, each of two large first uploads hit one such error, and five smaller runs hit none. Each error skipped that run's cleanup.
- **One 2024 report** describes Arq failing SSH key exchange entirely ([thread](https://www.reddit.com/r/Arqbackup/comments/1ewk1nn/), search snippet). Test against backup-01 first.
- **Tailscale SSH** works without a key (7.28.1). It takes over SSH on the tailnet address and needs a tailnet policy change ([Tailscale](https://tailscale.com/docs/features/tailscale-ssh)).

## Running on the Mac

- **Snapshots:** each backup reads from an APFS snapshot, so it's consistent.
- **Sleep:** "Prevent sleep during backup" stops idle sleep, but not closing the lid. A backup due during sleep starts on wake (7.38) [I].
- **Full Disk Access** follows Arq's developer signature, so it should survive updates [I] ([Eclectic Light](https://eclecticlight.co/2019/01/29/code-signing-for-the-concerned-5-signing-and-privacy-control/)). macOS 27.3 adds warnings to new grants and keeps existing ones ([mac-file-access.md](mac-file-access.md)).
- **The cache** is in `/Library/Application Support/ArqAgent/cache.noindex` and can't be moved. Its size follows the number of files: reports range from 22 MB to 56 GB, or about 10% of the data ([TidBITS](https://talk.tidbits.com/t/how-much-cache-space-do-your-backup-clients-burn/21365), [Tsai](https://mjtsai.com/blog/2026/05/07/arq-restore-notes/)).
- **Arq trusts its cache.** It doesn't check with the destination before reusing data [I] ([troubleshooting](https://www.arqbackup.com/documentation/arq7/English.lproj/troubleshooting.html)). If the destination goes back in time, Clear Cache rebuilds it from what's stored, which downloads a lot ([clear cache](https://www.arqbackup.com/documentation/arq7/English.lproj/clearCache.html)).
- **Mac metadata:** it keeps ACLs, extended attributes, creation dates, file flags and Date Added.

## Retention and errors

- **Thinning** keeps one backup per hour, day, week and month for the spans you set. "Limit storage used" deletes the oldest backups until it's under the limit ([backup plan](https://arqbackup.com/documentation/arq7/English.lproj/createBackupPlan.html)).
- **Any error in a run skips thinning, the limit and cleanup.** Files that always fail have to be excluded. Some system files in `~/Library/Daemon Containers` do on recent macOS ([MacRumors](https://forums.macrumors.com/threads/does-this-file-exist-for-you-milod-service.2430197/)).
- **Reports:** Arq emails after every backup, or only on errors, through your own SMTP server. It can also alert after a set number of days without backups. There's no webhook.

## Checking backups

- **"Back up and Validate"** downloads the data the newest backup uses, checks it, and re-uploads anything missing or damaged ([validate](https://www.arqbackup.com/documentation/arq7/English.lproj/validate.html)).
  - **Scope:** what the newest backup uses (Windows 7.5.1.0). Data that only older versions use isn't checked [I].
  - **Schedule:** Arq seems to run it by itself about every 30 days on SFTP (7.48) [I]. There's no setting for it, and `arqc` can't start it.
  - **Results** go to its log. Since 7.49, missing data found while loading the database is logged but not counted as an error, so it may not send an email [I].
  - **Speed:** about 12–14 MB/s in a third-party test, or roughly a day per TB [I].
- **Restoring** checks each piece of encrypted data as it decrypts, so damage should fail the restore [I].
- **The weekly full scan** catches changes the Mac's change notifications miss. It never ran until 7.49 fixed it in September 2026. 7.53.2, in December, fixed more missed changes: accented names, symlinks, and edits that kept a file's size and date.
- **Third-party checkers:**
  - arq-purge reads every version and checks each piece of data. It's 0.1.0a1, created 2026-12-19 by one person, with no releases, tested only on backups of about 32 GB.
  - arq-backup-tui checks less, and only up to Arq 7.44.1.
  - [arqfastrestore](https://github.com/stevekstevek/arqfastrestore) can't read the format 7.5x writes.

## Restoring

- **In the app:** browse backups by date, or search file names across them. Restore to a folder, or drag to Finder ([restore](https://www.arqbackup.com/documentation/arq7/English.lproj/restore.html)).
- **Without Arq:** `arq_restore` is open source, but its code can't read what 7.40 and later write.
- **Large restores are slow.** One from Glacier in 2026 took days ([wincent.dev](https://wincent.dev/blog/arq-restore)).
- **`arqc`** can start, stop and pause backups, and list plans, but it has no restore command ([arqc](https://www.arqbackup.com/documentation/arq7/English.lproj/arqc.html)).

## Track record

- **2017, Arq 5:** cleanup deleted data still in use ([blog](https://arqbackup.com/blog/arq-5-8-5-for-mac-fixes-a-bad-bug)).
- **2022–2023, Arq 7:** retention deleted backups people wanted to keep (RN).
- **2026, Arq 7:** missed changes, as above (7.49, 7.53.2).
- No public report was found of Arq 7 corrupting its stored data by itself.
