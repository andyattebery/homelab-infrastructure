# Self-hosted audiobooks with a good iPhone app

As of 2 January 2027. Ratings and prices are from the US App Store.

## Context

The goal is a self-hosted audiobook server, chosen mainly by how good its iPhone app is. Listening happens on the iPhone only. Ebooks that
keep their place with the audiobook are a plus, and there is a CrossPoint e-reader that could take part. Audiobookshelf already runs on
media-01 and is hardly used. Plex runs there too, and Calibre on nas-01.

This is a comparison, with a folder layout and the tools to keep it. It deploys nothing.

## Recommendation

**Keep Audiobookshelf and listen with AudioBooth.** If AudioBooth's streaming lets you down, use Prologue.

- Audiobookshelf has by far the widest choice of good iPhone apps. No other server comes close, so changing servers would cost app quality.
- AudioBooth is free, open source and written entirely in Swift. It looks and behaves most like an Apple app.
- For the CrossPoint, host **CrossPoint Sync** yourself in place of the KOReader sync server you were planning. It speaks the same protocol
  and links to Audiobookshelf in both directions.

What you give up: the reader and the audiobook meet at roughly the same place, not the same sentence. BookOrbit does sentence-level sync,
but its iPhone apps are less polished today.

## The iPhone apps for Audiobookshelf

I judged looks from App Store screenshots, listings and reviews. I have not used any of these apps.

| App | Rating | Price | Verdict |
|---|---|---|---|
| **AudioBooth** | 4.89 (898) | Free, tips | **First choice.** Standard iOS 26 tab bar, search button and mini player; one reviewer compares it to Apple's Books. Read-along with ebooks. Works with Audiobookshelf 3. |
| **Prologue** | 4.85 (6,022) | Free, Premium $9.99 once | **Second choice.** The most mature, since 2019. Plays Plex and Audiobookshelf books in one library. Skips land on sentence starts. Needs iOS 26.5. |
| **Still** | 4.90 (79) | Free, $9.99 optional | The most minimal design, and it declares VoiceOver and Larger Text support. Few ratings; one review and one open bug report progress that doesn't sync properly. |
| **SoundLeaf** | 4.69 (81) | Free, Pro $9.99 once | Handsome, with free downloads and many colour themes. One review reports heavy battery use from read-along. |
| **Absorb** | 4.88 (240) | Free | The most features, and it also works with BookOrbit. Written mostly in Dart, so its interface isn't built from iOS's own controls. |
| **plappa** | 4.65 (355) | $4.99 once or $1.99 a year | Skip for now. The App Store version can't sign in to Audiobookshelf 3; the fixed 2.0 is waiting for Apple's review. |
| **ShelfPlayer** | 4.19 (292) | $2.99 a week or $29.99 a year | Avoid. Once the favourite, then sold. It now carries the "Data Used to Track You" label, and a November review says downloads no longer work. |
| **Official app** | none | Free | Not an option: still a TestFlight beta, and the beta is full. |

Dozens of other apps mention Audiobookshelf. Most have fewer than 30 ratings. The better-rated ones, such as BookPlayer, are mainly players
for files kept on the phone.

**AudioBooth's weak spot is playback, not design.** Two of the ten reviews its App Store page shows report streamed audio stopping or going
silent. The newer one, from November, says an update improved it. Downloaded books were not affected in that report.

**Audiobookshelf 3.0 came out on 20 December and removed the old sign-in method.** media-01 still runs 2.39.0.

- AudioBooth: a user confirmed it signs in to 3.0.
- SoundLeaf: failed at first. A test version fixed it; I could not confirm that the App Store version did.
- Prologue and Still: I found no confirmation and no complaint. Prologue's last update is from before 3.0, but its
  release notes describe the kind of sign-in that 3.0 requires.

## The servers

Both directories you named were searched in full. BookOrbit is in neither; it turned up in a web search.

| Server | iPhone apps | Ebook and audiobook in step | Verdict |
|---|---|---|---|
| **Audiobookshelf** | Eight or more good ones | In the app (read-along), and with CrossPoint Sync | **Keep** |
| **BookOrbit** | Official app 4.31 (70); Apogee 4.33 (12) | Yes, to the sentence, built in | Runner-up |
| **Plex** | Prologue | In Prologue | Works, but Audiobookshelf gives more app choice |
| **Storyteller** | Official app 4.90 (48); Issa Reader (3 ratings) | Yes, its whole purpose | Best at read-along. The official app's screenshots look unfinished |
| **Jellyfin** | plappa, BookPlayer | None found | Audiobooks are a side feature |
| **Grimmory** | Morrow (5 ratings), Grim Reader (6) | Through BookBridge, a separate service | Apps too new |
| **AudioSilo** | Its own, no ratings yet | Audiobooks only | Too new: started June 2026 |
| **audioserve** | None found | Audio only | Ruled out |

Kavita, Komga, Stump and Calibre-Web are ebook or comic servers without audiobook support. Navidrome and the other music servers treat an
audiobook as an album.

### Why BookOrbit is second

It fits the CrossPoint idea best. One server holds ebooks and audiobooks, matches text to audio by sentence, and has a CrossPoint plugin that
browses, downloads and syncs. These count against it today:

- **App polish, your first criterion.** A reviewer calls the official app "feature-packed but lacks refinement". Unlimited downloads need
  Premium, $6.99 a year or $24.99 once. Apogee is free and some prefer it, but two of its four written reviews give one star, for crashes and a
  failed sign-in.
- **Its developer.** The project is seven months old and nearly all of it is one person's work. That person is the developer of BookLore, who
  was criticized for very large AI-written changes, answered with hostility, and took the whole project down in March 2026. Former
  contributors carried it on as Grimmory. A review site quotes BookOrbit's own AI policy as saying that many
  parts of it were written with AI help too.
- **Third-party apps can break.** Its developers say the interface those apps rely on is not stable.
- **The CrossPoint plugin** is tested by its author only on a BOOX Picco.

It would also have to run on nas-01, or read the books from media-01 read-only: it does not support writing to a network share.

Worth another look in six months, or sooner if sentence-level sync starts to matter more than the app.

## CrossPoint Sync

[sync.crosspointreader.com](https://sync.crosspointreader.com) is the hosted version of an open-source server. The self-hosted version is the
same program, in one Docker container with a single database file.

- **It replaces a KOReader sync server.** CrossPoint and KOReader devices both work with it. You change only the server address.
- **It links to Audiobookshelf both ways.** Read on the CrossPoint and the audiobook moves; listen, and the reader offers the new place at its
  next sync.
- **The match is by percentage.** Credits and forewords shift it, sometimes by many pages. It has a correction setting for each book.
- **It adds** highlights, reading statistics, and an iPhone app that shows them.

For sentence-level matching on top of Audiobookshelf there is BookBridge, which compares the audio with the text. That is one more container.
Its release notes mention a fix for CrossPoint readers, but I found no setup guide for them. Start without it.

## Folders and file names

Your music layout nearly works. Audiobookshelf reads the year only when a dash with spaces follows it, and it reads the series from a folder
between author and book:

    Terry Goodkind/
      Sword of Truth/
        Vol 1 - 1994 - Wizards First Rule/
          Wizards First Rule.m4b
        Vol 2 - 1995 - Stone of Tears/
          01 - Chapter 1.mp3
          02 - Chapter 2.mp3
    Steven Levy/
      1984 - Hackers/
        Hackers.m4b

- **Every book gets its own folder**, even when it is one file. A loose audio file in an author's folder makes Audiobookshelf merge everything
  below it into one book. Undoing that loses the listening progress.
- **File names matter little.** Audiobookshelf takes the title and author from the tags and the folder. For a book in several files, start each
  name with the track number, with leading zeros.
- **Spell each author one way.** "J.R.R. Tolkien" and "J. R. R. Tolkien" become two authors.
- **The year will usually be the recording's**, not the book's first edition, because the tools take it from Audible. Within a series the volume
  number keeps the order right.

There is no standard beyond this. Author, then series, then book is what Audiobookshelf documents and what the tools below produce.

## Organizing on disk

There are two jobs: identifying a book, and filing it. Audiobookshelf can do the first. Its Match button looks a book up on Audible and fills
in title, series, cover and narrator. The apps then show the book correctly, whatever its folder is called.

For tidy folders as well, **audiobook-organizer** is the pick. It is one program that reads what Audiobookshelf found, in the `metadata.json`
it writes beside each book, and moves the folder. It has a preview and an undo log. This pattern gives the layout above:

    {author}/{series}/{Vol series_number - }{publishedYear} - {title}

The program's own `{year}` stays empty with Audiobookshelf's files, which call it `publishedYear`. It doesn't move subfolders such as `Disc 1`.

| Tool | Why not |
|---|---|
| beets with beets-audible | Would identify, tag and file by itself. It takes a plugin that fits only one beets version |
| beets-flask, a web page for beets | Skips folders that hold only an M4B (version 2.0), and needs that plugin too |
| Bragibooks | Made for audiobooks and handles M4B, but turns every MP3 book into an M4B, which re-encodes it. You confirm each book |
| FileBot | No audiobook database, and none planned |
| Listenarr | Only test versions exist; its own page warns of data loss |

Libation downloads Audible purchases and names them by a pattern of its own.

## Trying it costs nothing

There is nothing to deploy for the app decision:

1. Install AudioBooth and sign in to the Audiobookshelf server you already have.
2. Stream one book for over an hour with the screen locked. This is the failure reviewers describe. If playback stops, the bug affects you:
   download books before listening, or switch to Prologue.
3. Install Prologue, connect the same server and play the same book. Compare how the two feel. Signing in also settles whether Prologue works
   with your server's version.

You do these because they need your phone and your judgement.

## If you go ahead later

- A new role for CrossPoint Sync, behind Traefik. Two settings matter: `TRUST_PROXY=true`, and a `TOKEN_ENC_KEY` that never changes. Without
  them it cannot link to Audiobookshelf.
- Audiobookshelf signs an app out after 30 days without use. `REFRESH_TOKEN_EXPIRY` makes that longer.
- Jellyfin has its own Tailscale address and Audiobookshelf doesn't. Away from home, that decides whether you can stream or only play downloads.

## Sources

- Directories: [awesome-selfhosted](https://github.com/awesome-selfhosted/awesome-selfhosted-data), [selfh.st/apps](https://selfh.st/apps/)
- App Store: [AudioBooth](https://apps.apple.com/us/app/id6753017503), [Prologue](https://apps.apple.com/us/app/id1459223267),
  [Still](https://apps.apple.com/us/app/id6754208326), [SoundLeaf](https://apps.apple.com/us/app/id6738635634),
  [Absorb](https://apps.apple.com/us/app/id6760673498), [plappa](https://apps.apple.com/us/app/id6475201956),
  [ShelfPlayer](https://apps.apple.com/us/app/id6475221163), [BookOrbit](https://apps.apple.com/us/app/id6811807346),
  [Apogee](https://apps.apple.com/us/app/id6779567734), [Storyteller](https://apps.apple.com/us/app/id6474467720)
- Audiobookshelf 3.0: [release notes](https://github.com/audiobookshelf/audiobookshelf/releases/tag/v3.0.0),
  [plappa's issue](https://github.com/LeoKlaus/plappa/issues/525), [SoundLeaf's issue](https://github.com/SoundLeaf/SoundLeafApp/issues/93)
- ShelfPlayer's sale: [its archived repository](https://github.com/rasmuslos/ShelfPlayer)
- BookOrbit: [project](https://github.com/bookorbit/bookorbit),
  [storage rules](https://github.com/bookorbit/bookorbit/blob/main/docs/STORAGE.md),
  [read-along](https://github.com/bookorbit/bookorbit/blob/main/docs/READ_ALOUD.md),
  [CrossPoint plugin](https://github.com/ngocmanh1609/bookorbit-sync-crosspoint-plugin),
  [background on its developer](https://productimpossible.com/review/self-hosted-ebook-managers/)
- Sync: [CrossPoint Sync](https://github.com/crosspoint-reader/crosspoint-sync),
  [its Audiobookshelf guide](https://sync.crosspointreader.com/guides/sync-koreader-with-audiobookshelf),
  [BookBridge](https://github.com/cporcellijr/bookbridge)
- BookLore: [XDA's account](https://www.xda-developers.com/single-maintainer-open-source-ticking-time-bomb/),
  [Proxmox community thread](https://github.com/community-scripts/ProxmoxVE/discussions/13155)
- Files: [Audiobookshelf's folder rules](https://audiobookshelf.org/docs/documentation/libraries/book-library/directory-structure/),
  [FileBot's answer on audiobooks](https://www.filebot.net/forums/viewtopic.php?t=10796),
  [beets-audible](https://github.com/Neurrone/beets-audible), [beets-flask](https://github.com/metasauce/beets-flask), [Bragibooks](https://github.com/djdembeck/bragibooks),
  [audiobook-organizer](https://github.com/jeeftor/audiobook-organizer), [Libation](https://getlibation.com/docs/features/naming-templates),
  [Listenarr](https://github.com/Listenarrs/Listenarr)
