# YouTube clients for Android: census and candidates

Researched 2026-12-05. **[I]** marks inference.
- **Versions and dates** come from the GitHub, GitLab, F-Droid and IzzyOnDroid APIs.
- **Source files** were read on each project's default branch; GitHub code search covers only that
  branch.
- **Other pages** came through a summarizing fetch tool and were not checked word for word.
- **No tracker scans:** Exodus Privacy returned empty pages for every app.

## What exists, 2026-12-05

| Client | Built on | Licence | Latest | State |
|---|---|---|---|---|
| PipePipe | its own extractor; hard fork of NewPipe (2022) | GPL-3.0 | 5.6.2, 2026-12-03 | active; one developer |
| NewPipe | NewPipeExtractor 0.27.1 | GPL-3.0-or-later | 0.29.3, 2026-11-10 | active team; rewrite under way |
| LibreTube | libre-tube's NewPipeExtractor fork; its own SABR client | GPL-3.0 | 32.1, 2026-08-20 | two maintainers; 107 days without a release |
| Grayjay | JavaScript plugins on V8 | Source First 1.1 | 421, 2026-12-03 | active (FUTO) |
| Morphe | patches for Google's app, plus MicroG-RE | GPL-3.0 (patches) | patches 2.5.0, 2026-12-04 | active; weekly |
| Tubular-Revived | NewPipe 0.29.3 plus SponsorBlock and RYD | not checked | 0.29.3, 2026-11-11 | "maintenance mode" |
| SkyTube | TeamNewPipe's extractor | not checked | v3.006, 2026-12-03 | active; not assessed |
| BravePipe | NewPipe 0.28.8 | not checked | 0.28.8-2.8.3, 2026-10-15 | behind NewPipe |
| FreeTube Android | desktop FreeTube 0.26.0 in a WebView | AGPL-3.0 | 0.26.0.1, 2026-11-15 | beta |
| RVX (anddea) | patches for Google's app | GPL-3.0 | 4.3.0, 2026-09-28 | one maintainer; moving to Reseam |
| ReVanced | patches for Google's app, plus GmsCore | GPL-3.0 | patches 6.2.1, 2026-06-02 | stalled; GitHub blocked |
| RVX (inotia00) | patches for Google's app | GPL-3.0 | — | discontinued 2025-12-31 |
| Tubular | NewPipe 0.28.4 plus SponsorBlock and RYD | GPL-3.0 | 0.28.4, 2026-03-09 | archived |
| Clipious | the Invidious API (Flutter) | AGPL-3.0 | 1.22.15, 2025-09-13 | archived 2026-01-29 |
| SmartTube | its own | MIT | 32.80s, 2026-11-19 | Android TV only |
| YouTube (Google) | — | proprietary | 21.47.484, 2026-12-04 | ads and Premium-only features when signed out |

Fix times, release counts and current defects for each client are in
[keeping-up-with-youtube.md](keeping-up-with-youtube.md). Codecs, the hinge and signing keys are in
[fit-surface-duo.md](fit-surface-duo.md).

## PipePipe

- **Identity.**
  - github.com/InfinityLoop1308/PipePipe is now a superproject. Its submodules are PipePipeClient
    (branch `dev`) and PipePipeExtractor (branch `main`).
  - GPL-3.0. Package `InfinityLoop1309.NewPipeEnhanced` (`app/build.gradle` line 23).
  - Forked from NewPipe in early 2022. The README: it "neither receives updates from NewPipe nor
    pushes updates to NewPipe".
  - **Effectively one developer.** InfinityLoop1308 has 101 contributions, the next contributor 3.
    The README credits Priveetee with the SABR research and implementation.
- **How it talks to YouTube.**
  - **Extractor:** its own PipePipeExtractor; the version pin was not read.
  - **Transport:** SABR, YouTube's streaming protocol, through an "mweb (SABR)" endpoint, plus
    fallback endpoints.
    - SABR became experimental in 5.2.0 and the default in 5.2.1 (2026-07-03).
    - Fallback endpoints can be selected since 5.2.2.
    - After 2-second stalls, 5.2.5 (2026-08-07) turned SABR off and reset the endpoints to DASH.
      Which endpoint is the default today wasn't read; 5.6.0 shipped an mweb fix.
    - Plugins arrived in 5.6.0 (not read).
  - **PoTokens** come from the system WebView (`AndroidWebViewAvailabilityChecker` in `App.java`).
    Playback fails if DNS blocks `google.com` or `googleapis.com` (#2757); the 5.2.3 notes blame
    "Google's encryption (PoToken)".
  - **JS challenges:** a local decoder runs first.
    - On failure it calls `https://api.pipepipe.dev/decoder/decode?player=<id>&n|sig=<value>`,
      plus `…/latest-player` for player metadata.
    - The code: `YoutubeApiDecoder.java` lines 33 and 86–128, and
      `YoutubeJavaScriptPlayerManager.java` line 43.
    - The server is PipePipeEJS, a fork of yt-dlp/ejs created 2026-11-25.
  - **Player:** ExoPlayer 2.18.7.
- **Features.**
  - SponsorBlock (YouTube and BiliBili), Return YouTube Dislike, and DeArrow (5.5.0).
  - Live chat as a danmaku overlay or YouTube-style.
  - Search filters, keyword, channel and regex filtering, Shorts blocking, a sleep timer, gestures,
    and whole-playlist download.
  - Background and popup players, inherited from NewPipe [I].
  - Casting only to another device running PipePipe (5.6.0); not Chromecast.
  - Scheduled database backups (5.6.0) and subscription import (5.3.0); the import formats were not
    read.
  - **Optional login.** The cookie is used "only when retrieving playback streams". Login was
    disabled 2025-11-01, restored 11-12, disabled again 12-23, and restored 2026-04-06.
  - Other services: BiliBili, NicoNico, SoundCloud, Bandcamp, PeerTube.
- **Privacy.**
  - ACRA 5.13.1, a built-in update checker (4.7.4 and 5.1.1 notes), and the decoder fallback above.
    What ACRA and the update checker send, and when, was not read.
  - F-Droid AntiFeatures: NonFreeNet only.
- **Distribution.**
  - **GitHub:** one APK per ABI; the universal APK was last published with 5.1.1.
  - **F-Droid main:** showed 5.6.0 on 2026-12-05, while the 5.6.2 builds were already in
    fdroiddata. The release notes say "F-Droid often has a delay of 2-4 days". F-Droid's allowed key
    is `dec73429…`, so it ships the developer-signed build [I].
  - **IzzyOnDroid:** 5.6.2.
- **Rewrite:** none. A separate redesign, PipePipe-X, was created 2026-01-24 and archived after
  2026-01-31. 5.0.0 changed the UI only slightly.

## NewPipe

- **Identity.**
  - github.com/TeamNewPipe/NewPipe (branch `dev`) and TeamNewPipe/NewPipeExtractor.
    GPL-3.0-or-later, package `org.schabi.newpipe`.
  - A volunteer team; NewPipe e.V. hired two developers part-time in 2024.
  - The February 2025 blog post says the team is "struggling to keep up… dwindling free time".
- **Rewrite.**
  - The 2026-01-11 post: "Feature additions to the old codebase have been put on hold… Our next
    priority is to finish the rewrite".
  - 0.29.0 brought Compose Multiplatform. Settings screens were being migrated in November 2026.
  - The `refactor` branch last merged `dev` on 2026-11-24, and refactor nightlies are built
    (nightly-66, 2026-11-25).
  - No 1.0 has been announced.
- **How it talks to YouTube** (NewPipeExtractor 0.27.1):
  - **Clients:**
    - The WEB client hasn't served stream URLs since extractor 0.24.6.
    - TVHTML5 was removed in 0.25.1.
    - ANDROID, IOS and WEB_EMBEDDED were removed in 0.27.0, because "using them requires poTokens
      nobody can generate" (#1529).
  - **SABR is not implemented** (#12248, open since 2025-05-04). Since 2026-06-09 the extractor
    fetches streams through a client "not yet affected" (#1508). #13824 names it as VISIONOS [I].
  - **PoTokens:** BotGuard runs in the system WebView (`util/potoken/`, androidx.webkit 1.15.0).
  - **Player JavaScript** runs in Rhino 1.8.1.
    - Extractor PR #1545, shipped in NewPipe 0.29.2, adapts yt-dlp/ejs's n-parameter code. It needs
      the whole player JS, "taking multiple seconds".
    - The extractor offers a hook for a faster interpreter, and NewPipe doesn't use it [I].
  - **Player:** ExoPlayer 2.19.1.
- **Features.**
  - Background and popup players with a queue, a downloader, comments, and a chapter seekbar
    (0.29.2).
  - Feed groups as tabs, and Android Auto (0.28.0).
  - Local subscriptions, imported from Google Takeout or a NewPipe export. Local playlists and
    history.
  - Other services: SoundCloud, Bandcamp, PeerTube, media.ccc.de.
  - **Missing:** SponsorBlock, Return YouTube Dislike, DeArrow, casting and login.
- **Privacy.**
  - ACRA 5.14.2 with its own sender; reports go out only when the user sends them [I: the sender
    wasn't read].
  - F-Droid AntiFeatures: NonFreeNet only.
  - Privacy Guides recommends it, alongside LibreTube.
- **Distribution.**
  - **F-Droid main:** 0.29.3 (versionCode 1017). F-Droid has no 0.29.2 build: its reproducible
    build failed (#14009). The allowed keys `964dfa41…` and `cb84069b…` mean F-Droid ships the
    developer's signed build [I].
  - **IzzyOnDroid:** 0.29.3.
  - **GitHub:** the APK.
  - **The same key across all three** [I: certificates not compared].

## LibreTube

- **Identity.**
  - github.com/libre-tube/LibreTube. GPL-3.0, package `com.github.libretube`.
  - Two core maintainers: FineFindus (165 commits since 2026-06-01) and Bnyro (76). Nobody else has
    more than 16.
- **How it talks to YouTube.**
  - **Extractor:** libre-tube's fork of NewPipeExtractor. v32.1 pins commit `e821b96`
    (2026-08-19, "Allow extraction of SABR-only streams").
  - **Player:** its own SABR/UMP client on Media3 1.9.2.
  - **PoTokens:** made in the system WebView (`api/poToken/PoTokenWebView.kt`).
  - **Piped, step by step:**
    - v31.0 removed public Piped instances, "as there haven't been any working ones in a while".
    - v31.2 made local extraction the default.
    - On master the app always extracts locally. Piped remains only for optional account sync,
      next to a new `ltsync` sync server, which users on 11-21 and 11-24 report as not working
      (#8363).
- **Features.**
  - Subscriptions, watch and search history, downloads, background playback, PiP, comments.
  - SponsorBlock, Return YouTube Dislike (through a proxy since v31.0), DeArrow.
  - Export in FreeTube's format.
  - **Missing:** casting and Google login. NewPipe and Takeout import were not verified.
- **Privacy.**
  - Its policy says no usage tracking, and code search found no ACRA. F-Droid AntiFeatures:
    NonFreeNet.
  - Privacy Guides recommends it, still describing it as Piped-based.
- **Distribution.**
  - **F-Droid main:** 32.1; 32.0 was skipped. There is no `AllowedAPKSigningKeys` entry, so
    F-Droid signs it with its own key [I].
  - **IzzyOnDroid:** 32.1.
  - **GitHub:** a single `app-release.apk`; the nightly is `app-debug-signed.apk`.
  - **Not on Play.**

## Grayjay

- **Identity.**
  - Source at gitlab.futo.org/videostreaming/grayjay. github.com/futo-org/grayjay-android is a
    read-only mirror used for issues (1,001 open).
  - **Licence: Source First License 1.1,** for non-commercial use. It says "you may not remove or
    obscure any functionality … related to payment".
  - **Packages:** `com.futo.platformplayer` (stable), `.d` (unstable), `.playstore` (Play).
  - About eight authors made 229 commits since 2026-06-01.
  - **Payment:** "The app will function identically without paying"; payment buys a one-time
    licence key.
- **How it talks to YouTube.**
  - **The plugin:** a JavaScript plugin runs on V8 through Javet 4.1.5.
    - Javet 4.1.5 shipped 2025-06-22 with V8 13.8.258.19.
    - Grayjay returned to it on 2025-11-27 "for compat with android 9".
    - The current Javet is 6.0.4 (2026-11-22, V8 15.8).
  - **Plugin updates** come from `plugins.grayjay.app/Youtube/YoutubeConfig.json` without an app
    release. The YouTube plugin was at v381 on 2026-12-05, after 169 commits since 2025-12-01.
  - **Native YouTube UMP support** since app tags 389–391 (July 2026).
  - **FUTO servers the plugin calls:**
    - `solver.grayjay.app/jobs`: it POSTs YouTube's player JS URL and code for remote cipher
      solving;
    - `solutions.grayjay.app`;
    - `srv.harbor.social`, as a home-feed fallback.
- **Features.**
  - Casting to FCast, AirPlay and Chromecast; AirPlay can't play DASH.
  - Downloads, including playlists. Sync between devices.
  - SponsorBlock, Return YouTube Dislike and DeArrow inside the YouTube plugin, all off by default.
  - Polycentric comments and NewPipe JSON subscription import.
  - Optional YouTube login. Other platforms through plugins, and Android TV since November 2026.
  - **Not verified:** background play and PiP.
- **Privacy.** Launch telemetry runs on every start of a non-debug build, with no setting.
  - **What it sends:** a POST to `logs.grayjay.app/telemetry` with a random UUID, app ID and
    version, build type, brand, manufacturer, model, SDK level and enabled plugin IDs.
  - **Where in the code:** `StateTelemetry.kt`, and `StateApp.kt` lines 569–572.
  - **The website** says "Grayjay does not track you out of the box". Log submission is a manual
    button.
- **Distribution.**
  - **releases.grayjay.app:** universal and per-ABI APKs.
  - **FUTO's F-Droid repository,** `app.futo.org/fdroid/repo`: keeps only the newest build. Its
    signer fingerprint begins `ef81eda98f617f7f`. Obtainium can track it [I].
  - **Play:** a different package.
  - **Not in F-Droid main or IzzyOnDroid.**
- **Status:** release 421 entered FUTO's repository 2026-12-03. Of the 72 tags since 2025-12-02,
  which were stable releases was not found.

## Morphe

- **Origin.** github.com/MorpheApp (morphe.software) is a hard fork of ReVanced. Its developers
  "all left ReVanced due to abusive behavior", in the words of its DMCA notice. Android Authority
  covered its first public release on 2026-01-06.
- **Repositories:**
  - morphe-patches: GPL-3.0, with a NOTICE that requires in-app attribution;
  - morphe-manager: GPL-3.0;
  - MicroG-RE: Apache-2.0, a "GmsCore fork for Morphe patched apps".
- **Contributors (commits):** LisoUseInAIKyrios 980, 0xrxL 714, ILoveOpenSourceApplications 421,
  MarcaDian 212. inotia00, of ReVanced Extended, contributes.
- **Releases.**
  - Patches went from v1.0.0 (2026-01-01) to v2.5.0 (2026-12-04): 59 stable releases, plus 562
    prereleases since 2025-12-01.
  - Manager is at v2.10.2 (2026-12-03). MicroG-RE's newest builds are 7.4.1-dev prereleases (to
    2026-12-04).
- **YouTube versions in v2.5.0:**
  - stable: 20.26.46 (minSdk 26), 21.23.492 (28), 21.28.208, 21.30.216 and 21.35.448 (29);
  - experimental: 21.45.90, 21.46.524 and 21.47.483 (29).
- **How it works.**
  - The Manager patches a stock YouTube APK on the phone; the patch list checks Google's
    signing-certificate hashes on the input.
  - The result is `app.morphe.android.youtube`, signed with a local key and installed beside any
    stock app.
  - It needs MicroG-RE. Android Authority: "You'll also be asked to install microG after launching
    the patched app for the first time."
  - Updating means getting the new supported YouTube APK and patching again [I].
- **Features.**
  - Ads removed; SponsorBlock, Return YouTube Dislike and DeArrow; downloads (external or in-app);
    a PiP button; background play.
  - Casting without ads, on YouTube 21.23 and later.
  - "Disable video codecs", which can disable or force HDR and disable VP9 or AV1.
  - "Spoof video streams", with TV, Web and Mobile Web clients and SABR handling.
  - "Sanitize sharing links".
  - It mints PoTokens itself with PotHelper, and handles signatures and n with quackjs-java.
  - No patch is named for removing Google's analytics.

## ReVanced and its other forks

- **ReVanced.**
  - **The block.** GitHub's `ReVanced/revanced-patches` returns HTTP 451. The block was created
    2026-03-24 on Morphe's notice of 2026-03-12, and it covers a fork network of 702 repositories.
  - **The move.** Development moved to gitlab.com/ReVanced/revanced-patches. Its README expected
    reinstatement after GitHub's 14-day waiting period.
  - **Releases.**
    - The last stable patches release is v6.2.1 (2026-06-02).
    - It supports YouTube 20.14.43 through 20.40.45. That ceiling has stood since v6.0.0
      (2026-03-14).
    - `dev` holds unreleased YouTube fixes from 2026-08-19 to 08-29.
    - Manager v2.6.0 (2026-04-26) is the last stable; v2.7.0-dev.11 (2026-07-29) the last dev.
    - GmsCore v0.3.13.2 (2026-02-16) is the last stable, then prerelease v0.3.13.3 (2026-07-04).
  - **Maintainers.** RVX's author says ReVanced "no longer has an active maintainer".
  - **Morphe.** ReVanced filed a DMCA notice against morphe-manager on 2026-05-12. It argues that
    Morphe's attribution NOTICE exceeds GPLv3. morphe-manager is still up.
- **ReVanced Extended, inotia00:** discontinued 2025-12-31 (#3334: ReVanced "blacklisted" its
  YouTube contributors) and archived. Its "Disable update screen" patch removed YouTube's forced
  "Update your app" screen.
- **RVX, anddea:**
  - GPL-3.0, last pushed 2026-12-02. One active maintainer [I].
  - Stable v4.1.0 (06-16), v4.2.0 (08-07) and v4.3.0 (09-28), supporting YouTube 20.05.46 and
    21.13.164.
  - 4.4.0 dev builds ran to 11-23 and add experimental 21.39.525.
  - v5.0.0-dev.1 (12-02) is to "Migrate to Reseam patcher". Reseam is AGPL-3.0, created
    2026-04-18. Universal Patch Manager drives ReVanced, Morphe and Reseam.

## The official app and Premium

- **The current release:** YouTube 21.47.484, on APKMirror 2026-12-04, Android 10+.
- **Signed out:**
  - **Premium only:** background play and downloads.
  - **PiP:** "Non-music, long-form, and Shorts PiP is available to all users". Whether that
    includes signed-out users was not found.
  - **Home feed:** empty for signed-out users. That was reported in 2024 from the web [I: assumed
    to hold for the app].
  - **Sign-in to watch:** no official requirement found.
- **Premium:**
  - no ads, though creators' own promotions stay;
  - background play, downloads and Smart Downloads, and music PiP;
  - YouTube Music Premium;
  - 1080p enhanced bitrate and "Continue watching" across devices.

  It needs a Google account.

## The browser route

| Add-on (AMO) | Version | Date | Users |
|---|---|---|---|
| uBlock Origin | 1.77.4 | 2026-11-27 | ~11.9M |
| SponsorBlock | 6.1.7 | 2026-07-13 | — |
| Video Background Play Fix | 1.8.1 | 2024-11-25 | ~228K |

- **Ad blocking keeps up.** uBlock Origin's YouTube-detection reports in uAssets were each closed
  the same day: #34527 (09-17), #34789 (10-09), #35611 (12-01).
- **Background play is blocked.**
  - Google calls background playback "a feature intended to be exclusive for YouTube Premium
    members". It "updated the experience to ensure consistency across all our platforms"
    (AndroidHeadlines 2026-01-30, Tech Advisor 2026-02-04).
  - The browsers named were Samsung Internet, Vivaldi, Brave and Edge.
  - Whether background play works in Fennec 161 with the screen off was not verified.

## Piped, Invidious and self-hosting

- **Piped:** LibreTube reported no working public instances on 2026-04-20. On 2026-12-05
  `pipedapi.kavin.rocks/healthcheck` returned HTTP 521, and the instance list was unreachable.
- **Invidious:**
  - api.invidious.io lists 10 instances. 4 are on the clearnet, and 1 has its API on.
  - Playback needs Invidious companion, which makes PoTokens itself.
  - Clipious, the dedicated Android client, is archived. FreeTube Android can use the Invidious
    API.
- **Self-hosting:**
  - Invidious maintainers recommend residential internet over a VPS, because datacenter IPs get
    blocked (a LowEndTalk thread, April 2026, seen only through a search summary).
  - A 2026-10-26 write-up says a single-IP self-host "still works" but rate-limits heavy use.
  - No 2026 report of a working residential Piped was found.
  - Nothing in the recommendation needs either.

## Ruled out: detail

- **Tubular** (polymorphicshade, one maintainer):
  - archived; the last push was 2026-07-07;
  - its last release, 0.28.4 (2026-03-09), never received NewPipe 0.28.5–0.29.3;
  - F-Droid's metadata says "No longer maintained", and IzzyOnDroid still offers 0.28.4;
  - its README sends users to PipePipe or Morphe.
- **Tubular-Revived** (feuerswut):
  - created 2026-02-06; v0.29.3 (2026-11-11) is "Based on NewPipe 0.29.3… Extractor 0.27.1";
  - package `de.feuerswut.tubularfork`;
  - distributed on GitHub and from its own F-Droid repository.
- **BravePipe:** `bravenewpipe/NewPipe` redirects to `bravepipeproject/BravePipe`.
- **SkyTube:** package `free.rm.skytube`, minSdk 19, with oss and extra flavors.
- **Clipious:**
  - Flutter, one maintainer; it talks to YouTube only through an Invidious instance;
  - F-Droid's builds were reproducible and developer-signed until the 2026-12-01 archive;
  - #498 "Flex Mode" (foldables) has been open since 2024-03-07.
- **FreeTube Android** (MarmadileManteater, AGPL-3.0, `io.freetubeapp.freetube`):
  - a Kotlin shell loads FreeTube's web app into a WebView;
  - it uses youtubei.js or, optionally, the Invidious API, with Shaka Player for SABR;
  - it has SponsorBlock, local profiles, import and export, and a Tor proxy;
  - it is on GitHub and IzzyOnDroid, not F-Droid main;
  - minSdk 29.
- **SmartTube** (yuliskov, MIT):
  - stable 32.80s (2026-11-19);
  - on GitHub and F-Droid (`app.smarttube.fdroid`);
  - its signing key was stolen in late 2025, malicious 30.43, 30.47 and 30.51 builds went out, and
    a new key is used from 30.55;
  - open: "Playback doesn't work 99% of the time" (2026-12-05).

## Sources

All accessed 2026-12-05.
1. PipePipe:
   - https://github.com/InfinityLoop1308/PipePipe (README, `.gitmodules`, contributors, releases)
   - https://github.com/InfinityLoop1308/PipePipeClient (`app/build.gradle`, `settings_keys.xml`,
     `App.java`)
   - https://github.com/InfinityLoop1308/PipePipeExtractor (`YoutubeApiDecoder.java`,
     `YoutubeJavaScriptPlayerManager.java`)
   - https://github.com/InfinityLoop1308/PipePipeEJS
   - https://github.com/InfinityLoop1308/PipePipe-X
2. NewPipe:
   - https://github.com/TeamNewPipe/NewPipe (`dev`: `gradle/libs.versions.toml`,
     `settings_keys.xml`, `util/potoken/`, fastlane description)
   - https://github.com/TeamNewPipe/NewPipeExtractor (`ItagItem.java`, `utils/JavaScript.java`;
     PRs 1297, 1438, 1508, 1529, 1545)
   - https://github.com/TeamNewPipe/website/tree/master/_posts (2025-02-16, 2025-10-12, 2026-01-11)
   - https://github.com/TeamNewPipe/NewPipe-refactor-nightly/releases
3. LibreTube:
   - https://github.com/libre-tube/LibreTube (releases, `gradle/libs.versions.toml`,
     `MediaServiceRepository.kt`, `api/poToken/`, README, PRIVACY_POLICY)
   - https://github.com/libre-tube/NewPipeExtractor
4. Grayjay:
   - https://gitlab.futo.org/videostreaming/grayjay (`app/build.gradle`, `LICENSE.md`,
     `StateTelemetry.kt`, `StateApp.kt`, `AndroidManifest.xml`, tags)
   - https://gitlab.futo.org/videostreaming/plugins/youtube (`YoutubeConfig.json`,
     `YoutubeScript.js`)
   - https://grayjay.app
   - https://releases.grayjay.app/version.txt
   - https://app.futo.org/fdroid/repo/index-v1.json
   - https://github.com/caoccao/Javet/releases
5. Morphe:
   - https://github.com/MorpheApp (morphe-patches: releases, `patches-list.json`, CHANGELOG;
     morphe-manager; MicroG-RE)
   - https://www.androidauthority.com/morphe-youtube-revanced-3629859/
6. ReVanced:
   - https://gitlab.com/ReVanced/revanced-patches
   - https://github.com/ReVanced/where-is-revanced-patches
   - https://github.com/ReVanced/revanced-manager
   - https://github.com/ReVanced/GmsCore
   - https://api.revanced.app/v5/patches
   - https://github.com/github/dmca/blob/master/2026/03/2026-03-12-morpheapp.md
   - https://github.com/github/dmca/blob/master/2026/05/2026-05-12-revanced.md
7. RVX:
   - https://github.com/inotia00/ReVanced_Extended/issues/3334
   - https://github.com/anddea/revanced-patches
8. Other NewPipe forks:
   - https://github.com/polymorphicshade/Tubular
   - https://github.com/feuerswut/Tubular-Revived
   - https://github.com/bravepipeproject/BravePipe
   - https://github.com/SkyTubeTeam/SkyTube
9. Invidious clients:
   - https://github.com/lamarios/clipious
   - https://docs.invidious.io/applications/
10. FreeTube:
    - https://github.com/MarmadileManteater/FreeTubeAndroid
    - https://github.com/FreeTubeApp/FreeTube (`src/renderer/helpers/player/utils.js`)
11. SmartTube: https://github.com/yuliskov/SmartTube, and BleepingComputer's report on the key theft
12. The official app:
    - https://www.apkmirror.com/apk/google-inc/youtube/
    - https://support.google.com/youtube/answer/6308116
    - https://www.androidpolice.com/youtube-stops-showing-recommendations-not-logged-in/
13. Browser:
    - addons.mozilla.org API (ublock-origin, sponsorblock, video-background-play-fix)
    - https://github.com/uBlockOrigin/uAssets (#34527, #34789, #35611, #30158)
    - androidheadlines.com (2026-01-30), techadvisor.com (2026-02-04)
14. Instances:
    - https://api.invidious.io/instances.json
    - https://github.com/iv-org/invidious-companion
    - https://docs.invidious.io/installation/
    - https://pipedapi.kavin.rocks/healthcheck
    - https://sumguy.com/invidious-piped-redlib-nitter-2026/ (secondary)
15. Packaging:
    - https://gitlab.com/fdroid/fdroiddata (`metadata/<package>.yml`)
    - https://f-droid.org/api/v1/packages/
    - https://apt.izzysoft.de/fdroid/api/v1/packages/
16. Privacy Guides: https://www.privacyguides.org/en/frontends/#youtube
