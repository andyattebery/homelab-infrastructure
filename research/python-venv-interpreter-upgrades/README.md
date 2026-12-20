# Python venvs across interpreter upgrades: CPython venv, uv, mise

How a virtualenv behaves when its base Python is upgraded or removed, for the tools this repo uses:
`ansible/.venv` is defined by `ansible/mise.toml` (`_.python.venv = { path = ".venv", create = true }`)
and uv is installed on the Mac (Homebrew).

Versions: Python 3.14 docs, uv `0.13.1`, mise `v2026.10.10`. Sources are labelled
**[doc]** (published docs, changelog, or CLI help generated from doc comments), **[source]**
(code at the tag), **[inference]** (follows from the cited facts, not observed).

## A venv has no interpreter of its own

- **[doc]** Python `venv`: a venv "is created on top of an existing Python installation, known as
  the virtual environment's 'base' Python". It holds a `pyvenv.cfg` whose `home` points at the base
  install, a `bin/` with "a copy or symlink of the Python executable", and
  `lib/pythonX.Y/site-packages`. Symlinks are the default off Windows.
  [venv.rst](https://github.com/python/cpython/blob/3.14/Doc/library/venv.rst)
- So the venv's Python version is whatever `bin/python` resolves to now, and its packages are found
  only if that interpreter's minor version matches the `lib/pythonX.Y` directory name.

## uv

### What `uv venv` links to

- **[source]** On macOS and Linux, `bin/python` is always a symlink to an absolute path. uv has no
  `--copies`.
  [virtualenv.rs#L255-L292](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-virtualenv/src/virtualenv.rs#L255-L292)
- **[doc]** Since 0.5.0, uv does not canonicalize the interpreter path, because that "would bypass
  stabilized version directories (as constructed by Homebrew)". It uses `sys._base_executable`.
  [changelogs/0.5.x.md#L15-L21](https://github.com/astral-sh/uv/blob/0.13.1/changelogs/0.5.x.md#L15-L21)
- **[source]** For python-build-standalone builds, which includes mise's default Pythons, uv
  emulates CPython's `getpath.py`. It keeps the first path that is a valid Python prefix ("if the
  entire standalone interpreter is symlinked, then we can use the symlinked path"). Otherwise it
  uses `sys._base_executable`.
  [virtualenv.rs#L73-L87](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-virtualenv/src/virtualenv.rs#L73-L87),
  [interpreter.rs#L169-L203](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-interpreter/src/interpreter.rs#L169-L203)
- **[source]** uv has no code specific to Homebrew, mise or pyenv interpreters. Keeping aliases
  was requested in uv#1640 (Homebrew Cellar) and uv#1795 (pyenv `3.11 -> 3.11.8` aliases), and fixed
  by uv#8481 and uv#9723.
- **[inference]** uv links to the path it was given, so the venv is only as stable as that path. A
  floating alias (`installs/python/3`) reproduces the `ansible/.venv` failure. A concrete patch
  directory (`installs/python/3.14.7`) dangles once that patch is deleted.

### uv-managed Python: patch upgrades are transparent

- **[doc]** "uv allows transparently upgrading Python versions to the latest patch release… uv does
  not allow transparently upgrading across minor Python versions… After an upgrade, uv will prefer
  the new version, but will retain the existing version as it may still be used by virtual
  environments. Virtual environments using the Python version will be automatically upgraded to the
  new patch version. If a virtual environment was created with an explicitly requested patch
  version, e.g., `uv venv -p 3.10.8`, it will not be transparently upgraded."
  [python-versions.md#L162-L215](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/python-versions.md#L162-L215)
- **[doc]** It works through a minor-version directory such as
  `~/.local/share/uv/python/cpython-3.12-macos-aarch64-none`, which links to the current patch.
  "If this link is resolved by another tool… it will not be automatically upgraded." (same page)
- **[doc]** Stable since 0.10.0: "Python upgrades are now stable, including the `uv python upgrade`
  command, `uv python install --upgrade`, and automatically upgrading Python patch versions in
  virtual environments."
  [changelogs/0.10.x.md#L8-L12](https://github.com/astral-sh/uv/blob/0.13.1/changelogs/0.10.x.md#L8-L12)
- **[source]** Uninstalling a patch re-points the minor link to the highest remaining patch. Removing
  the last patch of a minor removes the link, and venvs built on it dangle.
  [uninstall.rs#L237-L286](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-commands/src/uninstall.rs#L237-L286)
- Only uv-managed Pythons get this. A mise or Homebrew Python does not.

### Detecting a broken or mismatched venv, and recreating it

The docs say only that the project environment is "created and updated". The conditions are in the
source.

- **[source]** Project commands (`uv sync`, `uv run` inside a project, `uv add`, `uv remove`) go
  through `ProjectEnvironment::get_or_init`, which:
  - recreates `.venv` when `bin/python` is a dangling symlink, with a warning ("Ignoring existing
    virtual environment linked to non-existent Python interpreter")
    ([environment-operations lib.rs#L241-L262](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-environment-operations/src/lib.rs#L241-L262));
  - recreates it when the interpreter's version differs from the `pyvenv.cfg` version, or no longer
    matches `--python`, `.python-version` or `requires-python`
    ([environment.rs#L346-L365](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-interpreter/src/environment.rs#L346-L365),
    [script.rs#L337-L406](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-discovery/src/script.rs#L337-L406)).
    The version check was added for the moved-symlink case (uv#12884, uv#12461);
  - replaces any directory that has a `pyvenv.cfg`, including venvs uv did not create, and refuses
    to touch a non-empty directory without one.
- **[source]** `uv pip install`, `uv run` outside a project, and running `.venv/bin/*` directly do
  none of this. A venv whose interpreter silently changed minor version is used as-is. An active
  `VIRTUAL_ENV` with a dangling link is an error with a hint to recreate.
  [discovery.rs#L861-L873](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-discovery/src/discovery.rs#L861-L873),
  [interpreter.rs#L1057-L1086](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-interpreter/src/interpreter.rs#L1057-L1086)
- A "project" here means a `pyproject.toml`. `ansible/` uses `requirements.txt` with `pip`, so
  none of the recreation applies to it.

### pip

- **[doc]** uv venvs have no pip unless created with `--seed`.
  [uv-cli lib.rs#L2938-L2943](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-cli/src/lib.rs#L2938-L2943)
- **[inference]** `python -m ensurepip`, which `mise run bootstrap` runs, should work inside a uv
  venv. The layout matches a stdlib `venv --without-pip`, and PEP 668's `EXTERNALLY-MANAGED` marker
  is ignored inside a venv. No uv doc, test or maintainer statement confirms it.

## mise `_.python.venv`

- **[doc]** "mise creates the environment with uv when uv is installed (for example with
  `mise use -g uv`), and otherwise with `python -m venv`." `create` means "Create the environment
  when it is missing".
  [docs/lang/python.md#L100-L111](https://github.com/jdx/mise/blob/v2026.10.10/docs/lang/python.md#L100-L111)
- **[source]** "uv is installed" includes any `uv` on `PATH`, Homebrew's among them. Only mise's
  shim and command-wrapper directories are skipped. A mise-managed uv is tried first.
  [venv.rs#L210-L226](https://github.com/jdx/mise/blob/v2026.10.10/src/config/env_directive/venv.rs#L210-L226)
- **[source]** The command is `uv venv <abs path> --python <install_path>/bin/python`, where
  `install_path` is the concrete version directory, e.g. `installs/python/3.14.7`, not the `3.14`
  alias. The alias is used only for `PATH` entries.
  [venv.rs#L77-L99](https://github.com/jdx/mise/blob/v2026.10.10/src/config/env_directive/venv.rs#L77-L99),
  [python.rs#L94-L100](https://github.com/jdx/mise/blob/v2026.10.10/src/plugins/core/python.rs#L94-L100)
- **[source]** mise creates the venv only when the directory is missing (`if !venv.exists() && create`).
  It never checks an existing venv's interpreter, so a dangling or mismatched one is activated
  without a warning.
  [venv.rs#L292](https://github.com/jdx/mise/blob/v2026.10.10/src/config/env_directive/venv.rs#L292)
- **[doc]** The venv is created when the `[env]` resolves: in an activated shell, `mise exec`,
  `mise run`, and shims. Per the source, plain `mise install` does not create it.
- **[doc]** By default mise uses precompiled python-build-standalone builds.
  [docs/lang/python.md#L198-L204](https://github.com/jdx/mise/blob/v2026.10.10/docs/lang/python.md#L198-L204)
- **[doc]** `mise upgrade` removes the replaced version after a grace period: `upgrade.auto_prune`
  defaults to `true` and `upgrade.prune_after` to `"24h"`. "Set this to `false` when something
  outside mise uses that path for good, such as a virtualenv built from a mise-managed
  interpreter." `prune.exclude` also covers the post-upgrade removal.
  [settings.toml#L4389-L4418](https://github.com/jdx/mise/blob/v2026.10.10/settings.toml#L4389-L4418),
  [settings.toml#L2742-L2763](https://github.com/jdx/mise/blob/v2026.10.10/settings.toml#L2742-L2763)
- **[source]** `python.uv_venv_auto` applies only to uv projects with a `uv.lock`. It does not
  affect `_.python.venv`.

## Put together, for `ansible/.venv` with `python = '3.14'` and Homebrew uv

**[inference]**, from the facts above:

1. mise runs `uv venv …/ansible/.venv --python ~/.local/share/mise/installs/python/3.14.N/bin/python`.
2. That is a python-build-standalone build and `3.14.N` is a valid prefix, so uv keeps the path:
   `.venv/bin/python` points into `installs/python/3.14.N`.
3. A later `mise upgrade` installs `3.14.M` and schedules `3.14.N` for removal. Any mise command
   after 24 hours deletes it.
4. `.venv/bin/python` now dangles. mise does not recreate the venv because the directory exists,
   and `ansible/` is not a uv project, so uv does not either. Every `.venv/bin` tool fails with a
   missing interpreter. That is a louder failure than the current one, but the same outcome.

`ls -l ansible/.venv/bin/python` after a rebuild shows whether steps 1–2 hold.

## Idiomatic setup: `ansible/` as a uv project

Both tools document one workflow for "dependencies + Python version" in a project: a uv project,
with mise only activating the venv uv manages. The variant in the next section is not that: it
relies on a source-only mise behaviour.

- **[doc] uv:** `pyproject.toml` "replaces `requirements.in` files" and `uv.lock` "replaces
  `requirements.txt` files". The lockfile is universal. Import with `uv init` then `uv add -r …`.
  "Prior to every `uv run` invocation, uv will verify that the lockfile is up-to-date with the
  `pyproject.toml`, and that the environment is up-to-date with the lockfile." The environment is
  `.venv` in the project directory, and `uv sync` creates it explicitly.
  [guides/migration/pip-to-project.md](https://github.com/astral-sh/uv/blob/0.13.1/docs/guides/migration/pip-to-project.md)
- **[doc] uv:** `uv init --bare` writes only `pyproject.toml`, with no build system, README or source
  dirs. [concepts/projects/init.md#L314-L348](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/projects/init.md#L314-L348)
- **[doc] uv:** `.python-version` is the project's Python request. `uv python pin` writes it, and uv
  searches the working directory and its parents.
  [python-versions.md#L59-L76](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/python-versions.md#L59-L76)
- **[doc] mise:** `_.python.venv` is for "Projects that do not use uv"; `python.uv_venv_auto` is
  for "uv projects that have a `uv.lock`". "With `"source"`, mise activates the virtualenv uv
  created… With `"source"` and no virtualenv yet, mise warns and asks you to run `uv sync`".
  [docs/lang/python.md#L65-L168](https://github.com/jdx/mise/blob/v2026.10.10/docs/lang/python.md#L65-L168)
- **[doc] mise cookbook "Use a uv project":** `[tools] uv = "latest"`,
  `idiomatic_version_file_enable_tools = ["python"]`, `python.uv_venv_auto = "create|source"`.
  [mise-cookbook/python.md#L49-L80](https://github.com/jdx/mise/blob/v2026.10.10/docs/mise-cookbook/python.md#L49-L80)
  Enabling `idiomatic_version_file_enable_tools` makes mise also install the `.python-version` Python
  and put it on `PATH`. uv prefers its own managed Python only if one is already installed, and
  otherwise takes a `PATH` Python over downloading. That recreates two owners. With one owner, uv,
  leave it off and use `"source"`.

Shape, for `ansible/`:

| file | content |
|---|---|
| `pyproject.toml` (new) | `[project] dependencies`, the specifiers from `requirements.txt` with their comments moved over by hand |
| `uv.lock` (new, committed) | exact versions of every direct and transitive dependency |
| `.python-version` (new) | `3.14` |
| `mise.toml` | no `[tools] python`, no `_.python.venv`. `[tools] uv`, `[settings] python.uv_venv_auto = "source"`. `bootstrap` = gnu-tar check, `uv sync`, `ansible-galaxy install -r requirements.yaml`. `upgrade` = `uv lock --upgrade`, `uv sync`, the galaxy lines |
| `requirements.txt` | removed once its contents are in `pyproject.toml` |

Unchanged: `.venv` stays at `ansible/.venv`, so every `.venv/bin/ansible-playbook` reference,
`.vscode/settings.json` and `.claude/settings.json` keep working. Collections stay in
`requirements.yaml` via `ansible-galaxy`, which uv does not manage. `AGENTS.md`'s "managed by mise"
line would need updating.

Against the failures:

- **Python minor version drift:** `.python-version` asks for `3.14`, a minor request, so the venv
  links through uv's `cpython-3.14-…` directory and never crosses minors.
- **Patch removed, or interpreter changed under the venv:** `uv sync` and `uv run` recreate `.venv`
  when its link dangles or its version differs from `pyvenv.cfg` (source, cited above). Recovery is
  `mise run bootstrap`, not `rm -rf`. Running `.venv/bin/*` directly does not trigger it.
- **Dependency drift between installs:** today `requirements.txt` holds ranges, so each bootstrap
  resolves whatever is newest that day. With `uv.lock`, every machine and every rebuild installs the
  same versions, and an upgrade is a reviewable `uv.lock` diff.

## Letting uv own the interpreter instead (without a uv project)

mise has no setting that makes it install Python through uv. "Switching" means dropping `python`
from mise `[tools]` and giving the venv directive a version string:

```toml
[env]
_.python.venv = { path = ".venv", create = true, python = "3.14", uv_create_args = ["--seed", "--managed-python"] }
```

- **[doc]** The only uv integration mise documents is `mise sync python --uv` ("share installs both
  ways with uv"), which "does not … select a version for a project".
  [docs/lang/python.md#L275-L288](https://github.com/jdx/mise/blob/v2026.10.10/docs/lang/python.md#L275-L288)
- **[source]** If `python` names a version that is not in `[tools]`, mise passes the string through:
  `uv venv <path> --python 3.14 <uv_create_args>`. The code comment reads "User specified in
  env._.python.venv.python but it's not in mise tools, so pass version number to uv". The docs
  describe the `python` option only as "defaults to the first configured Python".
  [venv.rs#L90-L96](https://github.com/jdx/mise/blob/v2026.10.10/src/config/env_directive/venv.rs#L90-L96)
- **[doc]** uv's default `python-preference = managed` checks uv-managed installs first, but "system
  Python installations are still preferred over downloading a managed Python version". A mise
  3.14 on `PATH` could therefore be picked over a download. `--managed-python` is a global flag
  ("This option disables use of system Python versions"), so `uv venv` accepts it. Missing
  versions download automatically by default (`python-downloads = automatic`).
  [python-versions.md#L294-L428](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/python-versions.md#L294-L428),
  [uv-cli lib.rs#L132-L154](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-cli/src/lib.rs#L132-L154)
- **[doc]** `--seed` puts pip in the venv. mise's docs give it as the fix for "A virtualenv created by
  uv has no `pip`". That removes the `ensurepip` unknown for `mise run bootstrap`.
- **[doc]** Both tools ship the same interpreter builds (python-build-standalone), so ansible runs on
  the same Python either way.

What it changes, against the two failures above (**[inference]** from the cited docs and source):

| failure | mise owns Python | uv owns Python |
|---|---|---|
| minor version drifts (3.14 → 3.15) | prevented only by pinning `3.14` in `[tools]` | prevented: `--python 3.14` is a minor request, and uv never crosses minors |
| patch removed under the venv | `mise upgrade`, then auto-prune 24h later | uv keeps old patches. The venv links through `cpython-3.14-…`, which follows `uv python upgrade` |
| venv breaks anyway | only when you prune or uninstall | only when every uv-managed 3.14 is uninstalled |
| recovery | manual `rm -rf .venv` | manual `rm -rf .venv` (still not a uv project) |

Patch updates happen only when `uv python upgrade` (or `uv python install`) runs. Neither tool
patches in the background. After the switch, `ls -l ansible/.venv/bin/python` should show
`~/.local/share/uv/python/cpython-3.14-macos-aarch64-none/…`, and `pyvenv.cfg` should show
`version_info = 3.14`.

Converting `ansible/` to a uv project (`pyproject.toml`, `uv.lock`, `uv sync`) would also make the
recovery automatic and lock the dependency versions. It means rewriting `requirements.txt` and the
`bootstrap`/`upgrade` tasks, and neither failure above needs it.

## Unknowns

- What a mise python-build-standalone build reports as `sys._base_executable` when invoked as
  `installs/python/3.14.N/bin/python`, which is a symlink to `bin/python3`. Not observed. The
  link target stays inside `3.14.N` either way.
- Whether `ensurepip` works in a uv-created venv. Inference only.
- Why the current `ansible/.venv/bin/python` links to the `installs/python/3` alias while its
  `pyvenv.cfg` records a `3.13.7` creation command. One possibility: it was re-created with a `python`
  found on mise's `PATH`, which uses the alias. Not established.
