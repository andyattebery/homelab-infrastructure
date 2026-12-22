# topgrade

Installs [topgrade](https://github.com/topgrade-rs/topgrade) from its GitHub release `.deb`, through
`github_release_install`. That also sets up the on-host updater, which topgrade itself runs.

## Status: Production

`configure_server` runs it on every server.

## Inputs

### Optional

- **`topgrade_release_tag`** (default: empty, the newest release; `v17.17.0` on Ubuntu 22.04): the
  release to install, as its GitHub tag. A tag with no matching `.deb` for the host fails the run.
- **`topgrade_bin_path`** (default `/usr/bin/topgrade`): where the `.deb` puts the binary, used to read
  the installed version. A wrong path makes every run install again.

## Traps

- **Ubuntu 22.04 can't take v18.0.0 or later.** From v18.0.0 the `.deb` is built on Ubuntu 24.04 and
  needs glibc 2.39; 22.04 has 2.35, and apt refuses it. So 22.04 is pinned to v17.17.0, the last release
  built on 22.04. The pin goes when a host moves off 22.04.
