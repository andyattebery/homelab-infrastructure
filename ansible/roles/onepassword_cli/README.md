# onepassword_cli

Installs 1Password's CLI, `op`, from 1Password's own apt repository, once the repository's key has been checked against
the fingerprint 1Password publish.

## Status: Production

Deployed 2026-12-22.

## Inputs

None is required, and none is a secret. Signing in is the caller's business: with a service account, `op` takes the
token only from the `OP_SERVICE_ACCOUNT_TOKEN` environment variable.

Optional, each with its default in `defaults/main.yaml`:

- `onepassword_cli_apt_source_name` — default `1password`. `deb822_repository` names the source file after it,
  `/etc/apt/sources.list.d/1password.sources`. Changing it leaves the old file behind, and two sources for one
  repository with different `Signed-By` values make apt refuse every operation.
- `onepassword_cli_apt_repo_url` — default `https://downloads.1password.com/linux/debian`. The role appends the Debian
  architecture; see "One repository per architecture".
- `onepassword_cli_apt_suite` / `onepassword_cli_apt_components` — default `stable` / `[main]`, what 1Password's
  `Release` lists. Anything else is a valid source with nothing in it, and the install fails.
- `onepassword_cli_apt_gpg_key_url` — default `https://downloads.1password.com/linux/keys/1password.asc`, ASCII-armored.
- `onepassword_cli_apt_keyring` — default `/etc/apt/keyrings/1password.asc`, where the key is kept.
- `onepassword_cli_apt_key_fingerprint` — default `3FEF9748469ADBE15DA7CA80AC2D62742012EA22`, the key 1Password's Linux
  install page names. A key without it stops the role before apt trusts it.
- `onepassword_cli_package` — default `1password-cli`. The same repository carries `1password`, the desktop app.

## Example

    - name: Install the 1Password CLI
      ansible.builtin.import_role:
        name: onepassword_cli

## One repository per architecture

1Password's repository has a tree per Debian architecture (`.../linux/debian/amd64`, `.../linux/debian/arm64`), and each
tree's `Release` lists only its own. 1Password's steps fill the architecture in with `dpkg --print-architecture`, and so
does the role, for the URI and for `Architectures:`.

## The key is downloaded once

`get_url` leaves an existing key file alone, so a run doesn't notice a new key from 1Password: delete
`/etc/apt/keyrings/1password.asc`, change `onepassword_cli_apt_key_fingerprint`, then run. The key in use expires on
2032-05-16.

## No debsig policy

1Password's install page also installs a debsig-verify policy and keyring. dpkg checks package signatures only when
`/etc/dpkg/dpkg.cfg` lacks `no-debsig`, and Ubuntu's has it, so they would change nothing. apt checks the repository's
signed `InRelease` through `Signed-By`.

## No automatic updates

unattended-upgrades isn't given 1Password's origin, so `op` moves to a new version only when the host's packages are
upgraded by hand.
