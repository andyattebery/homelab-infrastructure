# docker_compose_karakeep

Deploys [Karakeep](https://github.com/karakeep-app/karakeep), a bookmark manager that saves pages, notes and pictures and tags
them with AI. It runs with its own browser and search engine, behind the host's Traefik. The tags come from any server with an
OpenAI-compatible API.

## Status: Production

## Required inputs

None has a default. The role's first task checks them all before anything is written, and prints no values.

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `karakeep_directory` | The host directory for everything it keeps. The role creates it, with `data/` (accounts, bookmarks, saved pages) and `meilisearch/` (the search index) in it, owned by the deploy user, `0700`. | A path on a filesystem that isn't mounted is created on the one beneath it, and Karakeep starts empty there (`karakeep_zfs_dataset` checks that). Anything but an absolute path fails the check. |
| `karakeep_nextauth_secret` | 32 or more letters and digits. It signs the login sessions. | Fails the check. A changed one signs everyone out. |
| `karakeep_meili_master_key` | 16 or more letters and digits. The search engine's password. Both containers get it, so it can be changed at any time. | Fails the check. |
| `karakeep_openai_base_url` | The OpenAI base URL of the server that writes the tags, such as `http://llm-host:8080/v1`. It's called from inside the container, so never `localhost`. | Bookmarks are saved, but none gets tags. |
| `karakeep_openai_api_key` | That server's key: letters, digits, dots, underscores and hyphens. A server without one still needs a word here, or Karakeep turns tagging off. | No tags. |
| `karakeep_inference_model` | A model id or alias that server answers to. It tags text and pictures, and writes summaries. | No tags. A model that can't read pictures fails on those only. |

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `karakeep_zfs_dataset` | empty: only directories | A ZFS dataset for all of `karakeep_directory`, such as `pool/karakeep`. See "The dataset". |
| `karakeep_environment` | `{}` | Any other setting from [Karakeep's configuration page](https://docs.karakeep.com/configuration/environment-variables), as `NAME: value`. It wins over what the role sets itself (`vars/main.yaml`), so `LOG_LEVEL: debug` works. A misspelled name is ignored. It goes into the compose file, which every user of the host can read, so never put a key or a password here. |
| `karakeep_embedding_base_url` | empty: no AI search | The OpenAI base URL of an embedding server. See "AI search". |
| `karakeep_embedding_model` | empty | Required with the URL, or the role's second task fails. |
| `karakeep_embedding_dimensions` | empty | The length of that model's vectors. Required with the URL. With another number than the model gives, every embedding fails. |
| `karakeep_embedding_api_key` | `unused` | That server's key. Leave the default for a server without one. Never empty: Karakeep would send it the tagging server's key. |
| `karakeep_image_tag` | `release` | A tag that doesn't exist fails the pull. Versions have no `v`: `0.36.0`. |
| `karakeep_meilisearch_image_tag` | `v1.55.0` | See "Updates". |
| `karakeep_memory`, `karakeep_chrome_memory`, `karakeep_meilisearch_memory` | `2g`, `2g`, `1g` | A container over its limit is killed and starts again, and what it was doing is tried again. Keep the first well above 1 GB: each of Karakeep's two processes may use 1 GB of heap. |

## Example

```yaml
- role: docker_compose_karakeep
  vars:
    karakeep_directory: /srv/karakeep
    karakeep_zfs_dataset: srv/karakeep
    karakeep_openai_base_url: "https://llm.{{ domain_name }}/v1"
    karakeep_openai_api_key: "{{ llm_api_key }}"
    karakeep_inference_model: some-model
    karakeep_environment:
      OPENAI_REASONING_EFFORT: none
      OPENAI_IMAGE_REASONING_EFFORT: none
      INFERENCE_CONTEXT_LENGTH: 8192
      INFERENCE_JOB_TIMEOUT_SEC: 600
  tags: karakeep
```

## The dataset

With `karakeep_zfs_dataset`, the role creates that dataset before any directory, so that Karakeep can be snapshotted and rolled
back on its own.
- **It has to be mounted at `karakeep_directory`.** A new dataset is mounted under its parent, so `pool/karakeep` belongs at
  `<pool's mountpoint>/karakeep`. The role reads where it is and stops on anything else, before it writes to it.
- **The role sets no properties.** A new dataset inherits them all, and one that exists already stays as it is. Setting the
  mountpoint here would be dangerous: one wrong name, and another app's dataset is mounted at Karakeep's directory.
- **Don't add it once the directory has data in it.** ZFS mounts the new dataset over the files, which hides them. Move them out
  first.

## The first account

Karakeep has no setting for a first login. Someone signs up at `https://karakeep.<domain_name>`, and the first account becomes
the admin. After that, close sign-ups with `DISABLE_SIGNUPS: true` in `karakeep_environment`. Set from the start, it would lock
everyone out, the first account included. An admin can still add users afterwards.

## Tagging

- **A slow or busy server needs a longer limit.** Karakeep gives up on a tag after 30 s. That includes the time a request waits
  behind others, on a server that answers one at a time. `INFERENCE_JOB_TIMEOUT_SEC` raises it.
- **A model that thinks first** spends that time, and the 2,048 tokens Karakeep allows an answer, on thinking.
  `OPENAI_REASONING_EFFORT` and `OPENAI_IMAGE_REASONING_EFFORT` set how much. A model that doesn't think may refuse the setting.
- **Karakeep reads the first 2,048 tokens of a page,** prompt included. `INFERENCE_CONTEXT_LENGTH` raises that.
- **A bookmark saved while the server is down stays untagged.** Karakeep tries four times with no pause between, then gives up.
  Admin settings, Background jobs, "Regenerate AI tags for failed bookmarks" does them again.
- **"Failed to find potentially relevant tags" in the log is harmless** while AI search is off. Before tagging, Karakeep looks for
  similar bookmarks, and without embeddings there are none to find.
- **To see a tag being written:** `docker logs karakeep` has a line `used <n> tokens and inferred: <tags>` for each one. The log
  also holds the addresses of saved pages, so filter it.

## AI search

Full-text search always works. Searching by meaning needs an embedding server, which is a different kind of model from the one
that writes the tags, and may be a different server. With one, tagging improves too: Karakeep shows the model the tags that
similar bookmarks have.

1. Set `karakeep_embedding_base_url`, `karakeep_embedding_model` and `karakeep_embedding_dimensions`, and the key if the server
   has one, and run the role.
2. In Karakeep: Admin settings, Background jobs, "Regenerate embeddings for all bookmarks".
3. When searching, set "Search mode" to Hybrid or Semantic. The search box starts on Keyword, which doesn't use the embeddings
   (`apps/web/lib/hooks/bookmark-search.ts`, v0.36.0).

- **Another model or another vector size needs step 2 again.** Vectors from different models can't be compared.
- **During step 2, AI search doesn't find the older bookmarks.** Karakeep empties the index, embeds every bookmark, and indexes them
  only after the last one (`packages/trpc/routers/admin.ts`, v0.36.0; its queue runs by priority, then age). Pages saved meanwhile
  go first and are found right away.
- **Karakeep adds no "query:" or "passage:" prefix** to what it sends. A model trained with them does worse without.
- **Its cut-offs are fixed.** Search drops what is under 0.2 cosine similarity, and similar bookmarks start at 0.5
  (`packages/trpc/routers/bookmarks.ts`, `apps/workers/workers/inference/tagging.ts`, v0.36.0). With a model that gives
  everything a high score, nearly every bookmark counts as similar.
- **It sends up to 8,000 characters of a bookmark,** set by `EMBEDDING_CONTEXT_LENGTH`. A model with a shorter window needs less.
- **A new page is embedded first and tagged after that,** so a slow embedding server delays its tags.
- **Karakeep gives up on an embedding after 60 s.** `EMBEDDING_JOB_TIMEOUT_SEC` in `karakeep_environment` raises that.

## Pages it won't read

Karakeep refuses pages whose address, or one they redirect to, isn't public, so that nobody can read internal services through it.
The bookmark is saved without its content.
- **Private addresses:** `CRAWLER_ALLOWED_INTERNAL_HOSTNAMES` in `karakeep_environment` names exceptions: a host, or `.example.com`
  for a whole domain.
- **Names an ad-blocking DNS server answers with `0.0.0.0`** count as well. Allow the name in that server to save the page. Inside
  other pages, such requests are refused too, and each logs "Blocking sub-request to disallowed URL". That's harmless.
- **"Broken links" in Karakeep's settings** lists the bookmarks whose page couldn't be fetched, for any reason.

## Differences from upstream's compose file

- **It runs as the deploy user,** where upstream runs as root. Upstream supports that (release notes 0.25.0, 0.34.0 and 0.35.0) but
  doesn't test the whole container that way. The image is prepared for uid 1000, which owns its `/run`.
- **No port is published.** Everything goes through Traefik.
- **Only Karakeep is on the `traefik` network.** Its browser and search engine are on a network of their own. The browser's control
  port, 9222, has no password, so any container that reached it could drive the browser.
- **The search engine may use 512 MB for indexing.** Its own default is two thirds of the host's RAM.
- **WAL is on** (`DB_WAL_MODE`). Upstream advises it unless the database is on a network drive.

## Updates

- **Karakeep and its browser** follow upstream's `release` tags. `dcup`, or a run of the role, brings the newest. Karakeep migrates
  its database as it starts, and its docs describe no way back, so returning to an older version means restoring
  `karakeep_directory` too.
- **The search engine is pinned** to the version Karakeep is tested with. To move it, change `karakeep_meilisearch_image_tag` and
  run the role: `MEILI_UPGRADE_DB` is always set, so the new version migrates the index as it starts. That can't be undone, but
  the index can be rebuilt from Karakeep's database: stop the search engine, delete `meilisearch/data.ms`, start it, then use
  "Reindex all bookmarks" and, with AI search on, "Regenerate embeddings for all bookmarks" in Background jobs.

## `.env` names this role claims

`KARAKEEP_NEXTAUTH_SECRET`, `KARAKEEP_MEILI_MASTER_KEY`, `KARAKEEP_OPENAI_API_KEY` and `KARAKEEP_EMBEDDING_API_KEY`. Everything else
is written into the compose file.

## Tests

`tests/test.yml` runs the role against a scratch directory. It needs the docker CLI, but no daemon. `ansible/tests/README.md` has
the command.

## Not done here

- **No backup.** The caller has to cover `karakeep_directory`.
- No metrics, no email (so no "forgot password" link), and no single sign-on.
