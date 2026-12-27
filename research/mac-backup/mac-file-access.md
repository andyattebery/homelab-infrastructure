# macOS file access: getting it, keeping it, and what happens without it

Researched 2026-12-21, for macOS 27.2 and 27.3. **[I]** marks inference. The signing test ran on macOS 27.2 the same day. The build signs every version of resticprofile, through a topgrade hook. The launcher app was never built: it's material for the owner's own Mac app, later.

**Every third-party tool has the same ceiling: Full Disk Access.** With it, they can all read the same files in the home folder, except those that macOS keeps closed even then (the last section). What differs is keeping it, and what the tool does when a file is blocked.

| Tool | Keeping access | When macOS blocks a file |
|---|---|---|
| restic with resticprofile | lost at every upgrade, unless every version is signed (tested on 27.2, and what the build uses) or a signed app holds it (not built) | the run fails, and can be reported ([restic.md](restic.md)) |
| CCC | should survive updates [I] | reported in its history and by email |
| Arq | should survive updates [I] | counted as an error, and emailed |
| Borg with Vorta | should survive updates [I] | **counted as a success.** Only its window and log mention warnings ([code](https://github.com/borgbase/vorta/blob/v0.12.2/src/vorta/scheduler/execution.py#L26-L27)). |
| Time Machine | nothing to grant | |

## Why restic loses it

macOS ties the access to a program's signature. Homebrew's programs carry only the ad-hoc signature Apple's linker adds, so macOS recognises them by the hash of their exact contents, and every new version is a stranger.

macOS checks the program a job started, not the programs that one starts: they inherit its access. That's why every command run in Terminal gets Terminal's access ([Crosley](https://blakecrosley.com/blog/macos-full-disk-access-ai-agents)). In the signing test below, restic read everything with the access given only to resticprofile, which starts it.

## The launcher app: not built

A small app, `ResticLauncher.app`. launchd would start its program, which starts resticprofile with the arguments it was given. The app would hold the access, and resticprofile and restic would inherit it, so Homebrew could upgrade them freely. Its Local Network permission would belong to a program that doesn't change when they do, so it should last [I], and the backup could use the LAN.

**Not built.** The owner chose signing every version for now (below), and a Mac app of their own later, built as an Xcode project. That app would back up over the LAN at home, pause while they travel, and hold its own permissions. A launcher put together by hand (a folder, an Info.plist, the compiler) was rejected.

**Why an app could still be needed:** on 27.3, adding an app with + is the way Apple's steps describe, and nothing says a bare program can still get full access. If the Mac on 27.3 can't grant the signed resticprofile afresh, an app is needed then. An app's grant follows its identifier and signature, and `tccutil reset SystemPolicyAllFiles <identifier>` takes it away.

- **Granting an app:** on 27.2, + in Full Disk Access, select the app, confirm. On 27.3, +, select the app, "Bypass System Protections" rather than choosing folders, a confirmation for each listed category, "Turn On Full Disk Access", your password ([Apple](https://support.apple.com/149699)).
- **It would start resticprofile as a separate process and wait for it.** If it replaced itself with resticprofile, macOS would check resticprofile instead [I].
- **An app signed with an Apple Developer ID** ($99 a year) and notarized would remove the risk below that Apple refuses homemade certificates, but not that it narrows inheritance.

## Signing every version: what the build uses

resticprofile itself carries the access: every new version is signed with the same certificate and identifier. The role `restic_client_macos` keeps a copy at `~/.local/libexec/restic-backup/resticprofile`, signed under the identifier `local.backup.resticprofile`, and topgrade runs its signing script after every upgrade. The script signs a new version beside the copy, checks the signature, and only then replaces it.

- **The certificate:** self-signed, for code signing, made by a script in the role (openssl and `security import`) to last ten years. It costs nothing and needs no Apple developer account. macOS's requirement for the copy is its identifier and that certificate.
- **Why a certificate:** without one, Apple's linker still signs the program ad hoc, and macOS would know it only by the hash of its exact contents, so a new version would lose the access. Apple is also moving toward every program carrying a real signature.
- **Granting it:** on 27.2, + in Full Disk Access, Cmd-Shift-G, the copy's path, confirm. `tccutil` can't take it away from a program outside an app: remove it in System Settings.
- **The access is open to anything running as you** [I]. A program could change resticprofile's settings to run its own commands.
- **Apple could close it,** and the owner chose it knowing that. Apple could refuse Full Disk Access to programs with a homemade certificate, or narrow inheritance, for example to programs signed like the parent [I]. The backup would then fail loudly.

**The signing test, on 2026-12-21, on macOS 27.2,** with a job that launchd started and that read `~/Library/Safari`. "Older" is restic 0.19.1 with resticprofile 0.34.0, and "newer" is 0.20.0 with 0.35.0. In order:

| What ran | Result |
|---|---|
| older, signed, no access granted | blocked, and reported as a failure |
| older, signed, with Full Disk Access for resticprofile only | read everything |
| **newer, signed, settings untouched** | **read everything** |
| newer, as published | blocked |
| newer, signed, put back | blocked, until the access was switched on again by hand |
| both signed, swapped back and forth for five runs | read everything, every time |

- **One run of an unsigned copy switches the access off,** for signed copies too. This check accepted the signed copies and rejected the published ones:
  ```bash
  codesign --verify -R='identifier "local.backup.resticprofile" and certificate leaf = H"<SHA-1 fingerprint of the certificate>"' <file>
  ```
- **A free self-signed certificate is enough.** yabai documents it for its own permission ([wiki](https://github.com/koekeishiya/yabai/wiki/Installing-yabai-(from-HEAD))), and other projects do it for Full Disk Access ([example](https://github.com/jnahian/junction/pull/28)).
- **Apple doesn't document it for Full Disk Access.** Its signing guide says self-signed programs work for parts of macOS that only check that a program is validly signed and still the same one, such as the keychain ([TN2206](https://developer.apple.com/library/archive/technotes/tn2206/_index.html)).
- **It takes** a script that topgrade's `[post_commands]` runs to copy, sign and check each new version ([example config](https://github.com/topgrade-rs/topgrade/blob/main/config.example.toml)), and a fixed place for the copy, since Homebrew installs each version in a new folder. An upgrade by `brew upgrade` alone leaves the copy on the old version until the next topgrade run.

**The build, on 2026-12-21, on macOS 27.2.** It repeats none of the signing test, only what was new:

| What ran | Result |
|---|---|
| Homebrew's resticprofile 0.35.0, signed into the copy by the script, freshly granted, with restic 0.20.0 | read everything (3,087 files, none blocked) |
| `topgrade --dry-run` | lists the signing script among the commands it runs after the upgrades |
| the whole home folder, a dry run started by launchd, on 2026-12-23 | macOS's privacy checks refused nothing in 1.37 million files. Six items failed for other reasons, such as belonging to root |

## Local Network access

Since macOS 15, a job started by launchd needs permission to reach devices on the local network, and can fail with "no route to host" without it ([resticprofile](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/docs/content/schedules/launchd.md)). Programs running as root and daemons that launchd starts don't need it, but launchd agents do, and addresses reached over a VPN don't count ([Apple TN3179](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy)). `tccutil` has no service for it, so it's removed in System Settings.

**Tested on 2026-12-21, on macOS 27.2, with signing every version:** backup-01's LAN address was blocked until the permission was given, and blocked again after every change of version, signed or not. Its tailnet name never needed it.

So the build uses only tailnet names, Healthchecks included. Every backup goes through WireGuard, at home too, though backup-01 is on the same 2.5GbE LAN. That shows most on the first backup and on big restores. An app's permission would belong to a program that doesn't change when restic and resticprofile do, so it should last [I]: one reason for the owner's Mac app.

## What macOS 27.3 changes

27.3 came out on 2026-12-14, and 27.3.1 on 2026-12-21 ([Apple](https://support.apple.com/en-us/100100)).

- **New grants are harder.** macOS offers to choose folders instead. Full access is behind "Bypass System Protections" and a confirmation for each category ([Apple](https://support.apple.com/149699), [Bombich](https://support.bombich.com/hc/en-us/articles/20686443528727)).
- **Backup apps can keep the simpler prompt,** through an entitlement ([Apple's release notes](https://developer.apple.com/documentation/macos-release-notes/macos-27_3-release-notes)). CCC's maker says CCC gets it ([release notes](https://support.bombich.com/hc/en-us/articles/20686469389719)). An app you build and sign yourself doesn't, and goes through the longer steps above.
- **Access granted before the update stays** (Apple's release notes, and [TidBITS](https://tidbits.com/2026/12/08/macos-27-3-makes-app-permissions-scarier-and-more-confusing/)). That doesn't count here: after the Mac's update the access is removed and granted again, so a carried-over grant can't hide a break. Then the signing tests run again.
- **Nothing says whether a program outside an app bundle can still be given full access.** The fresh grant after the update finds out. If it's refused, the owner's Mac app is needed then. Apple's notes don't mention command-line programs ([Crosley](https://blakecrosley.com/blog/macos-full-disk-access-ai-agents)).

## What macOS 27 locks

macOS 27 blocks other programs from the data folders of eight apps: Chrome, Brave, Edge, Firefox, Discord and three crypto wallets. Apple hasn't documented it, and can add to the list without a macOS update ([Reguła](https://wojciechregula.blog/post/golden-gate-appdata-protection/)).

Full Disk Access gets past it: on macOS 27.2 the backup read Firefox's folder (1,374 files) and Discord's (36,551). A bug report about Firefox's folder gives it as the workaround ([playwright #42768](https://github.com/microsoft/playwright/issues/42768)). One article guesses the opposite ([Mac Souverain](https://macsouverain.com/en/macos-27-application-support-protection/)).

## What stays closed, even with Full Disk Access

A backup program can't open some files, whatever its access. The error is "operation not permitted", the same as for a privacy block. Whether a file opens depends on its data protection class, a letter in Apple's guide and a number in macOS:

| Class | Who can open the file | Seen on macOS 27.2 |
|---|---|---|
| A and B (1 and 2) | nobody while the screen is locked | Spotlight's index, usage records, Maps, a location service, pictures of widgets, and two files of `duetexpertd`, which suggests apps |
| F (6) | only the program that made it, whether the screen is locked or not | two of Siri's compiled speech models |
| C (3) | every program with the access | what is in the backup: Messages, Safari's history, and all 688,700 files of the newest backups that still existed on 2026-12-26 |

**Those of class A, B and F were all macOS's own data, in `~/Library`.**

- **A and B close with the screen here.** During the first backup, on 2026-12-23, the screen was locked for 35 minutes and 153 files failed. The dry runs before it, with the screen unlocked, had no such error. Tried on 2026-12-27 with files of class A made for it: 10 seconds after the lock they couldn't be opened any more. [Apple's guide](https://support.apple.com/guide/security/secb010e978a/web) describes that for the iPhone and iPad. For a Mac it says that the key goes when the last user logs out.
- **F isn't in Apple's guide.** The letter and the number are in Apple's code ([xnu](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/sys/content_protection.h)). For the older HFS it's for swap files, which nobody can open again once they're closed ([hfs](https://github.com/apple-oss-distributions/hfs/blob/main/core/hfs_cprotect.c)). On 27.2 the program that made such a file can. Tried on 2026-12-26 with files made for it, on an unlocked screen: `cat`, `cp`, restic and even a rebuilt version of the same program were refused. The program itself could open its file, also when it was started again. So an app could keep real data that way, and no backup program could read it [I].
- **Siri's come back at every login.** Every run failed on them from the login of 2026-12-26 until they were left out, on an unlocked screen too. They broke other people's backups on macOS 15 ([Jeff Johnson](https://lapcatsoftware.com/articles/2025/2/4.html)): Siri makes the folder again at every login, even when it's switched off ([his second article](https://lapcatsoftware.com/articles/2025/4/3.html)). So deleting it doesn't help.
- **restic opens only files that are new or changed** ([code](https://github.com/restic/restic/blob/v0.20.0/internal/archiver/archiver.go)). So one of class A or B fails until a run on an unlocked screen has read it, and again after a change. On the locked screen of 2026-12-27 restic failed on a new and a changed one, and kept the unchanged one in the backup. One of class F fails every run.
- **Lost access looks different.** Then restic can't list whole folders, and says `openfile for readdirnames failed: open <folder>: operation not permitted`. For a closed file it says `open <file>: operation not permitted`.
- **Finding them:** `getattrlist` with `ATTR_CMN_DATA_PROTECT_FLAGS` reads a file's class without opening it, and needs no access if you know the path. Of 1.37 million files on 2026-12-23, 151 were of class A or B, in six places.
- **New ones turn up.** Fifteen minutes after that count, macOS made two in a folder that had none, and three days later came Siri's. A scan foresees only some: a new file takes its folder's class, and on 2026-12-26 only Screen Time's `com.apple.ScreenTimeAppIntentsExtension` had folders of class A. But a program can also choose the class itself. The build leaves out all that were found. If one turns up elsewhere, runs fail on it, with everything else stored, until it's on the list too.
