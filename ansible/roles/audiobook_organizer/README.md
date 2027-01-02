# audiobook_organizer

Installs [audiobook-organizer](https://github.com/jeeftor/audiobook-organizer) and sets it up for the login user. One command then moves the
books that were matched in Audiobookshelf from an inbox into the library, as `Author/Series/Vol 1 - 1994 - Title`.

## Status: Production

## Required inputs

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `audiobook_organizer_inbox_directory` | Where new books arrive. The role makes it, for the login user. | Books are looked for in the wrong place, and nothing is moved. |
| `audiobook_organizer_library_directory` | Where the filed books go. It has to exist. | The role fails if it isn't there, so books never end up on the system disk below a pool that isn't mounted. |

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `audiobook_organizer_layout_template` | `{author}/{series}/{Vol series_number - }{publishedYear} - {title}` | See "The layout". `audiobook-organizer layout-template` lists the fields. |
| `audiobook_organizer_binary_path` | `/usr/local/bin/audiobook-organizer` | Another path leaves the old program where it was. |
| `audiobook_organizer_config_file_path` | `~/.audiobook-organizer.yaml` of the login user | The program doesn't find any other path by itself and needs `--config`. |

## Example

From `playbook-nas-01.yaml`:

```yaml
- role: audiobook_organizer
  vars:
    audiobook_organizer_inbox_directory: /mnt/depot/audiobooks-inbox
    audiobook_organizer_library_directory: /mnt/storage/Audiobooks
  tags: audiobookshelf
```

## Filing books

As the login user:

```bash
audiobook-organizer --dry-run
```

```bash
audiobook-organizer
```

The first prints every move and changes nothing. `audiobook-organizer --undo` takes back all moves that are in the library's
`.abook-org.log`, newest first.

- **Match first.** The program goes by the `metadata.json` beside a book, which Audiobookshelf writes with "Store metadata with item" on. It writes one
  for books that aren't matched too, from the old folder name. They would be filed by that.
- **File before listening.** Audiobookshelf sees a moved book as a new one. What it was matched with comes along, the place in it may not.
- **The old entry stays** in Audiobookshelf as missing. Its "Issues" page removes them.
- **Many books at once** take minutes between two disks, and Audiobookshelf watches meanwhile. It can read a book half copied, which then lacks chapters, tags or
  its ISBN, and it writes a new `metadata.json` into emptied inbox folders. Those folders can be deleted. Filing 53 books (41 GB) did this to two books and 46 folders.
- **Two recordings of one book** can get the same folder. The program refuses the second and stops there, so the books after it aren't filed
  either. Put the narrator into the second one's title in Audiobookshelf, and run it again.
- **Subfolders stay behind**, such as `Disc 1` and `Disc 2`. Put their files into the book's own folder first.
- It writes the track number in front of a file name that doesn't start with it: `01 - Dune.m4b`.

## The exact recording

Audiobookshelf takes Audible's hit whose length is nearest, which can be another recording or another book if the right one isn't among the hits. With
Audible's number at the end of the folder name, such as `Dune [B002V1OF70]`, or in a tag `ASIN` in the files, it gets exactly that one. Libation has the number
in its file names.

## The layout

`{Vol series_number - }` is left out as a whole for a book without a number, and an empty `{series}` drops that folder. The year is
`publishedYear`, as Audiobookshelf writes it. The program's own `{year}` only reads a number called `year`, so it stays empty here, without a
message. The year is mostly that of the recording.

## Updates

topgrade installs new releases between playbook runs (`github_release_install`, "The on-host updater").

## Tests

`tests/test.yml` runs the role on localhost against a scratch directory, with a stand-in for `github_release_install`. It contacts nothing.
