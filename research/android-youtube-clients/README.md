# YouTube clients for Android, for the Surface Duo (2026-12-05)

Which YouTube app should the Surface Duo (1st gen) run?
- On 2026-12-05 its setup removed the stock YouTube and YouTube Music apps
  (`ansible/playbook-surface-duo.yaml`). Before the reset it ran NewPipe from F-Droid.
- The phone is on Android 12L with a Snapdragon 855.
- It has no Google account, and it gets its apps from Obtainium, F-Droid and Aurora.

Researched 2026-12-05 from each project's repository, releases and issue tracker, F-Droid and
IzzyOnDroid metadata, and yt-dlp's changelog. Other web pages came through a summarizing fetch tool
and were not checked word for word. Nothing was installed on the phone or read from it. **[I]** marks
inference.

## Bottom line

- **YouTube broke every client researched several times in 2025–2026.** It brought in PoToken attestation and
  SABR-only streaming, and it withdrew one streaming client after another. What separates the
  clients is how fast each ships a fix: [keeping-up-with-youtube.md](keeping-up-with-youtube.md).
- **Recommendation: PipePipe 5.6.2, from its GitHub releases through Obtainium.**
  - It fixes breakage fastest of the open-source clients. Of the 12 breaks reported against it in
    2026, 11 were fixed within 13 days (median 6).
  - It has its own SABR implementation, which NewPipe lacks and works around.
  - SponsorBlock, Return YouTube Dislike and DeArrow are built in.
  - Its default codecs, VP9 and HEVC, are ones the Snapdragon 855 decodes in hardware.
  - **Its costs:** one developer, and when its own decipher fails it asks the developer's
    server.
- **NewPipe is the fallback.** A team maintains it, but its 2026 fixes took 2–93 days, and two
  playback defects have been open for 82 and 137 days.
- **Grayjay fixes fastest of all, but sends telemetry on every launch, with no setting to stop
  it.** Its website says it "does not track you out of the box".
- **Morphe,** the successor to ReVanced, is the official app without ads. The cost is Google's own
  app and analytics, a microG fork, and re-patching by hand on every update.
- **Dead or stalled:**
  - ReVanced has had no release since 2026-06-02.
  - ReVanced's GitHub repositories have been DMCA-blocked since 2026-03-24.
  - Tubular and Clipious are archived.
- **None of the clients checked uses the Duo's hinge.** Run it on one screen:
  [fit-surface-duo.md](fit-surface-duo.md).

## What the choice has to meet

Inferred from the owner's choices on 2026-12-05, not stated by them:
- **No Google account.** The phone has none; Play services and WebView update without one.
- **No telemetry.** SwiftKey was removed for phoning home, and its replacement was checked for
  the INTERNET permission.
- **Open source preferred.** FUTO's source-available licence was accepted for the keyboard.
- **Maintenance leads, because a YouTube client is network-facing.** Here that means how fast a
  fix ships after YouTube breaks it, because until then there is no video.
- **Installs and updates through Obtainium or F-Droid.**

## How fast each client recovers

The window is 2025-12-01 to 2026-12-05. Detail and issue links are in
[keeping-up-with-youtube.md](keeping-up-with-youtube.md).

| Client | Releases in the window | Latest | Breaks reported in 2026 | Open playback defects |
|---|---|---|---|---|
| PipePipe | 24 stable, 35 beta | 5.6.2, 2026-12-03 | 11 fixed in 1–13 days (median 6); 1 open | stops at 59 s (#3007, since 10-08); switching endpoint works around it |
| NewPipe | 12 | 0.29.3, 2026-11-10 | 5 fixed in 2–93 days (median 13); 2 open | HTTP 403 partway through (#13824, 82 days); livestreams cut at ~30 s (#13710, 137 days) |
| LibreTube | 8 | 32.1, 2026-08-20 | 5 fixed in 2–82 days (median 30); 1 fixed on master only | some videos fail under SABR (#8698, reported 102 days ago; the fix is unreleased) |
| Grayjay | 72 app tags; YouTube plugin updated from FUTO's server | 421, 2026-12-03 | 10 closed, 8 of them within 9 days | none found |
| Morphe | 59 stable patch releases | 2.5.0, 2026-12-04 | the big breaks closed in 0–4 days | no playback after update (11-28); buffering (11-30); stops at 1:00 (08-28) |
| ReVanced | 9 stable patch releases, none since June | 6.2.1, 2026-06-02 | the last fix took 13 days | YouTube fixes made since August, unreleased |

## Decision: which client goes on the Duo

**The question:** which client to install, given the requirements above. Five are live
candidates; the rest are under "Ruled out".

**A. PipePipe 5.6.2** (InfinityLoop1308/PipePipe; GPL-3.0; package
`InfinityLoop1309.NewPipeEnhanced`)
- **For:**
  - **Fastest fixes of the open-source clients in 2026, median 6 days.**
    - On the break it shared with NewPipe ("The page needs to be reloaded", 2026-01-21), it
      shipped a fix in 3 days to NewPipe's 7.
    - Every YouTube issue opened against it in the last 30 days is closed.
  - **It implements SABR**, YouTube's streaming protocol (5.2.0–5.2.1, July 2026). NewPipe
    doesn't, and that gap is behind NewPipe's open 403 (#13824). After 2-second stalls, 5.2.5
    (08-07) reset its default endpoints to DASH; which endpoint is the default today wasn't read.
  - **SponsorBlock, Return YouTube Dislike and DeArrow are built in,** plus keyword and channel
    filters and Shorts blocking. NewPipe has none of these.
  - **Its default codecs suit this chip.** VP9 and HEVC are on and AV1 is opt-in, which matches the
    Snapdragon 855's hardware decoders, so the CPU isn't left decoding AV1 [I].
  - **No account is needed, and it is GPL-3.0.**
  - **F-Droid ships the developer's signed build,** so the F-Droid, IzzyOnDroid and GitHub builds
    can replace one another without a reinstall [I].
  - **24 releases in 12 months.** Obtainium sees each GitHub release as it ships; F-Droid lags
    2–4 days, by the developer's own account.
- **Against:**
  - **One developer:** 101 of the repository's contributions, against 3 for the next contributor.
    Tubular, a single-maintainer NewPipe fork, was archived in 2026.
  - **A fallback to the developer's server.**
    - When its local decipher fails, it sends the YouTube player ID and the n/sig challenge
      value to `api.pipepipe.dev`.
    - That shows the server the phone's IP and the time of playback, but no device data [I].
    - How often it fires, and whether it can be turned off: not found.
  - **ACRA crash reporting and a built-in update checker.** Whether either sends anything without
    asking was not read.
  - **It needs the system WebView** to make PoTokens. Playback fails if DNS blocks `google.com` or
    `googleapis.com` (#2757).
  - **A hard fork since 2022.** It takes nothing from NewPipe, so every fix waits on its one
    developer.

**B. NewPipe 0.29.3** (TeamNewPipe; GPL-3.0; `org.schabi.newpipe`)
- **For:**
  - **It has a team,** so it survives one person leaving. NewPipe e.V. has paid two developers
    part-time since 2024.
  - **For YouTube it needs no server but YouTube's and Google's.** It deciphers on the phone in
    Rhino and makes PoTokens in the WebView. Crash reports go out only when the user sends them
    [I].
  - **F-Droid ships the developer-signed reproducible build** [I].
- **Against:**
  - **Slow fixes:** 2–93 days in 2026, median 13. Two playback defects are open:
    - a 403 partway through playback (#13824, since 2026-09-14);
    - livestreams cut after ~30 s (#13710, since 2026-07-21).
  - **The team calls itself "struggling to keep up".**
    - It put the old codebase on hold to finish a rewrite that has no 1.0 date.
    - 0.28.1 (2026-01-11) ended a 164-day gap since 0.28.0, and there were 84 days between
      0.29.1 and 0.29.2.
  - **No SABR** (#12248, open since 2025-05-04). It plays through a client YouTube hadn't yet locked
    down, and on 2026-09-14 YouTube began enforcing PoTokens on that one too.
  - **No SponsorBlock, Return YouTube Dislike or DeArrow.**
  - **Its "Default video format" setting picks a container, not a codec.** AV1 and H.264 are both
    MPEG-4, so the default can't rule out AV1 [I]. WebM gives VP9 [I].

**C. LibreTube 32.1** (libre-tube; GPL-3.0; `com.github.libretube`)
- **For:**
  - **It no longer needs a Piped instance.** Extraction is local by default; Piped serves only
    optional account sync. It has its own SABR client.
  - **SponsorBlock, Return YouTube Dislike and DeArrow are built in.** Its policy says no tracking,
    and code search found no crash reporter.
- **Against:**
  - **No stable release in 107 days.** A SABR failure reported 102 days ago (#8698) is fixed only on
    master, and a nightly still failed on 09-22.
  - **Slow fixes:** 2–82 days in 2026, median 30.
    - On the playlist fix, which took 69 days, a maintainer said a release comes "once someone
      does the work".
    - It has two core maintainers.
  - **The codec preference was removed in v0.30.0.** Which codec it plays on the Snapdragon 855 is
    unknown.
  - **F-Droid signs it with F-Droid's own key,** so moving between the F-Droid and GitHub builds
    means a reinstall [I].

**D. Grayjay 421** (FUTO; Source First License 1.1; `com.futo.platformplayer`)
- **For:**
  - **The fastest fixes.**
    - YouTube support is a plugin that FUTO updates from its server, without an app release.
    - 8 of its 10 breaks in 2026 closed within 9 days.
    - #3570 was fixed server-side the next day, with "no need to update".
  - **AV1 is off by default.**
  - **The only client here besides Google's own app (under Morphe) that casts to Chromecast.** It
    also does FCast and AirPlay, plus device sync, playlist downloads and other video platforms.
  - **A FUTO project with about eight active authors.**
- **Against:**
  - **It sends telemetry on every launch of a release build,** with no setting to stop it.
    - The payload is a random UUID, the app version, build type, brand, manufacturer, model, SDK
      level and enabled plugins.
    - It goes to `logs.grayjay.app/telemetry` (`StateTelemetry.kt`; `StateApp.kt` lines 569–572).
    - This is the SwiftKey problem again.
  - **More FUTO servers.** The YouTube plugin sends YouTube's player code to `solver.grayjay.app`
    to decipher it; #3570 was fixed there. How often it does so, against deciphering locally, wasn't
    read. It falls back to `srv.harbor.social` for the home feed.
  - **An old bundled engine.** Plugins run on V8 13.8 (Javet 4.1.5, June 2025), while current Javet
    ships V8 15.8.
    - That is about 20 Chrome releases of engine fixes behind, in a network-facing app [I: V8 and
      Chrome versions map one to one].
    - What it runs is FUTO's plugin, not web pages, so the exposure is narrower than a browser's
      [I].
  - **Source-available, not open source.**
  - **SponsorBlock, Return YouTube Dislike and DeArrow are off by default.**
  - **No easy rollback.** It is not in F-Droid or IzzyOnDroid, and FUTO's own repository keeps only
    the newest build.

**E. Morphe patches 2.5.0 on the official YouTube app** (MorpheApp; patches GPL-3.0)
- **For:**
  - **It is YouTube's own player and interface,** with casting and livestreams.
  - **Patches ship about weekly:** 59 stable releases in 2026. They support YouTube up to
    21.35.448 as stable and up to 21.47.483 as experimental. Today's YouTube is 21.47.484.
  - **It removes ads** and adds SponsorBlock, Return YouTube Dislike, DeArrow, background play and
    downloads. It can turn AV1 off.
  - **A team:** four contributors with more than 200 commits each.
- **Against:**
  - **The app is Google's closed YouTube.** No patch removes Google's analytics [I].
  - **It needs MicroG-RE,** a Google-services stand-in that runs beside Play services. The patched
    app asks for it on first launch, signed in or not [I].
  - **Every update is manual.**
    - Get the exact supported YouTube APK (APKMirror), patch it on the phone, then install.
    - Obtainium can track Manager and MicroG-RE, but not the patched app.
  - **Breakage is frequent.**
    - Playback issues opened 08-28, 11-28 and 11-30 are still open.
    - 962 issues were opened in the last 30 days.
  - **It is in a DMCA fight with ReVanced, with notices both ways.** ReVanced's GitHub repositories
    have been blocked for 256 days so far, and the same lever exists against Morphe's [I].

**Recommendation: A, PipePipe, from its GitHub releases through Obtainium (the arm64-v8a APK).**
- **It meets the requirements as far as they were checked:** no account, GPL-3.0, no telemetry
  found (ACRA and the update checker weren't read), hardware-decodable codecs by default, and
  Obtainium.
- **On the criterion that leads, it is the fastest open-source client by a wide margin.**
- **Its weakness, the bus factor, matters less than it looks.** Changing clients costs an install
  and a subscription import (open question 2). A stalled PipePipe means moving to NewPipe, not
  losing YouTube.
- **Grayjay fixes faster still, and casts,** but it fails the telemetry requirement the way
  SwiftKey did, and contradicts its own site in doing so.
- **NewPipe is the better-staffed project,** but it is the fallback, not the pick:
  - in 2026 it fixed far slower than PipePipe;
  - its open 403 comes from the SABR work it hasn't done.
- **Morphe fails three requirements at once:** no telemetry (Google's analytics stay), open source,
  and Obtainium.
- **GitHub over F-Droid, because fixes reach GitHub 2–4 days sooner.** Both are developer-signed,
  so a later move between them needs no reinstall [I].

**What would change it.**
- **PipePipe stops shipping:** a month with no release while YouTube playback is broken. In 2026
  its fixes took 13 days at most, #3007 aside. Move to NewPipe.
- **PipePipe proves to phone home:** the `api.pipepipe.dev` fallback fires in routine playback, or
  ACRA or the update checker sends without asking. Move to NewPipe.
- **NewPipe ships SABR,** closing #13824: NewPipe, for the team and no third-party server.
- **Grayjay adds an off switch for launch telemetry:** it becomes the strongest candidate, on fix
  speed and features.
- **Casting to a Chromecast or Google TV starts to matter:** Grayjay, accepting the telemetry, or
  Morphe, accepting Google's app and MicroG.
- **A YouTube Premium subscription:** the official app, signed in. That needs a Google account on
  the phone, which it currently does without.
- **LibreTube resumes regular releases and ships its SABR fix:** LibreTube, for two maintainers and
  no fallback server.

## Ruled out

- **ReVanced:** it has stalled.
  - No patches release since 2026-06-02 (186 days).
  - Support stops at YouTube 20.40.45, a major version behind today's 21.47.484.
  - The YouTube fixes it has made since August are unreleased.
  - Its GitHub repositories have been DMCA-blocked since 2026-03-24.
- **ReVanced Extended (inotia00):** discontinued 2025-12-31 and archived. It points users to Morphe.
- **RVX (anddea):** one maintainer.
  - The last stable release, v4.3.0 (2026-09-28), stops at YouTube 21.13.164.
  - It is moving to the Reseam patcher (v5.0.0-dev.1, 2026-12-02).
  - Morphe does the same job with a team and weekly releases.
- **Tubular:** archived.
  - Its last release, 0.28.4 (2026-03-09), lacks every NewPipe YouTube fix since.
  - F-Droid marks it "No longer maintained", and its README points to PipePipe and Morphe.
- **Tubular-Revived:** NewPipe 0.29.3 plus SponsorBlock and Return YouTube Dislike. It shipped
  NewPipe's last four releases within a day each (0.28.8 took 17 days).
  - It calls itself "maintenance mode" and installs as a new package.
  - It can't fix YouTube faster than NewPipe does.
- **BravePipe:** still on a NewPipe 0.28.8 base (v0.28.8-2.8.3, 2026-10-15), so it lacks NewPipe's
  0.29 fixes [I].
- **SkyTube:** active (v3.006, 2026-12-03) and built on TeamNewPipe's extractor. Not assessed
  further: its YouTube fixes wait on the same extractor work as NewPipe's [I].
- **Clipious** (an Invidious client): archived 2026-01-29 and removed from F-Droid 2026-12-01.
  "Cannot play any video" (#705, 2025-09-29) was never fixed, per a search summary.
- **FreeTube Android:** a beta that wraps desktop FreeTube in a WebView.
  - Its 2026 fixes landed 1–46 days after the report or the upstream fix.
  - It ranks AV1 first [I].
  - It has no downloads, Return YouTube Dislike or casting.
- **SmartTube:** "Not supported on phones and tablets". Its signing key was stolen in late 2025.
- **The official YouTube app, signed out:** ads, and no background play or downloads (both are
  Premium).
- **Firefox with uBlock Origin and SponsorBlock:** it plays in the foreground with no new app.
  - Google blocked background play in browsers in January 2026; Firefox wasn't tested.
  - The background-play add-on was last updated 2024-11-25.
  - A stopgap for when every app is broken.

## Not covered

- **YouTube Music clients.** Music on this phone is Apple Music.
- **YouTube Kids,** which was on the phone before the reset. NewPipe has an open Kids regression,
  reported 2026-11-10 (#14015).
- **Self-hosting Piped or Invidious.** Nothing recommended here needs it;
  [candidates.md](candidates.md) has a paragraph on it.
- **Installing the app:** add it to Obtainium, then re-export
  `ansible/files/surface-duo/obtainium-export.json`, as for the other apps.

## Open questions

1. **Does PipePipe call home beyond the decipher fallback, and how often does the fallback fire?**
   - Reading PipePipeClient's ACRA sender and update checker answers the first part.
   - The second part: whether the phone's lookups of `api.pipepipe.dev` show up in the home DNS
     server's query log [I].
2. **Can PipePipe import a NewPipe export or Google Takeout subscriptions?** 5.3.0 added
   subscription import, but the formats weren't read. It matters for moving to PipePipe now and to
   NewPipe later.
3. **Which codec does NewPipe play on the Duo?** Its default setting can't rule out AV1, and the
   selection code wasn't read. It matters only if NewPipe becomes the client.
4. **Tracker scans.** Exodus Privacy returned empty pages for every app.

## Files

| File | What's in it |
|---|---|
| [candidates.md](candidates.md) | the census; PipePipe, NewPipe, LibreTube, Grayjay, Morphe and ReVanced in detail; the official app and Premium; the browser route; Piped, Invidious and self-hosting; the ruled-out clients; sources |
| [keeping-up-with-youtube.md](keeping-up-with-youtube.md) | what YouTube changed in 2025–2026; releases and fix times per client; fork lag; what is broken today; sources |
| [fit-surface-duo.md](fit-surface-duo.md) | the phone; codecs on the Snapdragon 855; two screens; Android version, Play services and WebView; install sources and signing keys; the servers each client calls; sources |
