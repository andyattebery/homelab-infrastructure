# Keeping up with YouTube, 2025–2026

Researched 2026-12-05. **[I]** marks inference.
- **Fix dates:** a fix date is the release that shipped the fix. For Grayjay and Morphe it is the
  issue's close date, or a maintainer's "fixed" comment, which may not be a release.
- **Days** run from the first report to the fix.
- **Release counts** cover 2025-12-01 to 2026-12-05.

## Why this leads

For a YouTube client, falling behind shows up first as no video. YouTube changes how clients may
fetch streams every few weeks, and each change breaks some clients until they ship a fix. So the
measures that matter are time to fix and what is broken today.

## What YouTube changed

Taken from yt-dlp's changelog and issues, which track YouTube closely, and from the clients' own
trackers.
- **2025-01:**
  - yt-dlp split PoTokens for streaming and player requests (01-26).
  - NewPipe hit "IOS player response is not valid" twice (01-17, 01-31). Its 0.27.6 then added
    the integrity checks "now required by Google".
- **2025-02-26:** the `web` client gets only SABR formats (yt-dlp #12482, still open).
- **2025-03:**
  - All `tv` client videos became DRM-protected (03-08).
  - Signature and n-parameter extraction broke on three player versions (03-20 to 03-26).
  - SABR enforcement reached NewPipe (03-25).
- **2025-06-20:** `ios` m3u8 formats return 403.
- **2025-09:** yt-dlp warned that YouTube's changes mean "the built-in JS interpreter will soon be
  insufficient" (#14404, 09-23). `mweb` returned 403 even with a PoToken (09-24). From yt-dlp
  2025.11.12, an external JS runtime is required.
- **2026-01:** 403s on several of yt-dlp's clients. "The page needs to be reloaded" hit NewPipe,
  PipePipe and LibreTube (reported 01-21 to 01-23).
- **2026-03-08:** SABR was enforced on the client NewPipe used. Its streams fell to 360p MP4 with no
  separate audio.
- **2026-05-20/21:** channel tabs and feeds changed.
- **About 2026-06-27:** YouTube shut every non-SABR stream method PipePipe used, signed-in users
  included.
- **2026-07-21:** livestreams started cutting out after about 30 s in NewPipe.
- **2026-08:**
  - ANDROID and IOS clients came to need "poTokens nobody can generate" (NewPipeExtractor #1529,
    08-06).
  - `android_vr` began returning 403s. yt-dlp swapped it for `visionos` on 2026-08-19.
- **2026-09-14:** PoTokens were enforced on that VISIONOS client too, so playback stops with a 403
  partway through (NewPipe #13824).
- **2026-10-12:** `tv_samsung` formats became DRM-protected.
- **2026-11:** YouTube served HTML instead of JSON (PipePipe #3117, 11-11). yt-dlp dropped `web`
  from its default clients (11-23).
- **Bot checks.** "Sign in to confirm you're not a bot" gets a custom error in the extractor since
  0.25.0. PipePipe's source says YouTube serves a bot-check page "when it considers the address to
  be too busy".
- **Against patched apps and ad blockers:**
  - In April 2024, YouTube announced stronger enforcement against ad-blocking third-party apps;
    users saw buffering or "content not available on this app".
  - In June 2024, it tested server-side ad injection, which broke SponsorBlock's timestamps.
  - In 2026, "playback stops at 1:00" appeared in Morphe and ReVanced issues. Morphe answered it by
    minting PoTokens itself.
  - Account warnings or bans for client users: none found.

## Releases

| Client | Releases in the window | Latest | Days since | Longest gap in the window |
|---|---|---|---|---|
| PipePipe | 24 stable, 35 beta | 5.6.2, 2026-12-03 | 2 | 32 days (4.7.7 → 4.7.8) |
| NewPipe | 12 | 0.29.3, 2026-11-10 | 25 | 84 days (0.29.1 → 0.29.2); before that, 164 days ended by 0.28.1 on 2026-01-11 |
| LibreTube | 8 | 32.1, 2026-08-20 | 107 | 107 days, still running |
| Grayjay | 72 app tags; the plugin updates separately | 421, 2026-12-03 | 2 | no tags in June, August or September; plugin commits continued |
| Morphe | 59 stable patch releases (since 2026-01-01) | 2.5.0, 2026-12-04 | 1 | about weekly |
| FreeTube Android | 8 | 0.26.0.1, 2026-11-15 | 20 | 140 days (2025-10-16 → 2026-03-05) |
| ReVanced | 9 stable patch releases | 6.2.1, 2026-06-02 | 186 | 186 days, still running |

## Fix times per client

### PipePipe

| Break | First report | Fix | Days |
|---|---|---|---|
| "The page needs to be reloaded" | NewPipe #13082, 2026-01-21 | 4.7.8, 01-24 | 3 |
| Feed empty | #2309, 05-20 | 5.1.0, 05-23 | 3 |
| "Content Not Yet Supported (SABR)" (150 comments) | #2330, 05-23 | 5.1.1, 05-27 | 4 |
| Playlists empty | #2479, 06-14 | 5.2.0, 06-25 | 11 |
| Every non-SABR stream method shut down | about 06-27 (#2559, #2560) [I] | 5.2.1, 07-03 | about 6 |
| SABR instability | #2638, 07-05 | 5.2.3, 07-10 | 5 |
| SABR instability | #2692, 07-12 | 5.2.4, 07-22 | 10 |
| 2-second stalls | #2761, 07-25 | 5.2.5, 08-07 (SABR off, endpoints back to DASH) | 13 |
| Stops after about a minute | #3007, 10-08 | open; 5.6.0's mweb fix (11-20) may cover it [I] | ≥58 |
| "got HTML, expected JSON" | #3117, 11-11 | 5.6.0, 11-20 | 9 |
| No streams | #3188, 11-24 | 5.6.2, 12-03 | 9 |
| No streams | #3213, 12-02 | 5.6.2, 12-03 | 1 |

11 fixed within 13 days, median 6. #3007's workaround is switching endpoint. In late 2025 a
logged-in 403 (#1543, 2025-10-21) took 22 days (4.7.5, 2025-11-12).

### NewPipe

| Break | First report | Fix | Days |
|---|---|---|---|
| "IOS player response is not valid" | #11934, 2025-01-17 | 0.27.5, 2025-01-22 | 5 |
| The same, again | #11980, 2025-01-31 | 0.27.6, 2025-02-05 | 5 |
| SABR: only 360p available | #12126, 2025-03-25 | 0.27.7, 2025-05-07 | 43 |
| "The page needs to be reloaded" | #13082, 2026-01-21 | 0.28.2, 2026-01-28 | 7 |
| SABR on NewPipe's client: 360p MP4 only, no separate audio | #13320, 2026-03-08 | 0.28.8, 2026-06-09 (made-for-kids videos excluded) | 93 |
| Channel and subscription tabs empty | #13512, 2026-05-21 | 0.28.7, 2026-05-23 | 2 |
| Livestream parse failure | #13556, 2026-05-27 | 0.28.8, 2026-06-09 | 13 |
| Playlists stop at 100 items | #13593, 2026-06-10 | 0.29.0, 2026-07-22 | 42 |
| Livestreams stop after about 30 s | #13710, 2026-07-21 | open; a release candidate reportedly fixes it (11-05) | ≥137 |
| HTTP 403 partway through playback | #13824, 2026-09-14 | open | ≥82 |

In 2026: 5 fixed in 2–93 days (median 13), and 2 open. Also open since November:
- #14015: YouTube Kids videos fail, a regression reported 11-10;
- #14005: "Not a single YouTube video plays after update to v0.29.2", untriaged.

### LibreTube

| Break | First report | Fix | Days |
|---|---|---|---|
| "The page needs to be reloaded" | #8099, 2026-01-23 | v0.30.0, 01-28 | 5 |
| Black screen, wrong duration | #8254, 03-07 | v31.4, 05-28 ("temporary workaround") | 82 |
| Channel videos and feed empty | #8443, 05-21 | v31.3, 05-23 | 2 |
| Playlists empty (fixed on master 06-27) | #8530, 06-12 | v32.0, 08-20 | 69 |
| "Source error" at 0:59 | #8609, 07-21 | v32.0, 08-20 (its own SABR client) | 30 |
| Some videos fail under SABR (fixed on master 09-07; a nightly still failed on 09-22) | #8698, 08-25 | not released | ≥102 |

In 2026: 5 fixed in 2–82 days (median 30), and 1 fixed only on master. Open from November: #8904
(SABR segment timeouts), #8941 (intermittent "Got HTML document, expected JSON") and #8943.

### Grayjay

Most of these fixes are YouTube plugin updates, pushed from FUTO's server [I: app tags had passed
350 by December 2025].

| Break | First report | Fix | Days |
|---|---|---|---|
| Videos unplayable after an update | #2957, 2025-12-04 | closed 2026-01-01 | ≤28 |
| Livestreams don't play | #3015, 2026-01-18 | closed 01-20 | 2 |
| UMP streams broken (it recurred 02-14) | #3020, 01-21 | closed 02-04 | 14 |
| n-decryptor | #3045, 01-29 | plugin update, 01-30 | 1 |
| BotGuard error | #3063, 02-06 | closed 02-12 | 6 |
| "Failed to initialize botguard" | #3080, 02-12 | plugin v324 fallback the same day; full fix 02-16 | 0–4 |
| Signature decryptor (it recurred 03-09) | #3145, 03-03 | closed 03-04 | 1 |
| Subscription feed | #3230, 04-01 | closed 04-30 | 29 |
| Playlists | #3343, 06-11 | plugin v341, 06-15 | 4 |
| Videos not loading | #3473, 08-26 | plugin v364, 09-04 | 9 |
| "No callback produced a plausible n transform" | #3570, 11-17 | server-side, 11-18 ("no need to update") | 1 |

In 2026: 10 closed, 8 of them within 9 days. Open now: #3574 "Failed to install update" (12
comments), plus #3588–#3590.

### Morphe and ReVanced

- **Morphe.**
  - Its biggest breaks closed fast:
    - "Playback stops at 1:00" (167 comments) opened and closed 2026-01-29;
    - playback on experimental YouTube 21.03.34+, 01-18 to 01-22;
    - "Playback error, slow loading", 03-06 to 03-10 (v1.18.0).
  - Open now: PoToken helper stops at 1:00 (since 08-28); no video playback after update (11-28);
    frequent buffering (11-30).
- **ReVanced.**
  - In 2025 it swapped the clients it spoofs again and again: v5.38.0 (09-16), v5.42.0 (10-08) and
    v5.45.0 (11-01).
  - In 2026: "make it work on 21.x" (v6.0.0, 03-14), then an Android Reel client "to fix playback
    issues" (v6.1.0, 03-18).
  - Manager #3368, "YouTube 20.40.45 no longer working", was reported 2026-05-20 and fixed in
    v6.2.1 on 06-02, after 13 days.
  - Since then nothing has been released. Unfixed in any release:
    - "could not fetch any client streams" (09-24);
    - stuck at 360p (10-12);
    - "Unable to Play after update" (10-18).

### FreeTube Android, against upstream FreeTube

| Problem | Reported, or fixed upstream | Android build | Days |
|---|---|---|---|
| Livestream 403 | upstream fix 01-18 | 0.23.14.1, 03-05 | 46 |
| "Page needs to be reloaded" [I: mapping] | #676, 03-14 | 0.23.15.1, 03-18 | 4 |
| Channel and Subscriptions tabs empty (upstream fix 06-08) | #688, 05-22 | 0.24.1.1, 06-19 | 28 |
| SABR "unusable" [I: mapping] | #698, 07-27 | 0.25.1.1, 07-28 | 1 |
| SABR "Reloading player" (upstream 0.25.2, 08-11, was skipped) | #700, 08-12 | 0.25.3.1, 09-13 | 32 |

## Forks and their lag

- **PipePipe** takes nothing from NewPipe. When both were hit by the same break, PipePipe was
  faster on "The page needs to be reloaded" (3 days against 7), and both shipped the feed fix on
  2026-05-23.
- **Tubular** followed NewPipe within 0–14 days until 0.28.4, then stopped. NewPipe 0.28.5 through
  0.29.3 never shipped in it, and the repository is archived.
- **Tubular-Revived** has followed NewPipe within a day since 0.29.0. 0.28.8 took 17 days.
- **FreeTube Android** landed its 2026 fixes 1–46 days after the report or the upstream fix, as in
  the table above.

## Broken today (2026-12-05)

- **PipePipe:** #3007, playback stops at 59 s; the workaround is to switch endpoint.
- **NewPipe:**
  - #13824, a 403 partway through playback;
  - #13710, livestreams cut out;
  - #14015, YouTube Kids;
  - #14005, untriaged.
- **LibreTube:** #8698 (fixed on master, unreleased), #8904 (SABR), #8941, #8943.
- **Grayjay:** #3574 (update install), #3588–#3590. No playback-wide issue.
- **Morphe:** the 1:00 stop (08-28), no playback after update (11-28), buffering (11-30).
- **ReVanced:**
  - "could not fetch any client streams" (09-24);
  - stuck at 360p (10-12);
  - unable to play after update (10-18);
  - YouTube Music pausing after a minute (07-09).

## Sources

All accessed 2026-12-05.
- **NewPipe:**
  - https://github.com/TeamNewPipe/NewPipe/releases
  - issues #11934, #11980, #12126, #12248, #13082, #13320, #13512, #13556, #13593, #13710,
    #13824, #14005, #14015, #14057
  - https://github.com/TeamNewPipe/NewPipeExtractor/releases, and PRs #1297, #1438, #1508, #1529,
    #1545
- **PipePipe:**
  - https://github.com/InfinityLoop1308/PipePipe/releases
  - issues #1543, #2309, #2330, #2479, #2559, #2560, #2638, #2692, #2761, #3007, #3117, #3118,
    #3188, #3192, #3213
- **LibreTube:**
  - https://github.com/libre-tube/LibreTube/releases
  - issues #8099, #8254, #8443, #8530, #8609, #8698, #8904, #8936, #8941, #8943
- **Grayjay:**
  - https://github.com/futo-org/grayjay-android/issues: #2957, #3015, #3020, #3045, #3063, #3080,
    #3145, #3230, #3343, #3473, #3570, #3574, #3580
  - https://gitlab.futo.org/videostreaming/plugins/youtube (commits)
- **FreeTube:** https://github.com/MarmadileManteater/FreeTubeAndroid (releases; issues #676,
  #688, #698, #700) and https://github.com/FreeTubeApp/FreeTube/releases
- **Morphe:** https://github.com/MorpheApp/morphe-patches (releases, issues)
- **ReVanced:**
  - https://gitlab.com/ReVanced/revanced-patches (CHANGELOG, tags)
  - https://github.com/ReVanced/revanced-manager/issues/3368
- **Tubular:** https://github.com/polymorphicshade/Tubular and
  https://github.com/feuerswut/Tubular-Revived (releases)
- **yt-dlp:**
  - https://github.com/yt-dlp/yt-dlp/releases (2025.01.12 to 2026.11.23)
  - issues #12482, #12563, #14404, #16212, #17404, #17812, #18131
- **Enforcement:**
  - https://www.theregister.com/2024/04/16/youtube_ad_blocking/
  - https://techcrunch.com/2024/06/16/youtube-is-testing-another-way-to-combat-ad-blockers/
