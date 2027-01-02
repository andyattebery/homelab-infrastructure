# docker_compose_audiobookshelf

Deploys [Audiobookshelf](https://www.audiobookshelf.org), a server for audiobooks and podcasts, behind the host's Traefik at
`audiobookshelf.<domain_name>`.

## Status: Production

## Required input

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `audiobookshelf_volumes` | The folders with the books: a list of `{source, target}`, both absolute paths. `target` is the path to enter in Audiobookshelf. | A `source` that isn't a folder on the host fails the role before anything is written. A changed `target` makes every book in it missing until the library's folder is changed too. |

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `audiobookshelf_directory` | `<data_dir>/audiobookshelf` | Accounts, settings, listening progress (`config/`) and covers (`metadata/`). An empty one starts Audiobookshelf as new. It has to be on a disk of the host itself, because the database is SQLite. |
| `audiobookshelf_image_tag` | `latest` | A tag that doesn't exist fails the pull. A new major version can lock out apps: 3.0 removed the old sign-in. |
| `audiobookshelf_admin_username`, `audiobookshelf_admin_password` | empty: no account | The admin account. The role makes it on a new server and signs in with it on every run. With a login the server doesn't know, the role fails and changes nothing. Changing the password here doesn't change it on the server. |
| `audiobookshelf_settings` | `{}` | Server settings by [Audiobookshelf's own names](https://github.com/audiobookshelf/audiobookshelf/blob/master/server/objects/settings/ServerSettings.js). Needs the account. A misspelled name is sent again on every run, and nothing says so. |
| `audiobookshelf_libraries` | `[]` | Libraries to make: `{name, folders, provider}`. Needs the account. `folders` are `target` paths; another path makes a library without books. `provider` is where Match looks, such as `audible` or `audible.uk`. |

## Example

From `playbook-nas-01.yaml`:

```yaml
- role: docker_compose_audiobookshelf
  vars:
    audiobookshelf_volumes:
      - {source: /mnt/depot/audiobooks-inbox, target: /inbox}
      - {source: /mnt/storage/Audiobooks, target: /audiobooks}
    audiobookshelf_settings:
      storeMetadataWithItem: true
      # Match replaces what the files' tags said, such as the narrator as the author. Without it, Match only fills in what is empty.
      scannerPreferMatchedMetadata: true
    audiobookshelf_libraries:
      - {name: Audiobooks, folders: [/inbox, /audiobooks], provider: audible}
  tags: audiobookshelf
```

## It runs where the books are

Audiobookshelf notices new files through events of the file system, and a network mount has none for changes made elsewhere. It also tells a
renamed book by its inode, which a network mount may make up. Over SMB, new books appear only after a scan.

The account comes from `host_vars/<host>/vars.yaml`.

## What it sets up

With an admin account, the role uses Audiobookshelf's API after each deploy:

- **The account** is made on a server that has none. Until then, whoever opens the page first can make it.
- **Settings** are changed where they differ from `audiobookshelf_settings`. All others stay as they are. `storeMetadataWithItem` has Audiobookshelf write
  `metadata.json` beside each book: the role `audiobook_organizer` reads it, and a moved book keeps what it was matched with.
- **A library** is made if none has its name. An existing one is never changed, because taking a folder off it also takes its books and everyone's
  place in them.
- **The first scan** of such a library is started once, for the books that were there before it.

Matching stays in the app. With `audible` as the provider, Audiobookshelf takes the hit whose length is nearest to the book's, however far off that is. A book
that Audible doesn't have gets the details of another one, so look at a new match once.

## When the disks are read

Nothing is scheduled: a library's automatic scan and the server's automatic backup are both off unless someone turns them on. All folders are
read once when the container starts. After that, only for a file that changes and for a book that is played.

## Tests

- `tests/test.yml` runs the role on localhost against a scratch directory. It starts no container and needs only the docker CLI.
- `tests/live.sh` runs it against a real Audiobookshelf on this machine: twice, then with a wrong password. It pulls the image, and removes its
  container and network afterwards.
