# Fitting a YouTube client to the Surface Duo

Researched 2026-12-05. **[I]** marks inference.
- **Phone facts** come from the 2026-12-05 setup sessions, which read the phone over adb, and from
  `ansible/playbook-surface-duo.yaml`. Nothing was read from the phone for this research.
- **Client facts** come from [candidates.md](candidates.md).

## The phone

- **Model and build:** Surface Duo (1st gen), AT&T build `surface/duo-att/duo:12/2022.902.48`.
  - Android 12L (API 32), security patch 2023-08-01. That was the last OTA.
- **Hardware:** Snapdragon 855, arm64-v8a.
- **Network:** Wi-Fi only; the SIM was removed.
- **No Google account.**
  - Play services and the Play Store update installed apps without one.
  - WebView is 158.0.8127.92, from Play, since 2026-12-05.
- **Apps** come from Obtainium (GitHub releases, F-Droid-format repositories), the F-Droid client,
  and Aurora for Play-only apps.
- **The stock YouTube and YouTube Music** were removed for user 0 by the playbook.

## Codecs

- **The Snapdragon 855 has no AV1 decoder.**
  - Qualcomm's product brief lists "Hardware-accelerated H.265 and VP9 decoder" (seen through
    search snippets; the PDF couldn't be rendered).
  - Qualcomm's 2022 announcement calls the Snapdragon 8 Gen 2 its first chip with AV1.
  - So the 855 has no AV1 decoder [I]. H.264 is decoded in hardware too [I].
- **An app that picks AV1 decodes it on the CPU,** at a cost in CPU and battery [I].

| Client | Setting | Default | AV1 here |
|---|---|---|---|
| PipePipe | "advanced formats": any of VP9, AV01 and HEVC | VP9 and HEVC | only if opted in; with none chosen, H.264 [I] |
| Grayjay | "Allow AV1"; "iOS Producer" H.264/AAC streams | AV1 off; iOS Producer on | off |
| Morphe | "Disable video codecs": VP9 or AV1 | not found | can be turned off |
| NewPipe | "Default video format": MPEG-4, WebM or 3GP (containers) | MPEG-4 | MPEG-4 can't exclude it, since AV1 itags 394–399 are typed MPEG-4 [I]. WebM gives VP9 [I]. Which codec wins at a resolution: not determined |
| LibreTube | none; removed in v0.30.0 | Media3's own choice [I] | not verified |
| FreeTube Android | none found | sorts `av01 > vp09 > vp9 > avc1` | preferred [I] |
| ReVanced | "Disable video codecs" (HDR, VP9); "Force AVC" | — | no AV1 switch |

## Two screens

- **The hinge is available to apps, but none of the clients checked reads it.** The Duo reports its
  hinge through Jetpack WindowManager as a FoldingFeature [I]. The clients checked do nothing with it:
  - none of NewPipe, PipePipe, LibreTube, Grayjay, FreeTube Android or Clipious has `androidx.window`
    code;
  - NewPipe has the library only as a dependency of a dependency.
- **The issue trackers:**
  - NewPipe #12327: a crash when changing captions or resolution, mentioning the Duo; open since
    2025-06-01.
  - PipePipe #2571: the column count doesn't switch on foldables; open since 2026-06-28.
  - LibreTube #8001: a foldable feature request; open, low priority.
  - Grayjay #948: the aspect ratio is cropped on foldables; open since 2024-05-04.
- **The official app (and so Morphe):**
  - Spanned, it shows its tablet layout, with content hidden behind the spine (NN/g).
  - Its tabletop mode was reported only on community Android 14 builds for the Duo; no report was
    found for the stock 12L.
- **So run the client on one screen.** Spanned, the video straddles the hinge [I].

## Android version, Play services and WebView

- **minSdk.** Every client runs on API 32:
  - NewPipe 23, PipePipe 24, LibreTube 26, Grayjay 28;
  - FreeTube Android 29;
  - YouTube 21.x 29 (Android 10);
  - Morphe's targets 26–29.
- **Google Play services:**
  - NewPipe, PipePipe, LibreTube and Grayjay need none. Grayjay casts through its own FCast SDK.
  - Morphe and ReVanced need their microG fork installed beside Play services, even signed out [I].
- **System WebView.**
  - NewPipe, LibreTube and PipePipe run Google's BotGuard in the WebView to make PoTokens.
    FreeTube Android is itself a WebView app.
  - All of them depend on WebView staying current. Play does that here without an account.
- **DNS.**
  - PipePipe can't play if DNS blocks `google.com` or `googleapis.com` (#2757, open since
    2026-07-24).
  - The other WebView PoToken generators load Google's script too, so a DNS filter that blocks
    those names would break them as well [I].

## Install sources and signing keys

| Client | F-Droid main | IzzyOnDroid | For Obtainium | Keys |
|---|---|---|---|---|
| PipePipe | 5.6.0 on 12-05 (lags 2–4 days); developer-signed [I] | 5.6.2 | GitHub, one APK per ABI: take arm64-v8a | one key everywhere [I] |
| NewPipe | 0.29.3; developer-signed reproducible build [I] | 0.29.3 | GitHub APK | one key everywhere [I: certificates not compared] |
| LibreTube | 32.1, signed by F-Droid [I] | 32.1 | GitHub `app-release.apk` | F-Droid's differs from GitHub's and Izzy's [I] |
| Grayjay | — | — | FUTO's F-Droid repository (newest build only), or releases.grayjay.app | Play's build is a different package |
| Morphe | — | — | Manager and MicroG-RE on GitHub; the patched app is built on the phone | local key; Obtainium can't track the patched app |

Moving to a source with a different key means uninstalling first, which deletes the app's data
unless it was exported [I].

## Servers each client calls, besides YouTube's and Google's

| Client | Deciphering | Telemetry and reports | Other |
|---|---|---|---|
| NewPipe | on the phone (Rhino) | ACRA; reports go out only when the user sends them [I] | — |
| PipePipe | on the phone, then `api.pipepipe.dev` on failure | ACRA and an update checker; behaviour not read | — |
| LibreTube | on the phone (its extractor fork) | none (policy; no ACRA) | Return YouTube Dislike through a proxy; Piped and `ltsync` only for optional account sync |
| Grayjay | FUTO's `solver.grayjay.app` | launch telemetry to `logs.grayjay.app`, every start, no setting | `solutions.grayjay.app`, `srv.harbor.social`, `plugins.grayjay.app` |
| Morphe | on the phone (PotHelper, quackjs-java) [I] | Google's own, left in place [I] | MicroG-RE |

SponsorBlock, Return YouTube Dislike and DeArrow each call their own service when switched on [I].

## Sources

All accessed 2026-12-05.
- **Snapdragon 855:**
  - Qualcomm's product brief
    (https://www.qualcomm.com/content/dam/qcomm-martech/dm-assets/documents/prod_brief_qcom_sd855.pdf)
    and its 2018-12-05 launch release, both through search snippets
  - https://videocardz.com/press-release/qualcomm-announces-snapdragon-8-gen2-mobile-soc-supports-wifi-7-and-av1-8k60-decoding
  - https://cpugate.com/cpu-specs/qualcomm_snapdragon_855 (third-party, "AV1 No")
- **Codec settings:**
  - PipePipeClient `settings_keys.xml` lines 1596–1609
  - NewPipe `settings_keys.xml` lines 180–190, and NewPipeExtractor `ItagItem.java`
  - Grayjay's YouTube plugin `YoutubeConfig.json`
  - LibreTube commit 947727a
  - FreeTube `src/renderer/helpers/player/utils.js`
  - Morphe `patches-list.json`
  - ReVanced `DisableVideoCodecsPatch.kt`
- **Two screens:**
  - https://www.nngroup.com/articles/surface-duo/
  - https://dev.to/tkuenneth/what-to-do-with-a-surface-duo-in-2024-4peb
  - https://xdaforums.com/t/a14-gsi-for-surface-duo.4598441/page-16
  - issues NewPipe #12327, PipePipe #2571, LibreTube #8001, Grayjay #948
- **minSdk and dependencies:** each project's build file (see [candidates.md](candidates.md)), and
  APKMirror for YouTube.
- **DNS:** https://github.com/InfinityLoop1308/PipePipe/issues/2757
- **Signing:**
  - https://gitlab.com/fdroid/fdroiddata metadata for `InfinityLoop1309.NewPipeEnhanced`,
    `org.schabi.newpipe` and `com.github.libretube`
  - https://app.futo.org/fdroid/repo/index-v1.json
