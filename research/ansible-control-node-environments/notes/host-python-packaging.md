# Host-installed Python environments for an Ansible control node (Mac): venv+lockfile, pipx, uv tool, Poetry/PDM, Homebrew, OS packages

Researched 2026-10-16. This extends `~/Projects/homelab-infrastructure/research/python-venv-interpreter-upgrades/README.md`
(venv/uv/mise interpreter-link behaviour, and `ansible/` as a uv project). That material is not repeated here.

Versions pinned: ansible-core 2.21.5 (docs branch `stable-2.21`), pipx 1.18.2 (released 2026-10-16), uv 0.13.1,
pip-tools 7.6.2, Poetry 2.5.1, PDM 2.29.2, ansible-lint 26.10.1, vscode-ansible 26.8.2, Homebrew 7.0.9, Homebrew
`ansible` formula 14.5.0 (homebrew-core commit `03f7772`), `ansible-lint` formula 26.10.1 (commit `c2060bf`),
ansible-dev-environment 26.10.0. Release tags/dates come from `gh api repos/<repo>/releases/latest`.

Labels: **[doc]** published docs or changelog at the pinned version; **[source]** code at the pinned tag;
**[community]** forum/blog/issue, with its date; **[repo]** a file in this repository; **[inference]** follows from the
cited facts and was not observed.

The four failure modes every approach is judged against:
(a) the interpreter changes or disappears under the environment; (b) Python dependency drift between installs;
(c) collection ↔ ansible-core compatibility drift; (d) the VS Code extension, the `.venv/bin/...` command paths, and the
Mac workflow.

Facts about this repo that every approach has to fit (all **[repo]**, read 2026-10-16):
- `ansible/requirements.txt`: ansible-core `~= 2.21.0`, ansible-lint `~= 26.0`, bcrypt, dnspython, jc, jmespath,
  passlib, proxmoxer `~= 2.3`, pyserial, pytest `~= 9.0`, requests. Ranges, no lock.
- `ansible/mise.toml` now has `python = '3.14'`. `bootstrap` runs `ensurepip`, `pip install -r requirements.txt`,
  `ansible-galaxy install -r requirements.yaml`.
- `ansible/ansible.cfg` sets no `collections_path`, so galaxy installs to the default
  `{{ ANSIBLE_HOME ~ "/collections:/usr/share/ansible/collections" }}`, with `ANSIBLE_HOME` defaulting to `~/.ansible`
  **[doc]** [base.yml#L95-L105, L287-L296](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/config/base.yml#L287-L296).
  Collections therefore live outside every Python environment and are shared by all of them.
- `roles/pve_lxc` and `playbook-vdesktop-01.yaml` set `ansible_python_interpreter: "{{ ansible_playbook_python }}"` for
  localhost tasks, so libraries like proxmoxer must import in whatever interpreter runs `ansible-playbook`.
- `git grep` finds 146 `.venv/bin/` references in 81 tracked files: 115 `.venv/bin/ansible-playbook`, 21
  `.venv/bin/pytest`, 4 `ansible`, 3 `ansible-lint`, plus `python`, `ansible-galaxy` and `activate`.
  `.vscode/settings.json` sets `ansible.python.activationScript: ansible/.venv/bin/activate`,
  `python.defaultInterpreterPath: ${workspaceFolder}/ansible/.venv/bin/python`, `ansible.ansible.path: ansible`,
  `ansible.validation.lint.path: ansible-lint`.

---

## What the Ansible 2.21 docs recommend for installing ansible-core on a control node

### Takeaway
The 2.21 guide documents exactly two methods, pipx (first) and `pip` (`--user`), and calls pip the "officially
supported" one. It says nothing about uv, Homebrew or macOS. Its support matrix caps the 2.21 control node at **Python
3.14**, while the package metadata and runtime check set only a lower bound, so nothing stops 2.21 from installing and
running on 3.15.

### Cited Findings
- [doc] "These installation instructions only cover the officially supported means of installing the python packages
  with ``pip``." OS packages: "you are free to install these packages with your preferred method." —
  [intro_installation.rst#L56](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/installation_guide/intro_installation.rst#L56)
- [doc] The pipx section comes first. It is framed as a fallback: "On some systems, it may not be possible to install Ansible with
  ``pip``, due to decisions made by the operating system developers. In such cases, ``pipx`` is a widely available
  alternative." Commands: `pipx install --include-deps ansible`, `pipx install ansible-core`,
  `pipx install ansible-core==2.12.3`, `pipx upgrade --include-injected ansible`, `pipx inject ansible argcomplete`,
  `pipx inject --include-apps …`, and for a collection's requirements file
  `pipx runpip ansible install -r ~/.ansible/collections/ansible_collections/azure/azcollection/requirements.txt`. —
  [intro_installation.rst#L60-L124](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/installation_guide/intro_installation.rst#L60-L124)
- [doc] The pip section: "Locate and remember the path to the Python interpreter you wish to use", then
  `python3 -m pip install --user ansible-core` / `--upgrade --user`. It does not mention a venv in the install steps. —
  [intro_installation.rst#L127-L198](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/installation_guide/intro_installation.rst#L127-L198)
- [doc] There is no occurrence of `uv` as a word anywhere under `docs/docsite/rst` on `stable-2.21`, checked with a
  whole-word grep of the branch tarball. `pipx` appears only in the install guide, the Windows WinRM pages and porting
  guides.
- [doc] The distro guide covers Fedora, EPEL, openSUSE, Ubuntu, Debian, Arch and Windows (WSL), but not macOS or Homebrew.
  "Ansible maintains only the ``pip install`` instructions." —
  [installation_distros.rst#L6-L9](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/installation_guide/installation_distros.rst#L6-L9)
- [doc] Support matrix, 2.21: GA May 2026, critical fixes until Nov 2026, security fixes until May 2027, EOL Nov 2027. **Control
  Node Python 3.12 – 3.14**. 2.20 also allows 3.12–3.14. —
  [release_and_maintenance.rst#L211-L242](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L211-L242).
  On the `stable-2.22` branch the matrix still has no 2.22 row.
- [source] ansible-core 2.21.5 declares `requires_python >=3.12` with no upper bound
  ([PyPI](https://pypi.org/project/ansible-core/2.21.5/)). The CLI checks only `_PY_MIN = (3, 12)`, with the comment "should only
  restrict on our documented minimum versions" —
  [cli/__init__.py#L25-L32](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/__init__.py#L25-L32).

### Inferences
- [inference] On 3.15, pip, pipx and uv would all install ansible-core 2.21 without complaint, and it would start without a
  version error. 3.15 is simply outside what 2.21 is tested against. Whatever packaging is chosen, the interpreter
  minor has to be pinned to 3.14 by the packaging itself, because nothing in ansible-core enforces it.
- [inference] Even the official pipx path depends on whichever Python pipx defaults to. The guide gives no `--python`
  flag.

### Gaps
- The guide says nothing on which of pip or pipx the Ansible maintainers prefer for a single-user Mac, beyond the
  ordering and the "officially supported" wording. There is no statement about uv in the docs.
- No published control-node Python range for ansible-core 2.22 yet, so the date when 3.15 becomes supported is unknown.

---

## pipx 1.18.2: `pipx install ansible-core` + `pipx inject`

### Takeaway
pipx records each install and inject in metadata and can rebuild from it: `reinstall`, `reinstall-all`, `repair`, and since
1.16.0 `health`. It has no lockfile for an ansible-core environment with injected libraries. Its new manifest locks (PEP
751, via `nab`) allow one requirement per environment, so they cannot cover injected libraries. When the default Python is
not overridden, pipx resolves it to a fully canonical path. With a Homebrew Python that path contains the patch version,
so environments can be expected to break on Homebrew Python upgrades. This is the classic pipx failure, and pipx's docs
tell users to run `reinstall-all` for it.

### Cited Findings
- [doc] Layout: `pipx install PACKAGE` creates a venv under `PIPX_HOME` and exposes console scripts in `PIPX_BIN_DIR` (default
  `~/.local/bin`) as symlinks. "pipx records what it installed and exposed in a per-venv ``pipx_metadata.json`` file.
  Later commands (``upgrade``, ``reinstall``, ``expose``) read it to reproduce the same state." —
  [how-pipx-works.rst#L16-L39](https://github.com/pypa/pipx/blob/1.18.2/docs/explanation/how-pipx-works.rst#L16-L39)
- [doc] The default macOS `PIPX_HOME` is `~/Library/Application Support/pipx`, which contains a space. Apps still run because pip and uv
  write a `/bin/sh` wrapper shebang, but a hand-written shebang naming that path fails. —
  [troubleshoot.rst#L252-L262](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/troubleshoot.rst#L252-L262)
- [doc] **uv backend is the default** when uv ≥ 0.9.17 is on `PATH`. The user's Homebrew uv 0.13.1 qualifies. "New venvs then default
  to uv. Existing venvs keep their recorded backend." The venv is then created with `uv venv`, contains no pip, and
  `pipx runpip` runs `uv pip`. —
  [use-uv-backend.rst#L20-L23, L62-L72](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/use-uv-backend.rst#L20-L72).
  The default changed in pipx 1.12.0 (2026-05-06) —
  [changelog.rst#L717-L736](https://github.com/pypa/pipx/blob/1.18.2/docs/changelog.rst#L717-L736)
- [doc] Injecting: `pipx inject ipython matplotlib pandas`, `pipx inject ipython -r useful-packages.txt`.
  `--include-apps` exposes an injected package's entry points, and `--include-deps` exposes those of every dependency. —
  [inject-packages.rst#L11-L48](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/inject-packages.rst#L11-L48).
  The Ansible guide uses `--include-deps` only for the umbrella `ansible` package, whose scripts come from its dependency
  `ansible-core` (see previous section).
- [doc] Pinning: "`pipx pin PACKAGE` pins the main package and any injected packages". "pipx pins the main package and
  injected packages, not individual transitive dependencies. Pinning the main package freezes its whole dependency set,
  because pipx skips ``pip install --upgrade`` for that environment." `pipx reinstall` refuses a pinned environment. —
  [pin-packages.rst#L15-L32](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/pin-packages.rst#L15-L32)
- [doc] Tool manifest (`pipx.toml`) with optional PEP 751 locks: "Each dependency group holds one PEP 508 package
  requirement and names its pipx environment." Locks are generated by the third-party `nab` (`pipx install nab`;
  `pipx manifest lock`), and `pipx manifest sync` installs from them. —
  [tool-manifest.rst#L11-L13, L55-L81](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/tool-manifest.rst#L11-L81).
  Added in 1.16.0 (2026-07-15), together with health and repair —
  [changelog.rst#L428-L465](https://github.com/pypa/pipx/blob/1.18.2/docs/changelog.rst#L428-L465)
- [source] The manifest loader rejects any group that does not contain exactly one requirement: "Dependency group
  {environment} must contain one package requirement." `commands/manifest.py` has no inject handling. —
  [manifest.py#L164-L165](https://github.com/pypa/pipx/blob/1.18.2/src/pipx/commands/manifest.py#L164-L165)
- [doc] `PIPX_DEFAULT_PYTHON`: "Python interpreter used when ``--python`` is not passed. Default: the interpreter running
  pipx (``sys.executable``)". —
  [environment-variables.rst#L37-L42](https://github.com/pypa/pipx/blob/1.18.2/docs/reference/environment-variables.rst#L37-L42)
- [source] On non-Windows systems the default is `str(Path(sys.executable).resolve())`, and an explicit `PIPX_DEFAULT_PYTHON` file path is
  also `.resolve()`d, which follows every symlink. —
  [interpreter.py#L197-L221](https://github.com/pypa/pipx/blob/1.18.2/src/pipx/interpreter.py#L197-L221).
  With the uv backend, pipx then runs `uv venv --python <python> --allow-existing` —
  [backends/uv.py#L86](https://github.com/pypa/pipx/blob/1.18.2/src/pipx/backends/uv.py#L86)
- [doc] Homebrew's `pipx` formula (1.18.1) depends on `python@3.15` —
  [formulae.brew.sh/formula/pipx](https://formulae.brew.sh/formula/pipx)
  (API: `"dependencies":["python@3.15"]`)
- [doc] After a Python upgrade: "Reinstall one … Reach for it after a Python upgrade". `pipx reinstall-all` is "Common
  after installing a new Python version so every app moves to it. Use ``--python`` to target a specific interpreter".
  `pipx install --force` keeps the old interpreter and ignores `--python`. —
  [manage-installed-apps.rst#L103-L131](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/manage-installed-apps.rst#L103-L131)
- [doc] `pipx health` "exits with status 1 when an environment cannot run its Python interpreter". `pipx repair
  [--python …]` "reuses the recorded metadata, like ``pipx reinstall``, and leaves healthy environments unchanged. It
  refuses a pinned package". —
  [troubleshoot.rst#L43-L72](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/troubleshoot.rst#L43-L72)
- [doc] "pipx builds venvs with your default Python … When a package drops support for your Python version, pip installs
  an older release without warning." —
  [troubleshoot.rst#L11-L12](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/troubleshoot.rst#L11-L12)
- [doc] Standalone Python: `--fetch-python=always --python 3.14` installs on a python-build-standalone build instead of a
  system Python. "``interpreter upgrade`` moves every environment on a standalone build to the newest patch release of
  its minor version". —
  [standalone-python.rst#L13-L84](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/standalone-python.rst#L13-L84)
- [doc] Python 3.15 note: pipx makes every import lazy on 3.15 (PEP 810), so a missing dependency fails "where pipx first
  uses it". This concerns pipx's own process, not the apps. —
  [troubleshoot.rst#L191-L198](https://github.com/pypa/pipx/blob/1.18.2/docs/how-to/troubleshoot.rst#L191-L198)
- [community, 2024-06-05 → closed 2026-07-13] pipx#1442, opened by glyph: "The most common situation for pipx
  troubleshooting, as the docs suggest, is when your system Python version is upgraded … and nothing installed with pipx
  works any more." Retitled "Add explicit health and repair commands" and closed as completed. —
  [pypa/pipx#1442](https://github.com/pypa/pipx/issues/1442)
- [community, 2024-04-02] Rob Allen: after a Homebrew Python upgrade removed python@3.11 3.11.3 from the Cellar, pipx apps
  failed with "cannot execute: required file not found". The fix was `pipx reinstall-all`. —
  [akrabat.com/6991](https://akrabat.com/6991)

### Inferences
- [inference] The recipe for this repo would be `pipx install --python python3.14 'ansible-core~=2.21.0'`, then
  `pipx inject ansible-core -r <libs file>` (bcrypt, dnspython, jc, jmespath, passlib, proxmoxer, pyserial, requests),
  plus either `pipx inject --include-apps ansible-core ansible-lint pytest` or separate `pipx install ansible-lint` and
  `pipx install pytest` with their own injects.
- [inference, from interpreter.py `.resolve()` + Homebrew cleanup below] Homebrew pipx runs on python@3.15, so without
  `--python` or `PIPX_DEFAULT_PYTHON` every new environment lands on **3.15**, outside the 2.21 matrix. The resolved path
  is a patch-specific Cellar path, which `brew upgrade` deletes when it cleans up the old version. That is the 2024 akrabat
  failure, reached by a different route. Not observed on this Mac.
- [inference] `--fetch-python=always --python 3.14` takes Homebrew out of the interpreter's lifecycle.
  `pipx interpreter upgrade` then moves the environments forward across patches, and the minor stays at 3.14.
- (a) Interpreter: pipx does not prevent the break. It detects it (`pipx health`) and rebuilds with the injected set
  (`pipx repair` / `reinstall-all`), and that can be scripted. With a standalone 3.14 the break becomes a deliberate
  `interpreter prune` rather than a side effect of `brew upgrade`.
- (b) Drift: no lock for this environment shape. `pipx pin` freezes one machine's state; it is not a file you can review or
  share. The manifest lock cannot express injected libraries. Each `repair`/`reinstall` re-resolves from the recorded
  specs, so a rebuild after an interpreter break can pull newer versions than before.
- (c) Collections: unchanged. They stay in `~/.ansible/collections`. ansible-core's version is whatever spec was given at
  install.
- (d) Paths: the environment moves out of the repo, to `~/Library/Application Support/pipx/venvs/ansible-core` (path with a
  space) unless `PIPX_HOME` is set. Commands go on `PATH` via `~/.local/bin`. All 146 `.venv/bin/…` references, the
  `.claude/settings.json` allow-rules and both VS Code settings need rewriting. `activationScript` would point at a
  path containing a space, and the extension sources it with bash.

### Gaps
- Not verified on this Mac what `sys.executable` resolves to for Homebrew's pipx (its libexec venv Python → Cellar
  python@3.15 framework binary is the expected chain).
- Whether `pipx upgrade --include-injected` respects version specifiers given at inject time (for example
  `'proxmoxer~=2.3'`). The docs do not say.

---

## `uv tool install` (uv 0.13.1)

### Takeaway
uv tools give each tool an isolated environment with extra packages (`--with`, `--with-requirements`, which accepts
`requirements.txt` and `pylock.toml`), and executables from more packages (`--with-executables-from`). uv's docs use
Ansible as their worked example. The receipt records requirements, constraints and the requested Python, but not
resolved versions. A real per-tool lock exists only as the preview `tool-install-locks`, and it lives in the tool
directory, not the repo. Per the source, tool environments are created with `UpgradePolicy::Fixed`, so unlike
`uv venv`/project environments they do **not** follow uv-managed Python patch upgrades through the minor-version link.
uv's docs say that uninstalling the Python a tool uses breaks the tool.

### Cited Findings
- [doc] "When installing a tool with `uv tool install`, a virtual environment is created in the uv tools directory. The
  environment will not be removed unless the tool is uninstalled. If the environment is manually deleted, the tool will
  fail to run." "Tool environments are _not_ intended to be mutated directly." —
  [concepts/tools.md#L38-L45](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/tools.md#L38-L45).
  The directory is `~/.local/share/uv/tools` (`UV_TOOL_DIR`), and executables go to `~/.local/bin` (`UV_TOOL_BIN_DIR`) —
  [reference/storage.md#L148-L168](https://github.com/astral-sh/uv/blob/0.13.1/docs/reference/storage.md#L148-L168)
- [doc] "`uv tool install --with-executables-from ansible-core,ansible-lint ansible` … will install all executables from
  the `ansible`, `ansible-core`, and `ansible-lint` packages into the same tool environment". `--with` adds packages
  without exposing their executables. —
  [concepts/tools.md#L197-L229](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/tools.md#L197-L229),
  [guides/tools.md#L228-L234](https://github.com/astral-sh/uv/blob/0.13.1/docs/guides/tools.md#L228-L234)
- [source/doc] `--with-requirements`: "The following formats are supported: `requirements.txt`, `.py` files with
  inline metadata, and `pylock.toml`." `uv tool install` also takes `-c/--constraints`, `--overrides`, `--excludes`,
  `--python`, `--force`. —
  [uv-cli lib.rs#L5475-L5545](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-cli/src/lib.rs#L5475-L5545),
  [lib.rs#L1307-L1350](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-cli/src/lib.rs#L1307-L1350)
- [doc] Upgrades: "Tool upgrades will respect the version constraints provided when installing the tool"; "To instead
  replace the version constraints, reinstall the tool with `uv tool install`"; `uv tool upgrade X --reinstall`. —
  [concepts/tools.md#L117-L164](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/tools.md#L117-L164)
- [source] The receipt (`uv-receipt.toml`) stores `requirements` ("The first requirement is the tool target itself; any
  remaining requirements come from `--with`"), `constraints`, `overrides`, `excludes`, `build_constraints`, `python`
  (the request), entrypoints and options. It holds no resolved versions. —
  [uv-tool/src/tool.rs#L18-L36](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-tool/src/tool.rs#L18-L36)
- [doc/PR] Preview `tool-install-locks`, first merged 2026-06-26 (uv 0.11.x, "Add a full 'lockfile' to tool receipts"):
  "adds a standalone `uv.lock` alongside each installed tool's existing `uv-receipt.toml` … gated behind the
  `tool-install-locks` preview feature … Existing locked or installed versions are used as preferences". In 0.13.1:
  "Allow `uv tool upgrade` to upgrade installed tools when `tool-install-locks` is enabled". —
  [astral-sh/uv#18937](https://github.com/astral-sh/uv/pull/18937),
  [changelogs/0.11.x.md#L1000](https://github.com/astral-sh/uv/blob/0.13.1/changelogs/0.11.x.md#L1000),
  [CHANGELOG.md#L18-L22](https://github.com/astral-sh/uv/blob/0.13.1/CHANGELOG.md#L18-L22)
- [doc] "Each tool environment is linked to a specific Python version … will ignore non-global Python version requests
  like `.python-version` files … If the Python version used by a tool is _uninstalled_, the tool environment will be
  broken and the tool may be unusable." —
  [concepts/tools.md#L231-L242](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/tools.md#L231-L242).
  `uv tool upgrade --python 3.10 ruff` rebuilds on another interpreter —
  [guides/tools.md#L260-L282](https://github.com/astral-sh/uv/blob/0.13.1/docs/guides/tools.md#L260-L282)
- [source] Tool environments are created with `UpgradePolicy::Fixed` —
  [uv-tool/src/lib.rs#L327-L366](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-tool/src/lib.rs#L327-L366).
  `Fixed` is defined as "Use the selected interpreter's base executable without substituting a minor-version link", as opposed to `Patch`:
  "Allow patch upgrades through a suitable uv-managed minor-version link" —
  [uv-python-managed/src/managed.rs#L751-L758, L868-L879](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-python-managed/src/managed.rs#L751-L879).
  No file in `crates/uv-python-commands/src/` refers to tool environments (grep for `InstalledTools|tool_dir|uv_tool`
  across all files at the tag), so `uv python upgrade` and `uninstall` do not touch tool environments.
- [doc] For comparison, `uv python upgrade` "will retain the existing version as it may still be used by virtual
  environments. Virtual environments using the Python version will be automatically upgraded to the new patch version."
  — [python-versions.md#L162-L215](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/python-versions.md#L162-L215)
- [source] When a tool's link dangles, `get_environment` logs "Ignoring existing virtual environment linked to
  non-existent Python interpreter" and returns `None`
  ([uv-tool/src/lib.rs#L265-L320](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-tool/src/lib.rs#L265-L320)).
  `uv tool upgrade` then errors "`X` is not installed; run `uv tool install X` to install"
  ([upgrade.rs#L309-L326](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-tool-commands/src/upgrade.rs#L309-L326)).
  `uv tool upgrade --python …` recreates the environment when the requested interpreter differs
  ([upgrade.rs#L384-L427](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-tool-commands/src/upgrade.rs#L384-L427)).
  `uv tool install` drops an existing environment when an explicit `--python` does not match it
  ([install.rs#L1101-L1137](https://github.com/astral-sh/uv/blob/0.13.1/crates/uv-tool-commands/src/install.rs#L1101-L1137)).
- [doc] Tools installed by pipx block `uv tool install` from overwriting the same executable name unless `--force` is
  given. — [concepts/tools.md#L259-L263](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/tools.md#L259-L263)

### Inferences
- [inference] Shape for this repo:
  `uv tool install 'ansible-core~=2.21.0' --managed-python --python 3.14 --with-requirements libs.txt --with-executables-from ansible-lint,pytest -c constraints.txt`,
  where `constraints.txt` is a `uv pip compile` output (next section). The constraints are copied into the receipt, so
  later `uv tool upgrade` runs stay inside them until the tool is reinstalled with a new file. That is the nearest thing
  to a committed lock without a project.
- (a) Interpreter: the minor stays at 3.14, because the `--python 3.14` request is stored in the receipt and reused on
  reinstall. Patches do not follow (`Fixed`). A tool environment stays on the patch it was built with until
  `uv tool upgrade --reinstall`, `install --force` or `upgrade --python 3.14`. It breaks only when that patch is
  uninstalled, and `uv python upgrade` keeps old patches. With a mise or Homebrew Python found instead of a uv-managed
  one, the environment links to that Python's patch path and breaks under mise's 24h prune or `brew cleanup`, as in the
  earlier research. `--managed-python` avoids this. Recovery is a full `uv tool install --force …` with every flag
  repeated. `uv tool upgrade` refuses a dangling environment.
- (b) Drift: ranges re-resolve on every install and upgrade unless a compiled constraints file is passed. The
  `tool-install-locks` preview pins per machine (a `uv.lock` under `~/.local/share/uv/tools/ansible-core/`); it is not a
  repo artifact.
- (c) Collections: unchanged.
- (d) Paths: as with pipx, everything moves to `~/.local/share/uv/tools/ansible-core/bin/` (no space) and `~/.local/bin`.
  The 146 `.venv/bin` references, `.claude/settings.json` and VS Code settings change.
  `ansible_playbook_python` becomes the tool environment's Python, so proxmoxer and the rest must be in `--with`.
  `pytest` exposed via `--with-executables-from` runs inside the ansible environment, which pyserial and requests need.

### Gaps
- Whether `--with-requirements requirements.txt` stores the file path or its flattened contents in the receipt is not
  documented. The receipt struct suggests flattened contents, so editing the file does nothing until reinstall
  [inference].
- No uv doc says tool environments are excluded from transparent patch upgrades. That rests only on `UpgradePolicy::Fixed` in
  source, and was not observed on a machine.

---

## Lockfiles without a project: pip-tools `pip-compile`/`pip-sync`, `uv pip compile`/`uv pip sync`

### Takeaway
These pin every direct and transitive package to an exact version, optionally with hashes, in a committed
`requirements.txt` or `pylock.toml`. `pip-sync`/`uv pip sync` make an environment match it exactly. They pin packages,
not the interpreter. By default the lock is valid only for the Python version and platform it was compiled on;
`uv pip compile --universal` produces a marker-aware lock that is not.

### Cited Findings
- [doc] uv: "Locking is to take a dependency … and write an exact version to use to a file." Existing pins are kept on
  recompile, and `--upgrade-package`/`--upgrade` move them. "When installing with `uv pip install`, packages that are already
  installed will not be removed unless they conflict with the lockfile … To ensure the environment exactly matches the
  lockfile, use `uv pip sync` instead." `uv pip sync` accepts `requirements.txt` or PEP 751 `pylock.toml`. Constraints
  files "only control the _version_ of a requirement". —
  [pip/compile.md#L1-L158](https://github.com/astral-sh/uv/blob/0.13.1/docs/pip/compile.md#L1-L158)
- [doc] uv: "By default, uv's pip interface, i.e., `uv pip compile`, produces a resolution that is platform-specific, like
  `pip-tools`." `--python-version` is then "the exact python version to use". With `--universal`: "The resulting
  requirements file will contain markers to indicate which platform each dependency is relevant for." —
  [concepts/resolution.md#L84-L118](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/resolution.md#L84-L118)
- [doc] pip-tools 7.6.2: "`pip-compile` should be run from the same virtual environment as your project so conditional
  dependencies that require a specific Python version … resolve relative to your project's environment."
  `--generate-hashes` emits `--hash=sha256:` lines for pip's hash-checking mode. "`pip-sync` must be installed into and
  run from the same virtual environment as your project". Cross-environment: "users must execute `pip-compile` **on
  each Python environment separately**". —
  [README.md#L46-L49, L253-L258, L459-L464, L514-L535](https://github.com/jazzband/pip-tools/blob/v7.6.2/README.md#L514-L535)
- [source] This repo's dependency set has interpreter-dependent markers. ansible-lint 26.10.1 declares
  `pyyaml>=6.0.1; python_version < "3.14"` / `>= "3.14"` and `wcmatch` split at 3.12 (PyPI `requires_dist`), so a
  platform-specific lock compiled on 3.14 is not guaranteed valid on 3.15. —
  [PyPI ansible-lint 26.10.1](https://pypi.org/project/ansible-lint/26.10.1/)
- [doc] Python's own docs: venvs are "Considered as disposable — it should be simple to delete and recreate it from
  scratch", and the documented recreation path is installing from a requirements file. —
  [venv.rst#L49-L53, L270-L282](https://github.com/python/cpython/blob/3.14/Doc/library/venv.rst#L49-L53)

### Inferences
- [inference] Keeping `ansible/.venv` and adding a lock means `requirements.in` keeps today's ranges and comments,
  `requirements.txt` (or `pylock.toml`) becomes `uv pip compile --universal --python-version 3.14 [--generate-hashes]`
  output, and `bootstrap` becomes `uv pip sync`. `uv pip` needs no pip in the venv, which removes the `ensurepip` step.
  pip-tools would add a dependency inside the venv for no capability uv lacks, and `pip-sync` must run from inside the env.
- (a) Interpreter: no change in prevention; a lock says nothing about which Python. What changes is recovery: after
  `rm -rf .venv && mise …` the rebuild produces the same versions instead of whatever is newest that day.
- (b) Drift: solved. Exact versions plus optional hashes, and every upgrade is a reviewable diff of the compiled file.
- (c) Collections: ansible-core is pinned exactly (2.21.x), so a collection's `requires_ansible` check sees the same core on
  every rebuild. Galaxy collections stay on ranges, because galaxy has no lockfile.
- (d) Paths: nothing changes. `.venv` stays where it is.
- [inference] Compared with the uv-project option in the earlier research, this gives the same lock benefit but none of
  the automatic venv recreation (`uv sync` recreating a venv whose link dangles or whose version changed), since that
  applies only to projects.

### Gaps
- None material. pip-tools' handling of PEP 751 output was not checked, because uv covers it.

---

## Poetry 2.5.1 and PDM 2.29.2

### Takeaway
Both give a committed lockfile and an in-project `.venv`. Neither offers anything for this repo that a uv project
(covered in the earlier research) does not, and both are themselves Python applications. Homebrew builds them on
python@3.15, so they add one more environment to keep alive. Poetry recreates a venv only when its `python` file is
missing. PDM stores the interpreter path in an uncommitted `.pdm-python`. No community evidence was found of either being
used to manage an Ansible control-node environment. ansible-lint's install docs single out Poetry users.

### Cited Findings
- [doc] Poetry: "By default, Poetry will try to use the Python version used during Poetry's installation to create the
  virtual environment". `poetry env use /full/path/to/python | python3.7 | 3.7`. —
  [managing-environments.md#L21-L70](https://github.com/python-poetry/poetry/blob/2.5.1/docs/managing-environments.md#L21-L70).
  Since 2.0.0, `virtualenvs.use-poetry-python` defaults to `false`: "By default, Poetry will use the activated Python version"
  — [configuration.md#L640-L651](https://github.com/python-poetry/poetry/blob/2.5.1/docs/configuration.md#L640-L651)
- [doc] Poetry `virtualenvs.in-project`: without it, Poetry uses `{cache-dir}/virtualenvs` unless `{project-dir}/.venv` already exists. —
  [configuration.md#L540-L560](https://github.com/python-poetry/poetry/blob/2.5.1/docs/configuration.md#L540-L560).
  `package-mode = false` installs only dependencies, with no build or publish —
  [basic-usage.md#L109-L117](https://github.com/python-poetry/poetry/blob/2.5.1/docs/basic-usage.md#L109-L117)
- [source] Poetry's `is_sane()` checks only "if 'python' exists". If not, it prints "The virtual environment found in … seems to be
  broken" and recreates it. Cache-dir venv names embed the minor version (`{name}-py{minor}`), in-project ones are just
  `.venv`. —
  [virtual_env.py#L121-L123](https://github.com/python-poetry/poetry/blob/2.5.1/src/poetry/utils/env/virtual_env.py#L121-L123),
  [env_manager.py#L376-L379, L440-L445, L485-L496](https://github.com/python-poetry/poetry/blob/2.5.1/src/poetry/utils/env/env_manager.py#L376-L496)
- [doc] Poetry installation is recommended via pipx ("`pipx` will manage upgrades and uninstalls") or its official
  installer. — [_index.md#L31-L51](https://github.com/python-poetry/poetry/blob/2.5.1/docs/_index.md#L31-L51)
- [doc] PDM: "The interpreter path will be stored in `.pdm-python` and used by subsequent commands"; `PDM_PYTHON`
  overrides it; "**Do not** commit the `.pdm-python` file". —
  [project.md#L23-L26, L181-L194](https://github.com/pdm-project/pdm/blob/2.29.2/docs/usage/project.md#L23-L194).
  The venv defaults to `<project_root>/.venv` and the default backend is `virtualenv` —
  [venv.md#L10-L46](https://github.com/pdm-project/pdm/blob/2.29.2/docs/usage/venv.md#L10-L46).
  `pdm config use_uv true` is "Experimental", and "uv always generates universal lock files" —
  [uv.md#L1-L32](https://github.com/pdm-project/pdm/blob/2.29.2/docs/usage/uv.md#L1-L32)
- [doc] Homebrew `poetry` 2.5.1 and `pdm` 2.29.2 both depend on `python@3.15` —
  [formulae.brew.sh/formula/poetry](https://formulae.brew.sh/formula/poetry),
  [formulae.brew.sh/formula/pdm](https://formulae.brew.sh/formula/pdm)
- [doc] ansible-lint 26.10.1 install page: "If you are using [poetry], read this [discussion]". —
  [installing.md#L31-L32](https://github.com/ansible/ansible-lint/blob/v26.10.1/docs/installing.md#L31-L32)
- [community, 2021-02-08] Homebrew upgrades breaking a Poetry-managed venv ("dyld: Library not loaded:
  @executable_path/../.Python"). The author's fix was to recreate the venv. —
  [nicolaiarocci.substack.com](https://nicolaiarocci.substack.com/p/when-homebrew-breaks-python)

### Inferences
- (a) Poetry with in-project `.venv` on a floating interpreter link would not notice a 3.14→3.15 change, because
  `bin/python` still exists, so it would repeat the original failure. It recovers only from a dangling link. PDM pins a
  path in `.pdm-python`, which can dangle in the same way.
- (b) Both lock (`poetry.lock`, `pdm.lock`).
- (c) Same as any lock: core exact, collections unchanged.
- (d) `.venv` in-project keeps paths. Both add a second package manager alongside the uv already installed.

### Gaps
- The ansible-lint/Poetry discussion behind the link (discussion #2820) was not read.
- No forum or blog evidence found either way on Poetry or PDM for Ansible repos.

---

## Homebrew `ansible` and `ansible-lint` formulae; OS packages

### Takeaway
`brew install ansible` installs the umbrella `ansible` 14.5.0, which is ansible-core 2.21.5 plus the community
collections, in a libexec virtualenv on python@3.14, with every Python dependency pinned by the formula. Homebrew keeps
the interpreter alive and rebuilds the formula when it moves Python minors, so (a) never shows up as a dangling link. But the
user gets Homebrew's choice of versions, the umbrella's bundled collections (which this repo deliberately removed), no
`jc` and no `pytest`, and no supported way to add libraries. `ansible-lint` is a separate formula with **its own**
ansible-core copy. macOS has no OS package manager; MacPorts' port is behind.

### Cited Findings
- [source] Formula: `url …/ansible-14.5.0.tar.gz`, `include Language::Python::Virtualenv`, `depends_on "python@3.14"`.
  `pypi_packages extra_packages:` includes dnspython, passlib, proxmoxer, pywinrm and others. `install` is
  `virtualenv_install_with_resources without: "ansible-core"` then `venv.pip_install_and_link resource("ansible-core")`.
  It carries an unofficial passlib patch because bcrypt "breaks unmaintained passlib". —
  [ansible.rb#L1-L41, L332-L338, L607-L609](https://github.com/Homebrew/homebrew-core/blob/03f77721230a8722b91c41bc157c37dc65dd4248/Formula/a/ansible.rb#L1-L41)
- [source] The resource list includes ansible-core (2.21.5), bcrypt, dnspython, jmespath, passlib, proxmoxer, pyserial and
  requests. It does **not** include `jc` or `pytest` (grep of `resource "…"` names in the formula above).
- [source] `ansible-lint` formula: own virtualenv (`virtualenv_install_with_resources`), `depends_on "python@3.14"`,
  `depends_on "ansible" => :test`. Its test asserts that ansible-lint's reported core version equals the `ansible`
  formula's (`assert_match "[core #{ansible_lint_core_version}]"`). —
  [ansible-lint.rb#L18-L24, L148-L161](https://github.com/Homebrew/homebrew-core/blob/c2060bf07ce1a061185259548a656e4073b4f33a/Formula/a/ansible-lint.rb#L18-L161)
- [doc] Homebrew formula policy: "Python applications in `homebrew/core` use its current versioned Python formula.
  Update the dependency when `homebrew/core` moves to a new supported Python minor version." Every dependency is a
  `resource` with SHA-256, and "Homebrew's pip helper installs with dependency resolution disabled." "Ordinary
  importable libraries should normally be installed in a project environment with pip rather than packaged as
  formulae." "Users should not need to … manually add its modules to `sys.path`." —
  [Language-Specific-Formulae.md#L28-L47](https://github.com/Homebrew/brew/blob/7.0.9/docs/Language-Specific-Formulae.md#L28-L47)
- [doc] Homebrew on Python: Homebrew Python is PEP 668 externally managed, so use `python3 -m venv` for projects and
  `brew install pipx; pipx install APPLICATION` for CLI apps. "Use a Python version manager when a project requires a
  patch version or environment lifecycle independent of Homebrew upgrades." "A formula that declares a Python
  dependency is built and bottled for that Homebrew Python version. Homebrew must keep the dependency installed". —
  [Language-Runtimes-and-Packages.md#L39-L79](https://github.com/Homebrew/brew/blob/7.0.9/docs/Language-Runtimes-and-Packages.md#L39-L79)
  (page reviewed 2026-07-18; old `/Homebrew-and-Python` redirects here)
- [doc] `brew upgrade`: "Unless `$HOMEBREW_NO_INSTALL_CLEANUP` is set, `brew cleanup` will then be run for the upgraded
  formulae". `cleanup` will "remove old versions of installed formulae". `HOMEBREW_NO_AUTOREMOVE` stops `cleanup` and
  `uninstall` from removing "unused formula dependents". `brew pin` prevents upgrade. —
  [Manpage.md#L907-L912, L1797-L1803, L2417-L2418, L4924-L4927](https://github.com/Homebrew/brew/blob/7.0.9/docs/Manpage.md#L2417-L2418)
- [doc] Current state of Homebrew Python (formula API, 2026-10-16): `python@3.15` 3.15.0 is now installed as
  `$HOMEBREW_PREFIX/bin/python3`, and `python@3.14` is at 3.14.8. `ansible` 14.5.0 and `ansible-lint` 26.10.1 still
  depend on python@3.14, while `pipx`, `poetry` and `pdm` have moved to python@3.15. —
  [python@3.15](https://formulae.brew.sh/formula/python@3.15), [ansible](https://formulae.brew.sh/formula/ansible),
  [ansible-lint](https://formulae.brew.sh/formula/ansible-lint)
- [repo] This repo dropped the umbrella deliberately: it "duplicated 7 of the collections declared in requirements.yaml
  -- every one at a different version, with the galaxy copy silently winning." — `ansible/requirements.txt` lines 1–4.
- [doc] ade's README gives the collection search order as `ANSIBLE_COLLECTIONS_PATHS`, then `~/.ansible/collections`, then
  `/usr/share/ansible/collections`, then the virtual environment's site-packages, and says higher-priority copies
  "**override** collections in your virtual environment". —
  [ansible-dev-environment README](https://github.com/ansible/ansible-dev-environment/blob/v26.10.0/README.md)
- [doc] Ansible's distro guide has no macOS section (see first section). MacPorts' `py-ansible-core` is at **2.20.0**
  (MacPorts API, 2026-10-16). — [ports.macports.org/port/py-ansible-core](https://ports.macports.org/port/py-ansible-core/)

### Inferences
- (a) Interpreter: solved in the sense that Homebrew rebuilds the libexec venv as a unit and keeps python@3.14 installed
  as a dependency. When homebrew-core moves `ansible` to python@3.15, `brew upgrade` will put ansible-core 2.21 on 3.15,
  outside its support matrix, unless the move coincides with ansible 15 / core 2.22.
- (b) Drift: versions are pinned, but by Homebrew's commits, not this repo. `brew upgrade` can jump to ansible 15
  (core 2.22) whenever homebrew-core ships it. That breaks `prometheus.prometheus` (`requires_ansible <=2.21.99`, per
  `requirements.txt`), which galaxy then skips silently. `brew pin ansible` stops it, and pinned formulae can block
  dependents.
- (c) Collections: worse than today. The umbrella's bundled collections return in site-packages, and the
  `~/.ansible/collections` copies from `requirements.yaml` win. That is the exact duplication `requirements.txt` was
  written to remove.
- (d) Paths: commands in `/opt/homebrew/bin`. `.venv/bin/*` references break. `jc` is missing (community.general's `jc`
  filter is used in this repo per the `requirements.yaml` comment) and so is `pytest`. Adding them means `pip` into the
  formula's libexec. That is unsupported, and the pip-installed files belong to one keg, which `brew upgrade` replaces
  and `cleanup` deletes. Two ansible-core copies (ansible and ansible-lint formulae) are kept equal only by Homebrew's
  test.
- [inference] MacPorts 2.20.0 cannot satisfy `ansible-core ~= 2.21.0`.

### Gaps
- No Homebrew maintainer statement or community report was found specifically about `pip install` into
  `$(brew --prefix ansible)/libexec`. The keg-replacement consequence is inference from the manpage.

---

## Known issue: Homebrew, pyenv and mise Python upgrades breaking venvs, and what people do

### Takeaway
This is a well-worn failure. The venv's interpreter link points at a path the version manager later deletes or
re-targets, and packages stay behind in `lib/pythonX.Y`. Every source found, official and community, fixes it by
recreating the environment from a requirements or lock file. pipx and uv projects automate the rebuild. Python's
`venv --upgrade` is documented only for an in-place upgrade and does not move packages across minors.

### Cited Findings
- [doc] `python -m venv --upgrade`: "Upgrade the environment directory to use this version of Python, assuming Python
  has been upgraded in-place." — [venv.rst#L134-L136](https://github.com/python/cpython/blob/3.14/Doc/library/venv.rst#L134-L136)
- [doc] Venvs are "Not considered as movable or copyable -- you just recreate the same environment". —
  [venv.rst#L52-L53](https://github.com/python/cpython/blob/3.14/Doc/library/venv.rst#L52-L53)
- [doc] Homebrew: use a version manager when you need an "environment lifecycle independent of Homebrew upgrades". —
  [Language-Runtimes-and-Packages.md#L60](https://github.com/Homebrew/brew/blob/7.0.9/docs/Language-Runtimes-and-Packages.md#L60)
- [community, 2024-04-02] Homebrew removed python@3.11 3.11.3 on upgrade, pipx apps failed ("cannot execute: required
  file not found"), and the fix was `pipx reinstall-all`. — [akrabat.com/6991](https://akrabat.com/6991)
- [community, 2024-06-05] pipx#1442: Python upgrades are "the most common situation for pipx troubleshooting". —
  [pypa/pipx#1442](https://github.com/pypa/pipx/issues/1442)
- [community, 2021-02-08] "dyld: Library not loaded: @executable_path/../.Python" after Homebrew upgrades. The author
  recreates the venv "on the spot". — [nicolaiarocci.substack.com](https://nicolaiarocci.substack.com/p/when-homebrew-breaks-python)
- [doc] mise's own mitigations (from the earlier research): pin the minor in `[tools]`, set `upgrade.auto_prune = false`
  or `prune.exclude` "when something outside mise uses that path for good, such as a virtualenv". — earlier research,
  `research/python-venv-interpreter-upgrades/README.md` (mise `settings.toml#L4389-L4418`).

### Inferences
- [inference] `venv --upgrade` across a minor (3.14→3.15) would re-point `bin/python` and `pyvenv.cfg` but leave the
  packages in `lib/python3.14/site-packages`, so the user still loses them, which is the trigger in this repo. It is no
  substitute for reinstalling.
- [inference] The three remedies people use map onto the options above. Pinning the minor prevents the cross-minor case
  (mise `python = '3.14'`, uv `--python 3.14`, pipx `--python python3.14`). Recreate-from-lock makes the rebuild
  deterministic (lockfile options). An automatic rebuild removes the manual step: uv project `uv sync`, pipx
  `repair`/`reinstall-all`, uv tool `install --force`.

### Gaps
- No mise-specific community report of this failure was found. pyenv-specific reports were not searched separately.

---

## ansible-lint: same environment as ansible-core, or separate?

### Takeaway
ansible-lint 26.10.1's docs present pip and pipx as equals ("Use pipx to isolate Ansible-lint … as an alternative to
creating a virtual environment"). ansible-lint depends on ansible-core, so a separate environment carries a second
ansible-core that can differ from the one running playbooks. The docs' `ansible-lint[lock]` extra no longer exists in
26.10.1's metadata. The VS Code extension takes any `ansible-lint` path.

### Cited Findings
- [doc] "Ansible-lint does not support any installation methods that are not mentioned in this document." Supported:
  `pip3 install ansible-lint` ("This also installs ansible-core if it is not already installed"), pipx, `dnf`, source,
  the GitHub Action, and the `community-ansible-dev-tools` container. "Use [pipx] to isolate Ansible-lint from your current
  Python environment as an alternative to creating a virtual environment." —
  [installing.md#L15-L69](https://github.com/ansible/ansible-lint/blob/v26.10.1/docs/installing.md#L15-L69)
- [doc vs source conflict] The docs say "add `lock` extra … `pip3 install "ansible-lint[lock]"`" to get exact tested
  versions ([installing.md#L61-L69](https://github.com/ansible/ansible-lint/blob/v26.10.1/docs/installing.md#L61-L69)).
  26.10.1 on PyPI has `provides_extra: None` and no `extra ==` requirements
  ([PyPI JSON](https://pypi.org/pypi/ansible-lint/26.10.1/json)), and its `pyproject.toml` has no
  `optional-dependencies` ([pyproject.toml](https://github.com/ansible/ansible-lint/blob/v26.10.1/pyproject.toml)).
- [source] ansible-lint 26.10.1 requires `ansible-core!=2.17.*,>=2.16.19` and `ansible-compat>=26.3.0`, among others.
  — [PyPI](https://pypi.org/project/ansible-lint/26.10.1/)
- [doc] For pre-commit (isolated venv): "collection installed into `~/.ansible` are found by the hook". —
  [configuring.md#L127-L138](https://github.com/ansible/ansible-lint/blob/v26.10.1/docs/configuring.md#L127-L138)
- [doc] vscode-ansible 26.8.2 settings: `ansible.validation.lint.path` (default `ansible-lint`) is "Path to the
  ansible-lint executable". `ansible.ansible.path`: "All subcommands are expected to have adjacent locations".
  `ansible.python.activationScript` "will be sourced using bash before executing Ansible commands. When set, the
  Interpreter Path setting is ignored." —
  [package.json](https://github.com/ansible/vscode-ansible/blob/v26.8.2/package.json).
  The FAQ recommends creating a venv, installing ansible-lint in it, and pointing the extension's `ansible-lint` and `ansible`
  paths at it —
  [integrate-ansible-lint-with-language-server-venv.md#L1-L29](https://github.com/ansible/vscode-ansible/blob/v26.8.2/docs/faq/integrate-ansible-lint-with-language-server-venv.md#L1-L29)
- [source] Homebrew's `ansible-lint` formula is a separate venv whose ansible-core is kept equal to the `ansible`
  formula's only by a formula test (previous section).

### Inferences
- [inference] Separate (pipx, uv tool, or Homebrew): two ansible-core copies that upgrade independently, so lint and
  syntax-check can run a different core than `ansible-playbook`. Same environment (today's `.venv`, or
  `--with-executables-from ansible-lint` in one uv tool or pipx environment): one core, and ansible-lint's dependencies
  (black, yamllint, jsonschema, …) are in the same resolve as the playbook libraries.
- [inference] Either way, collections come from the shared `~/.ansible/collections`.
- [repo] `AGENTS.md` treats ansible-lint as advisory, not a verification step. In this repo it serves the VS Code extension.

### Gaps
- No ansible-lint doc says whether lint's ansible-core must match the core that runs playbooks.

---

## Community practice (forum.ansible.com, blogs, GitHub)

### Takeaway
What the forum shows is the official pair (pip into a venv or user site, or pipx with inject) and repeated "the library is
installed in a different Python than the one running Ansible" problems. No forum, blog or issue was found describing a
single-operator setup that uses `uv tool` or Poetry/PDM for Ansible. uv's own docs are the only source using Ansible as
a uv-tool example. Reddit could not be searched from this environment.

### Cited Findings
- [community, 2024-08-15] Missing `passlib` for `password_hash`. bcoca: "There can be multiple pythons, make sure the one
  executing Ansible is the same one that has passlib installed"; "You have 2 options, install the packages in the venv OR
  reconfigure the venv to use system packages also." konstruktoid's CI installs
  `ansible ansible-lint jmespath molecule-plugins[docker] passlib` together with pip. —
  [forum.ansible.com/t/7874](https://forum.ansible.com/t/ansible-cannot-find-passlib-when-creating-a-user-through-github-action/7874)
- [community, 2025-07-02] A user ran `pip install --include-deps ansible` (a pipx flag) and got "no such option". gotmax23:
  "pipx is a separate tool from pip." —
  [forum.ansible.com/t/43687](https://forum.ansible.com/t/impossible-to-install-ansible-with-pip3-12/43687)
- [doc] uv's tool docs use `uv tool install --with-executables-from ansible-core,ansible-lint ansible` as their example. —
  [concepts/tools.md#L210-L217](https://github.com/astral-sh/uv/blob/0.13.1/docs/concepts/tools.md#L210-L217)
- [doc] Ansible's own dev tooling, ade 26.10.0, builds per-project venvs and installs collections **into site-packages**,
  explicitly to avoid `~/.ansible/collections` overriding them. —
  [ansible-dev-environment README](https://github.com/ansible/ansible-dev-environment/blob/v26.10.0/README.md)

### Inferences
- [inference] Community material backs a rule this repo already follows: every library a module or filter imports
  belongs in the interpreter that runs `ansible-playbook`. Tool-style installs (pipx, uv tool) can satisfy it only through
  inject or `--with`.

### Gaps
- r/ansible is not reachable (`reddit.com` is blocked for the search tool), so I found no single-operator or homelab
  practice from there. No dated blog post on Ansible via `uv tool` or a uv project was found; one search hit, a Census
  Bureau GitHub Enterprise commit with an Ansible `pyproject.toml`, was not fetched.

---

## What each approach changes for this setup (failure modes a–d)

### Takeaway
No host-installed option fixes all four on its own. Of (a) and (b), only the uv project from the earlier research both
pins the minor and rebuilds automatically from a committed lock while keeping `.venv` paths. Lockfiles alone fix (b) and
keep (d). pipx and uv tool fix little that a pinned minor plus a lock does not, and they break (d). Homebrew fixes (a)
mechanically but regresses (b)–(d). Nothing here addresses (c), because collections live in `~/.ansible/collections` and
galaxy has no lock.

### Cited Findings
- All rows rest on the sections above. Today's baseline: `python = '3.14'` in mise, `~=` ranges, collections ranged in
  `requirements.yaml` and installed to `~/.ansible/collections`, and 146 `.venv/bin` references [repo].

### Inferences
[inference] for every cell; the evidence is in the sections above.

| approach | (a) interpreter changes | (b) dependency drift | (c) collection/core drift | (d) VS Code, `.venv/bin`, Mac workflow |
|---|---|---|---|---|
| today: mise venv + `~=` ranges | minor pinned since `3.14`. Patch prune can still dangle it, and recovery is manual (earlier research) | drifts on every bootstrap | core held in 2.21.x by `~=`. Collections ranged | works |
| venv + `uv pip compile --universal` / `uv pip sync` | unchanged; recovery becomes deterministic | **fixed**: exact pins, optional hashes, reviewable diffs | core exact. Collections unchanged | **unchanged** |
| uv project (earlier research) | minor pinned via `.python-version`. `uv sync`/`uv run` recreate a dangling or mismatched `.venv` | **fixed** (`uv.lock`) | core exact. Collections unchanged | **unchanged** (`.venv` stays) |
| pipx 1.18.2 + inject | breaks on Homebrew Python patch upgrades if left on Homebrew. `health`/`repair` detect and rebuild. A standalone 3.14 via `--fetch-python` decouples it | no lock for an injected environment. `pin` is per machine. Manifest locks allow one requirement per environment | core per install spec | env moves to `~/Library/Application Support/pipx` (space). Every `.venv/bin` reference and VS Code setting changes |
| `uv tool install` + `--with` | minor held by recorded `--python 3.14`. Patch fixed per environment. Breaks only if that patch is uninstalled. Recovery is `install --force` with every flag | ranges re-resolve. A compiled `-c constraints.txt` persists in the receipt. `tool-install-locks` (preview) pins per machine | core per spec or constraint | env moves to `~/.local/share/uv/tools`. Every `.venv/bin` reference and VS Code setting changes |
| Poetry / PDM | Poetry rebuilds only if `python` is missing. PDM pins a path in `.pdm-python` | **fixed** (lockfile) | core exact | `.venv` kept. Adds a second Python-based manager on python@3.15 |
| Homebrew `ansible` (+ `ansible-lint`) | never dangles. Formula rebuilt per Python minor, and may land 2.21 on 3.15 | Homebrew's pins, Homebrew's schedule. `brew upgrade` can jump to core 2.22 | **regresses**: umbrella collections return and duplicate `requirements.yaml` | `/opt/homebrew/bin`. No `jc`, no `pytest`, no supported way to add libraries. Two ansible-core copies |
| MacPorts `py-ansible-core` | n/a | n/a | 2.20.0 cannot meet `~= 2.21.0` | n/a |

### Gaps
- None of the interpreter-link behaviour for pipx (Homebrew Cellar resolution) or uv tool (`UpgradePolicy::Fixed`) was
  observed on this Mac. Both come from source reading at the pinned tags.
