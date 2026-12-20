# Nix-based Ansible control-node environments, weighed against `ansible/.venv` on a Mac with no Nix installed

Researched 2026-10-16. Pinned versions: nixpkgs `nixos-26.05` at
`26f4107e47e3ad0ffd0db220469ba83b6f6d96e8` (branch head, 2026-10-15). The repo's `nix/flake.lock`
locks `nixpkgs` (`nixos-26.05`) at `597283ad8aa0b331c788e97c4c262d58877074ef`, lastModified
2026-07-24 01:29 UTC. `nixpkgs-unstable` was checked at `f20cd90e28fe0403873f473b29e42662cd86e8c4` and
is labelled **[unstable]** wherever it appears. ansible-core docs and source are from `stable-2.21`.
uv2nix and pyproject.nix publish **no tags or releases** (GitHub API returns none), so their docs
are cited at master commits: uv2nix `7aba73a3d8` (2026-10-16) and pyproject.nix `ddc400a688`
(2026-10-10). Also cited: nix-direnv `3.2.0` (2026-07-28), Determinate nix-installer `v3.23.2`
(2026-10-13), and vscode-ansible `v26.8.2` (2026-08-26).

Labels: **[doc]** published docs or manual. **[source]** package expression or code at the pinned
ref. **[repo]** this repository's files. **[community]** with date. **[inference]** follows from the
cited facts and was not observed. Nothing was run locally: no nix, no docker, no repo scripts.

## What nixos-26.05 ships: ansible, ansible-core, ansible-lint, and the Python version

### Takeaway
nixos-26.05 ships **ansible-core 2.21.1** on **Python 3.13**. The top-level `ansible` attribute is
`toPythonApplication` of `python3Packages.ansible-core`, so 2.21 is on stable and not only in
unstable. The branch carries exactly one ansible-core version, with no versioned attributes.
`ansible-lint` is stuck at 25.8.2 on both stable and unstable. ansible-core propagates the umbrella
`ansible` 13.7.0, which is built for core 2.20. The repo's current lock pins ansible-core 2.21.0.

### Cited Findings
- **[source]** `python3Packages.ansible-core`: `version = "2.21.1"`, `disabled = pythonOlder "3.12"`. — [core.nix L35, L38](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/ansible/core.nix#L35-L38)
- **[source]** History on the 26.05 branch:
  - 2026-05-19: `2.20.5 -> 2.21.0` ([488117ab](https://github.com/NixOS/nixpkgs/commit/488117ab3c7cf9a00a0a7edcc44aca6f1fca099f)).
  - 2026-07-24: `2.21.0 -> 2.21.1`, "(cherry picked from commit 301783644a…)", i.e. a backport ([9bf093c1](https://github.com/NixOS/nixpkgs/commit/9bf093c1b99245fd3f845cc4b47a0590f652e878)).
  - No later bump. — [branch history](https://github.com/NixOS/nixpkgs/commits/nixos-26.05/pkgs/development/python-modules/ansible/core.nix)
- **[source]**/**[repo]** At the repo's locked rev `597283ad…`, core.nix still has `version = "2.21.0"`. The lock predates the 2.21.1 backport. — [core.nix @597283ad](https://github.com/NixOS/nixpkgs/blob/597283ad8aa0b331c788e97c4c262d58877074ef/pkgs/development/python-modules/ansible/core.nix#L35), `nix/flake.lock`
- **[source]** `python3 = python313;`, `python3Packages = dontRecurseIntoAttrs python313Packages;`, and `ansible = python3Packages.toPythonApplication python3Packages.ansible-core;` — [all-packages.nix L4829, L4833](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/top-level/all-packages.nix#L4829-L4833), [L5065](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/top-level/all-packages.nix#L5065)
- **[source]** Grepping all-packages.nix for "ansible" finds only `ansible`, `ansible-language-server` and `ansible-builder`. There are no `ansible_2_NN` attributes. Versioned attributes were removed upstream: "ansible_2_19: remove" (2025-11-11). — [all-packages.nix](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/top-level/all-packages.nix), [6bfa3357](https://github.com/NixOS/nixpkgs/commit/6bfa3357c66621306fca19c6ffb35c44b1957c84)
- **[source]** The python-packages.nix attributes are `ansible`, `ansible-core`, `ansible-compat`, `ansible-builder`, `ansible-runner`, `ansible-pylibssh` and `pytest-ansible`. — [python-packages.nix L805-L821](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/top-level/python-packages.nix#L805-L821)
- **[source]** The umbrella `python3Packages.ansible` is at `version = "13.7.0"`. Its comment reads: "we make ansible-core depend on ansible, not the other way around, since when you install ansible-core you will not have ansible executables installed in the PATH variable". Also `pythonRemoveDeps = [ "ansible-core" ]`. — [ansible/default.nix L27, L38-L41](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/ansible/default.nix#L27-L41)
- **[source]** ansible-core's `dependencies` begin with `# depend on ansible instead of the other way around` and then `ansible`. — [core.nix L65-L67](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/ansible/core.nix#L65-L67)
- **[doc]** Ansible 13.7.0 on PyPI requires `ansible-core~=2.20.6`. Ansible 14.5.0 requires `ansible-core~=2.21.5`. — [PyPI ansible 13.7.0](https://pypi.org/project/ansible/13.7.0/), [PyPI ansible 14.5.0](https://pypi.org/project/ansible/14.5.0/)
- **[source]** `ansible-lint` is at `version = "25.8.2"`, and it depends on `python3Packages.ansible-core`. The last version bump on the 26.05 branch was 2025-08-26. **[unstable]** has the same 25.8.2. — [ansible-lint/package.nix L11, L33](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/by-name/an/ansible-lint/package.nix#L11), [unstable](https://github.com/NixOS/nixpkgs/blob/f20cd90e28fe0403873f473b29e42662cd86e8c4/pkgs/by-name/an/ansible-lint/package.nix)
- **[doc]** Upstream as of 2026-10-16:
  - ansible-core 2.21.5, released 2026-10-05, `requires_python >=3.12`.
  - ansible-core 2.22.0rc1, 2026-10-13.
  - ansible-lint 26.10.1, 2026-10-13.
  - ansible 14.5.0, 2026-10-06.
  - Sources: [PyPI ansible-core](https://pypi.org/project/ansible-core/#history), [PyPI ansible-lint](https://pypi.org/project/ansible-lint/#history)
- **[unstable]** ansible-core is at `2.21.4`, umbrella `ansible` at 14.4.0, and `python3 = python314`. — [core.nix](https://github.com/NixOS/nixpkgs/blob/f20cd90e28fe0403873f473b29e42662cd86e8c4/pkgs/development/python-modules/ansible/core.nix#L35), [all-packages.nix L4429](https://github.com/NixOS/nixpkgs/blob/f20cd90e28fe0403873f473b29e42662cd86e8c4/pkgs/top-level/all-packages.nix#L4429)
- **[source]** Precedent from the previous release: `nixos-25.11` (head `b6018f87`) still ships ansible-core `2.19.4`. Its last version bump was 2025-11-07 ([74f658bd](https://github.com/NixOS/nixpkgs/commit/74f658bd1b05dcd19b9828c428b636dc9dcc7b04)). Upstream has since released 2.19.14 (2026-10-05, PyPI), and 2.20 never reached 25.11. — [25.11 core.nix](https://github.com/NixOS/nixpkgs/blob/b6018f87da91d19d0ab4cf979885689b469cdd41/pkgs/development/python-modules/ansible/core.nix)
- **[doc]** The nixpkgs manual's CPython schedule: "After YY.05 Release | Bump default CPython interpreter to latest stable". Also: "only the most recent two interpreters package sets are built". — [python.section.md L2248-L2268](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/doc/languages-frameworks/python.section.md#L2248-L2268)

### Inferences
- **[inference]** Pinning nixpkgs to a release branch fixes the ansible-core minor version for that branch's life. 26.05 means 2.21, and so does every `flake update` within 26.05. Patch releases arrive only when someone backports them. Today that leaves the branch four releases behind upstream (2.21.1 vs 2.21.5). On 25.11 it fell ten behind.
- **[inference]** NixOS 26.11 will probably ship ansible-core 2.22 and `python3 = python314`. Unstable is already on python314, and 2.22.0rc1 is out ahead of the 26.11 release. Moving to 26.11 would cross the repo's `ansible-core ~= 2.21.0` pin. It would also cross prometheus.prometheus' `requires_ansible <=2.21.99`, which `requirements.txt` says breaks silently on 2.21+ galaxy.
- **[inference]** `nix/flake.nix` has a single `nixpkgs` input, and it also builds the NixOS hosts ([repo] `nix/flake.nix`). Bumping the hosts to 26.11 would move ansible too, unless ansible gets its own input, for example a second `nixos-26.05` input.

### Gaps
- Hydra or binary-cache status of `python313Packages.ansible-core` on aarch64-linux (the Docker case) and aarch64-darwin was not checked.
- Whether 2.21.2+ will be backported to 26.05 is unknown. No open backport PR was checked.

## Adding Python libraries next to ansible, and whether this repo's libraries are packaged

### Takeaway
There are two mechanisms. `python3.withPackages` is documented in the manual. ansible-core's own
`extraPackages` argument exists only in the source. All nine extra libraries in `requirements.txt`
are packaged on 26.05. Checked against this repo's `~=` pins, **9 of 11 requirement lines are
satisfied and 2 are not**: `bcrypt` (5.0.0 vs `~= 4.0`) and `ansible-lint` (25.8.2 vs `~= 26.0`).

### Cited Findings
- **[doc]** "The `python.withPackages` function provides a simpler interface to the `python.buildEnv` functionality. It takes a function as an argument that is passed the set of python packages and returns the list of the packages to be included in the environment." — [python.section.md L534-L579](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/doc/languages-frameworks/python.section.md#L534-L579)
- **[doc]** Other package versions require overriding the interpreter with `packageOverrides`: "We can override the interpreter and pass `packageOverrides`." — [python.section.md L1718-L1760](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/doc/languages-frameworks/python.section.md#L1718-L1760)
- **[source]** The env builder wraps every executable it links with `--set NIX_PYTHONPREFIX "$out"`, `--set NIX_PYTHONEXECUTABLE …` and `--set NIX_PYTHONPATH …`. So an `ansible-playbook` from `python3.withPackages (ps: [ ps.ansible-core ps.proxmoxer … ])` sees the env's libraries. — [interpreters/python/wrapper.nix L59-L64](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/interpreters/python/wrapper.nix#L59-L64)
- **[source]** core.nix takes `extraPackages ? _: [ ]` ("Additional packages to add to dependencies") and appends `++ extraPackages python.pkgs`. That allows `python3Packages.ansible-core.override { extraPackages = ps: [ ps.proxmoxer … ]; }`. The manual does not document it. — [core.nix L30, L88](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/ansible/core.nix#L30)
- **[community, 2025-11-26]** Adding `jmespath` to `home.packages` did not make it importable for ansible, because the store wrapper isolates the environment. A devenv with a venv pulled ansible 2.19.3 on Python 3.13.8 and broke the author's playbooks ("Conditionals must have a boolean result"). Pinning an older version meant building from source, which took too long (paraphrased). What worked was `pkgs.python312.withPackages` with `ansible`, `ansible-core` and `jmespath`. — [Kun Xi, "Ansible in Nix"](https://www.kunxi.org/blog/2025/11/ansible-in-nix/)
- **[source]** Versions on nixos-26.05 (each a `pkgs/development/python-modules/<name>/default.nix` at `26f4107e`):

  | requirements.txt | 26.05 version | satisfied? |
  |---|---|---|
  | `ansible-core ~= 2.21.0` | 2.21.1 | yes |
  | `ansible-lint ~= 26.0` | 25.8.2 ([package.nix L11](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/by-name/an/ansible-lint/package.nix#L11)) | **no** |
  | `bcrypt ~= 4.0` | 5.0.0 ([bcrypt/default.nix L21](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/bcrypt/default.nix#L21)) | **no** |
  | `dnspython ~= 2.0` | 2.8.0 | yes |
  | `jc ~= 1.0` | 1.25.6 | yes |
  | `jmespath ~= 1.0` | 1.1.0 | yes |
  | `passlib ~= 1.0` | metapackage over `libpass` 1.9.3 ([passlib/default.nix](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/passlib/default.nix)) | yes by version. It is a different distribution (libpass fork) |
  | `proxmoxer ~= 2.3` | 2.3.0 | yes |
  | `pyserial ~= 3.5` | 3.5 | yes |
  | `pytest ~= 9.0` | 9.0.3 | yes |
  | `requests ~= 2.0` | 2.33.1 | yes |
- **[doc]** The pyproject.nix "requirements" use case loads `requirements.txt` with `pyproject-nix.lib.project.loadRequirementsTxt`. It asserts `project.validators.validateVersionConstraints { inherit python; } == { }` ("Assert that versions from nixpkgs matches what's described in requirements.txt") and renders `python3.withPackages (project.renderers.withPackages { inherit python; })`. — [use-cases/requirements/flake.nix @ddc400a6](https://github.com/pyproject-nix/pyproject.nix/blob/ddc400a688/doc/src/use-cases/requirements/flake.nix)
- **[doc]** The manual's venv FAQ covers `venvShellHook`, where Nix supplies the interpreter and `pip install -r requirements.txt` runs in `postVenvCreation`. It calls this "not very idiomatic from Nix perspective" and notes "the `pip install` is an imperative action". The hand-rolled variant prints "Skipping venv creation, '${venvDir}' already exists" when the directory exists. — [python.section.md L1859-L1972](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/doc/languages-frameworks/python.section.md#L1859-L1972)

### Inferences
- **[inference]** With nixpkgs packages, `requirements.txt` ranges stop meaning "newest within range". They mean "whatever this nixpkgs commit has". Run against this repo, the pyproject.nix validator would fail on `bcrypt` and `ansible-lint`. Keeping `bcrypt` 4.x means writing a `packageOverrides` derivation, since nixpkgs 26.05 carries only 5.0.0 (and 3.x for i686). Keeping `ansible-lint` 26.x means packaging it too, or relaxing the pin.
- **[inference]** `passlib` from nixpkgs is libpass 1.9.3, not PyPI `passlib` 1.7.x. Anything that depends on passlib-specific behaviour is a different code path from today's venv.

### Gaps
- Why the repo pins `bcrypt ~= 4.0`, and whether bcrypt 5.0.0 with libpass 1.9.3 works for Ansible's `password_hash`, was not researched.

## Collections: does nixpkgs package them, and are there community patterns for pinning them

### Takeaway
nixpkgs packages **no individual collections**. Its only collection content is the umbrella
`ansible` (13.7.0, built for core 2.20), and **ansible-core propagates it**. That reintroduces the
bundled collections this repo removed on purpose. Community practice is still `ansible-galaxy`
into a path. Fixed-output-derivation (FOD) approaches exist but are small and unmaintained:
a 2021 Discourse snippet, ansible2nix (last push 2024-08), and Nixible.

### Cited Findings
- **[source]** The umbrella's dependency comment: "lots of collections with dedicated requirements.txt and pyproject.toml files, add the dependencies for the collections you need conditionally and install ansible using overrides to enable the collections you need." — [ansible/default.nix L45-L80](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/ansible/default.nix#L45)
- **[community, opened 2022-08-25, still open, labelled stale 2025-07-03]** nixpkgs #188279, "ansible-core includes ansible collections": with only `ansible-core` installed, `ansible-galaxy collection list` shows about 100 collections. The comments say:
  - Former maintainer mweinelt (2023-06-05): the dependency direction is deliberate. Collections take about 350 MB, and no mechanism exists to select individual collection packages (paraphrased from the fetched summary). PR #166447 removed the old `ansible-collections` package.
  - ralismark (2023-04-03): removing the dependency made `ansible-galaxy` fail with "None of the provided paths were usable".
  - [issue](https://github.com/NixOS/nixpkgs/issues/188279)
- **[community, 2023-01-19]** hexa on Discourse: "the collections would need to be installed into the same python environment that ansible-core exists in". Yajo replied that "sometimes collections are not python packages, but are installed through Ansible Galaxy instead". — [Why ansible-core depends on ansible in Nixpkgs?](https://discourse.nixos.org/t/why-ansible-core-depends-on-ansible-in-nixpkgs/24755)
- **[community, 2020-11 to 2024-12]** Discourse, "Ansible: How to manage collections with nix?":
  - The opener says nixpkgs "currently provides no framework for dealing with collections".
  - guyonvarch (2021-08) gave a FOD pattern: `builtins.fetchurl { url = "https://galaxy.ansible.com/download/${name}-${version}.tar.gz"; sha256 = …; }`, then a `runCommand` with `ANSIBLE_COLLECTIONS_PATH=$out` and `ansible-galaxy collection install …/collection.tar.gz`.
  - A later report: installing from Galaxy inside the build fails with "Temporary failure in name resolution", because the sandbox has no network.
  - teto turned it into `ansible2nix`.
  - [thread](https://discourse.nixos.org/t/ansible-how-to-manage-collections-with-nix/9983)
- **[source]** `teto/ansible2nix`: last push 2024-08-07, 8 stars. — [repo](https://github.com/teto/ansible2nix)
- **[community]** Nixible (GitLab `TECHNOFAB/nixible`, last activity 2026-06-24, 12 stars) is "a Nix-based tool for managing Ansible playbooks". Collections are declared as `collections = { "community-general" = { version = "8.0.0"; hash = "sha256-..."; }; };`. The landing page does not explain how locking or hashes work, Python dependencies, or the ansible-core version. — [nixible.projects.tf](https://nixible.projects.tf/)
- **[source]** ansible-core 2.21's collection finder builds its search list from configured paths, then `if scan_sys_paths: paths.extend(sys.path)`. The first match wins in that order. — [_collection_finder.py L186-L200](https://github.com/ansible/ansible/blob/stable-2.21/lib/ansible/utils/collection_loader/_collection_finder.py#L186-L200)
- **[source]** `COLLECTIONS_SCAN_SYS_PATH`: "enable or disable scanning the sys.path for installed collections", `default: true`, ini `collections_scan_sys_path` in `[defaults]`, env `ANSIBLE_COLLECTIONS_SCAN_SYS_PATH`. `COLLECTIONS_PATHS` defaults to `{{ ANSIBLE_HOME ~ "/collections:/usr/share/ansible/collections" }}`. — [config/base.yml L278-L301](https://github.com/ansible/ansible/blob/stable-2.21/lib/ansible/config/base.yml#L278-L301)
- **[doc]** "If you don't specify a path, `ansible-galaxy collection install` installs the collection to the first path defined in COLLECTIONS_PATHS, which by default is `~/.ansible/collections`". — [collections_installing.rst L72-L74 (stable-2.21)](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_installing.rst#L72-L74)
- **[repo]** `ansible/requirements.txt`: the umbrella "duplicated 7 of the collections declared in requirements.yaml -- every one at a different version, with the galaxy copy silently winning". `ansible/requirements.yaml`: "A collection that is used but not listed fails at runtime rather than silently resolving." `ansible.cfg` sets no `collections_path`.

### Inferences
- **[inference]** Any nixpkgs-built ansible-core puts ansible 13.7.0's bundled collections (93, by the count in the repo's `requirements.txt` comment; about 100 per #188279 in 2022), built for core 2.20, on `sys.path`. Galaxy copies in `~/.ansible/collections` still win where both exist. But a collection the repo uses without listing it would quietly resolve to the 13.7.0 copy, which breaks the invariant `requirements.yaml` states. `collections_scan_sys_path = False` in `ansible.cfg` should restore the invariant. To prove it, remove one listed collection and confirm the run fails. Not run.
- **[inference]** A FOD per collection is an exact version plus hash. That replaces the `>=x,<y` ranges in `requirements.yaml` with exact pins and a hash to update on every bump. Nothing in nixpkgs maintains those hashes.
- **[inference]** `oefenweb.locales` is fetched from `git@github.com:…` (`scm: git`). A sandboxed fetch has no ssh agent, so it would need an https `fetchgit`. The six Galaxy roles track latest, and no FOD can express "latest".

### Gaps
- No maintained nixpkgs-native or widely used community mechanism for collections in 2025–2026 was found.
- Nixible's lock mechanism and activity level beyond the landing page were not examined.

## uv2nix and pyproject.nix: status and building an environment from uv.lock

### Takeaway
Both projects are active and **untagged**, so the docs track master. uv2nix builds a Nix-store
virtualenv from `uv.lock`, with interpreter, packages and hashes all pinned. Its own docs advise
against using it unless you deploy with Nix. For development they point to pyproject.nix's `impure`
template, where Nix supplies `python3` and `uv`, and `uv sync` manages `.venv`. Either way the
repo first has to become a uv project. Collections are untouched.

### Cited Findings
- **[source]** `pyproject-nix/uv2nix` and `pyproject-nix/pyproject.nix` have no releases and no tags (GitHub API). The latest commits are 2026-10-16 and 2026-10-10. — [uv2nix](https://github.com/pyproject-nix/uv2nix), [pyproject.nix](https://github.com/pyproject-nix/pyproject.nix)
- **[doc]** "`uv2nix` takes a uv workspace and generates Nix derivations dynamically using pure Nix code… heavily based on pyproject.nix." — [introduction.md](https://github.com/pyproject-nix/uv2nix/blob/7aba73a3d8/doc/src/introduction.md)
- **[doc]** "Before going further and adopting uv2nix, first consider if you really want/need it. You don't need uv2nix to develop uv projects with Nix. If you are not deploying your application with Nix it's likely that you don't want uv2nix and might be fine using the `impure` template from `pyproject.nix`." — [usage/getting-started.md](https://github.com/pyproject-nix/uv2nix/blob/7aba73a3d8/doc/src/usage/getting-started.md)
- **[doc]** The mechanics (same page):
  - `loadWorkspace { workspaceRoot = ./.; }` loads the workspace, and `workspace.mkPyprojectOverlay { sourcePreference = "wheel"; }` builds the overlay.
  - "Binary wheels are much more likely to 'just work' while sdists require manual overrides more often."
  - "uv doesn't lock build systems", so a separate `build-system-pkgs` overlay supplies them.
  - `pythonSet.mkVirtualEnv "…-env" workspace.deps.default` builds the virtualenv.
  - Dev shells set `UV_NO_SYNC=1`, `UV_PYTHON=<nix interpreter>` and `UV_PYTHON_DOWNLOADS=never`, and "do not use `uv run`".
- **[doc]** "Users coming from poetry2nix may be surprised to find that uv2nix doesn't come with any bundled overrides… Users will either have to maintain their own set of overrides, or use a third-party override collection." — [FAQ.md](https://github.com/pyproject-nix/uv2nix/blob/7aba73a3d8/doc/src/FAQ.md)
- **[doc]** Platform quirks: "Nixpkgs doesn't know which version of MacOS you're actually using", so `darwinSdkVersion` must be set for wheel selection. The Linux kernel version for markers is guessed from `linuxHeaders`. — [platform-quirks.md](https://github.com/pyproject-nix/uv2nix/blob/7aba73a3d8/doc/src/platform-quirks.md)
- **[doc]** "`uv2nix` supports nixpkgs `>=22.11`, but requires additional manual overrides for nixpkgs `<=24.11`", so 26.05 needs no extra steps. — [old-nixpkgs.md](https://github.com/pyproject-nix/uv2nix/blob/7aba73a3d8/doc/src/old-nixpkgs.md)
- **[doc]** The `hello-world` template pins `nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable"` and starts from `uv init --app --package`. It is an example, so a 26.05 input works under the line above. — [templates/hello-world/flake.nix](https://github.com/pyproject-nix/uv2nix/blob/7aba73a3d8/templates/hello-world/flake.nix)
- **[doc]** pyproject.nix templates: `pyproject` (nixpkgs packages from PEP 621), `requirements` (nixpkgs packages from requirements.txt), and `impure` ("without using Nix tooling for Python packages… Uses `uv` for Python package management"). The impure flake is `mkShell { packages = [ pkgs.python3 pkgs.uv ]; }`, with `LD_LIBRARY_PATH` set to manylinux1 libs on Linux and `shellHook = '' unset PYTHONPATH; uv sync; . .venv/bin/activate ''`. — [templates.md](https://github.com/pyproject-nix/pyproject.nix/blob/ddc400a688/doc/src/templates.md), [templates/impure/flake.nix](https://github.com/pyproject-nix/pyproject.nix/blob/ddc400a688/templates/impure/flake.nix)
- **[repo]** The earlier research describes converting `ansible/` to a uv project: `pyproject.toml`, a committed `uv.lock`, `.python-version`, and mise `python.uv_venv_auto = "source"`. — `research/python-venv-interpreter-upgrades/README.md`

### Inferences
- **[inference]** uv2nix is the only Nix option here where the ansible-core version comes from the project's lock rather than nixpkgs. That means 2.21.5 today and no forced jump at 26.11. Only the interpreter comes from nixpkgs.
- **[inference]** The impure template adds nothing over the uv-project conversion except a Nix-supplied interpreter. On this Mac that interpreter would exist only inside Docker.

### Gaps
- Whether uv2nix handles a "virtual" uv project (`uv init --bare`, no build system) as `workspace.deps.default` was not verified. The docs' examples all use `--package`.
- Wheel availability on aarch64-linux was not checked for every locked dependency, including transitive ones such as cryptography, lxml and bcrypt.

## devShells and direnv: making ansible-playbook available per project, and how upgrades work

### Takeaway
The pattern is a flake `devShells.<system>.default = mkShell { packages = [ ansibleEnv … ]; }`,
entered with `nix develop` or automatically by nix-direnv's `use flake`. `flake.lock` pins the
nixpkgs commit, which fixes interpreter, ansible-core and every Python library by store hash.
An upgrade is a lock bump. A minor ansible-core jump is a release-branch change. Collections
installed by galaxy are not covered by the lock. nix-direnv needs Nix on the host, so on this Mac
it applies only if Nix is installed.

### Cited Findings
- **[doc]** nix-direnv 3.2.0 is "A faster, persistent implementation of direnv's `use_nix` and `use_flake`". It:
  - "prevents garbage collection of build dependencies by symlinking the resulting shell derivation in the user's `gcroots`". `use_flake` "will prevent garbage collection of downloaded packages, including flake inputs".
  - watches `flake.nix` and `flake.lock`.
  - requires nix ≥ 2.4, direnv ≥ 2.21.3 and bash ≥ 4.4 ("MacOS ships with bash 3.2… install `direnv` via Nix or Homebrew").
  - on flakes: "the upstream flake api is not finalized, so we cannot guarantee stability after a nix upgrade."
  - [README @3.2.0](https://github.com/nix-community/nix-direnv/blob/3.2.0/README.md)
- **[repo]** The repo's upgrade flow: `nix/scripts/update.sh` bumps the pinned `nixos/nix` image and all flake inputs. A release upgrade means editing `nixpkgs.url` to the next branch. — `nix/README.md` ("Upgrading hosts")
- **[repo]** `nix/scripts/nix-shell.sh` deletes and recreates the `nix-store` Docker volume whenever the image pin changes ("recreate (Docker re-seeds it from the image on the next mount) when the pin changes"). — `nix/scripts/nix-shell.sh` L76-L84
- **[community, 2026-02-06 per search result; date not on page]** The business-operations ADR-0018 picks a Nix devShell to expose ansible plus sops, kubectl, helm and yq, setting `ANSIBLE_ROLES_PATH` and `BO_PLAYBOOKS`. Collections and Python dependencies are not addressed. — [ADR-0018](https://business-operations.codeberg.page/business-operations/decisions/0018-ansible-roles-structure.html)
- **[community, 2025-01-20]** A Freifunk Stuttgart commit, "ansible current version in nix-shell":
  - moves the flake input from `nixos-20.09` to `nixos-24.11` and replaces `ansible_2_10` with `ansible`.
  - adds `bash` and `direnv`.
  - prefixes `ansible-galaxy install -r requirements.yml` and `ansible-playbook` with `LC_ALL=C.UTF-8`.
  - Collections stay imperative `ansible-galaxy`. — [commit e1d4f22e](https://gitlab.freifunk-stuttgart.de/infrastruktur/ansible/-/commit/e1d4f22e9b13c406b8feccdc9138b408850c08fa.patch)
- **[community, opened 2023-03-25, open]** nixpkgs #223151, "Latest ansible fails to run with 'unsupported locale setting'". — [issue](https://github.com/NixOS/nixpkgs/issues/223151)

### Inferences
- **[inference]** What a lock bump changes, all at once: interpreter patch, ansible-core patch (backports only), every Python library, and on a branch change the ansible-core minor and the Python minor. What it never changes: collections and roles from `ansible-galaxy`, which still follow `requirements.yaml` ranges or track latest.
- **[inference]** On this Mac, mise already plays the direnv role (per-directory activation of `ansible/.venv`). direnv adds nothing without a host Nix.

### Gaps
- Nix's own manual pages for `nix flake update` and `nix develop` were not fetched. The upgrade mechanics above come from the repo's README and nix-direnv.

## Mac specifics: a Nix devShell inside Docker, and installing Nix on macOS instead

### Takeaway
No documented or community example was found of running Ansible from a Nix devShell inside a
Linux container on macOS. The repo's `nix-shell.sh` could run it mechanically. Within that wrapper:
- **ssh-agent forwarding works.** The repo already does it for deploy-rs, and OrbStack documents the socket.
- **The 1Password vault script does not work as-is.**
- **Collections would be reinstalled on every run** unless `collections_path` moves into the repo.
- **The working directory is wrong** for `ansible.cfg`.
- **The host VS Code extension cannot use a Linux store path** inside a Docker volume.

Installing Nix on macOS removes all of these, at the cost of a system-wide install the repo
currently avoids. It is the alternative path only.

### Cited Findings
- **[repo]** `nix/scripts/nix-shell.sh`:
  - L91-L97: `docker run --rm … -v "$REPO_ROOT:/work" -v "$STORE_VOL:/nix" -w /work/nix … sh -c "nix $ARGS"`.
  - L43-L45: `--ssh` adds `-v $HOME/.ssh:/root/.ssh:ro -v /run/host-services/ssh-auth.sock:/agent.sock -e SSH_AUTH_SOCK=/agent.sock`.
  - The `nix-store` volume holds the store.
  - The README documents `--ssh` as "run with SSH agent forwarding (for deploy-rs)".
- **[doc]** OrbStack: "To use SSH keys in containers (e.g. Git), you can forward your SSH agent from Mac to the container: `-v /run/host-services/ssh-auth.sock:/agent.sock -e SSH_AUTH_SOCK=/agent.sock` … You can also use `-v $SSH_AUTH_SOCK:/agent.sock` in most cases, but this will not work if you're using 1Password's agent." Also: "it should be compatible with all third-party tools, such as Dev Containers". — [OrbStack Docker docs](https://docs.orbstack.dev/docker/)
- **[community, Nov 2025; from a search-result summary, page not fetched]** One user bind-mounted `/run/host-services/ssh-auth.sock` into an OrbStack devcontainer. The 1Password agent listed keys, but connections failed with "No such file or directory". The thread is unresolved. — [1Password Community](https://www.1password.community/developers-69/connection-refused-when-accessing-1password-ssh-agent-within-devcontainer-23356)
- **[doc]** Ansible's config search order: "`ANSIBLE_CONFIG` (environment variable if set) · `ansible.cfg` (in the current directory) · `~/.ansible.cfg` · `/etc/ansible/ansible.cfg` … use the first file found". — [config.rst.j2 L23-L28 (stable-2.21)](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/templates/config.rst.j2#L23-L28)
- **[repo]** `ansible/ansible.cfg` sets `inventory = ./inventory.ini`, `vault_password_file = ./scripts/vault-password-op.sh` and `ssh_args = -o ControlMaster=no`, with no `collections_path`.
- **[doc]** 1Password CLI app integration requires the 1Password desktop app on Mac, Windows or Linux. Linux also needs PolKit and "A PolKit authentication agent running". The page does not mention containers. — [1password.dev/cli/app-integration](https://www.1password.dev/cli/app-integration/)
- **[doc]** Service accounts use `export OP_SERVICE_ACCOUNT_TOKEN=…` and need CLI ≥ 2.18.0. They have "hourly and daily limits", need `--vault` when more than one vault is accessible, and several commands are unsupported. — [1password.dev service accounts with CLI](https://www.1password.dev/service-accounts/use-with-1password-cli/)
- **[source]** nixpkgs 26.05 `_1password-cli` 2.34.0 has `license = lib.licenses.unfree` and `mainProgram = "op"`. — [package.nix L27, L98](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/by-name/_1/_1password-cli/package.nix#L27)
- **[repo]** `.vscode/settings.json` sets `"ansible.python.activationScript": "ansible/.venv/bin/activate"`, `"python.defaultInterpreterPath": "${workspaceFolder}/ansible/.venv/bin/python"`, `"ansible.ansible.path": "ansible"` and `"ansible.validation.lint.path": "ansible-lint"`.
- **[doc]** vscode-ansible v26.8.2 settings:
  - `ansible.python.activationScript`: "It will be sourced using bash before executing Ansible commands. When set, the Interpreter Path setting is ignored."
  - `ansible.executionEnvironment.enabled` (default `false`).
  - `containerEngine` (default `auto`, "podman then docker").
  - `image` (default `ghcr.io/ansible/community-ansible-dev-tools:latest`).
  - [package.json @v26.8.2](https://github.com/ansible/vscode-ansible/blob/v26.8.2/package.json)
- **[doc]** The alternative path, Determinate Nix Installer v3.23.2:
  - "By default, it installs Determinate Nix". Upstream Nix through `--prefer-upstream-nix` "isn't a supported configuration".
  - Apple Silicon is listed as stable, and it "enables Nix to survive macOS upgrades".
  - It uninstalls with `/nix/nix-installer uninstall` and keeps a receipt at `/nix/receipt.json`.
  - It creates `_nixbld` build users (GID/UID base 350) under launchd.
  - [README @v3.23.2](https://github.com/DeterminateSystems/nix-installer/blob/v3.23.2/README.md)
- **[source]** nix-darwin publishes no tags or releases; last push 2026-08-16. — [nix-darwin](https://github.com/nix-darwin/nix-darwin)

### Inferences
- **[inference]** Store paths live in the `nix-store` Docker volume and are aarch64-linux ELF. They do not exist on macOS and could not run there if they did. So a Nix-provided ansible, Python or venv can serve only processes inside a container. The Mac terminal, mise, and VS Code's `activationScript` keep needing the macOS `ansible/.venv`. That means **two ansible environments** to keep in sync, or VS Code moves into a Dev Container that has Nix inside it.
- **[inference]** The container sees the same bind-mounted `ansible/` directory. A container-side venv at `ansible/.venv` would overwrite the Mac's venv with links into `/nix/store`, so it needs a different path.
- **[inference]** On the vault script: `op` is not in the `nixos/nix` image. Adding it from nixpkgs needs `allowUnfree`. Even then, desktop-app integration needs the desktop app on the machine where `op` runs, so a Linux container cannot reach the Mac app. The options are:
  - a service account token passed into the container, which is a new long-lived credential with rate limits;
  - running `op` on the Mac and passing the vault password in, for example through an env var and a container-side `vault_password_file`;
  - a 1Password Connect server.

  Each changes `ansible.cfg` or the script, and none is the current "1Password prompt on the Mac" flow.
- **[inference]** `--rm` plus no `collections_path` sends `ansible-galaxy` installs to `/root/.ansible/collections` inside a throwaway container. Every run would start with no collections. `collections_path` would have to point under `/work/ansible` (gitignored), and the Mac `ansible.cfg` would then use that path too.
- **[inference]** `-w /work/nix` means `ansible.cfg` is not found. Each call needs `ANSIBLE_CONFIG=/work/ansible/ansible.cfg` or a `cd /work/ansible` inside `nix develop -c sh -c …`. A new wrapper or a `--workdir` option for `nix-shell.sh` would be required.
- **[inference]** On ssh:
  - The agent socket path is proven for deploy-rs, and OrbStack documents it as working with 1Password's agent.
  - `~/.ssh` is mounted read-only, so ssh cannot record new host keys in `known_hosts`.
  - Any `IdentityAgent` or macOS-path entries in `~/.ssh/config` would not resolve in the container. The user's ssh config was not read.
- **[inference]** `oefenweb.locales` installs over `git@github.com`, so `ansible-galaxy` in the container needs `git` and the forwarded agent. Whether the pinned `nixos/nix` image ships `git` was not checked.
- **[inference]** With Nix installed on macOS (alternative only): a devShell on aarch64-darwin plus nix-direnv, with `op` desktop integration, the ssh agent and VS Code all native, because they run on the Mac. The cost is a system-wide install: an APFS `/nix` volume, a launchd daemon and `_nixbld` users. The default is Determinate's distribution, not upstream Nix. It would also be a second Nix alongside the Docker workflow the repo documents, and uv2nix needs `darwinSdkVersion` set on macOS.

### Gaps
- No documented or community example of "ansible-playbook from a Nix devShell in Docker on macOS" was found.
- Per-invocation latency of `docker run` plus `nix develop` evaluation was not measured.
- Whether the user's `~/.ssh/config` uses `IdentityAgent` was not checked, deliberately.

## Community experience: managing Ansible with Nix

### Takeaway
Discussion is sparse and mostly from 2020–2023. The recurring pains are:
- collections: no nixpkgs mechanism, and ansible-core drags in the umbrella;
- Python libraries invisible unless built into the same environment;
- version lag and branch-jump upgrades;
- locale errors.

Recent public examples (2025–2026) use a devShell for `ansible` with imperative `ansible-galaxy`.
Searches found no r/NixOS or r/ansible threads.

### Cited Findings
- **[community, 2025-11-26]** Kun Xi hit a missing `jmespath` that a separate install could not fix, then an ansible 2.19 behaviour change after the version moved. Pinning an older version meant building from source, which took too long (paraphrased). — [kunxi.org](https://www.kunxi.org/blog/2025/11/ansible-in-nix/)
- **[community, 2023-01-20]** hexa said they had stepped away from Ansible maintenance and now use direnv and a shell.nix (paraphrased). Yajo proposed `withCollections`/`withRoles`/`withPackages` helpers and a prototype "Ansible Nix Bundler". `github.com/Yajo/ansible-nix-bundler` returns 404. — [Discourse 24755](https://discourse.nixos.org/t/why-ansible-core-depends-on-ansible-in-nixpkgs/24755)
- **[community, 2023-06-05]** mweinelt, former maintainer, said they had stepped back from maintaining the packages over a year earlier and asked for new maintainers (paraphrased). — [nixpkgs #188279](https://github.com/NixOS/nixpkgs/issues/188279)
- **[source]** The current maintainers in core.nix and default.nix are `HarisDotParis` and `robsliwi`. — [core.nix meta](https://github.com/NixOS/nixpkgs/blob/26f4107e47e3ad0ffd0db220469ba83b6f6d96e8/pkgs/development/python-modules/ansible/core.nix)
- **[community, 2025-01-20]** Freifunk Stuttgart moved four NixOS releases at once (20.09 → 24.11) and needed an `LC_ALL=C.UTF-8` prefix. — [commit](https://gitlab.freifunk-stuttgart.de/infrastruktur/ansible/-/commit/e1d4f22e9b13c406b8feccdc9138b408850c08fa.patch)
- **[community]** Discourse 9983: Galaxy installs cannot run inside the Nix sandbox (no network), and teto found `ansible-galaxy` difficult enough to build ansible2nix. — [thread](https://discourse.nixos.org/t/ansible-how-to-manage-collections-with-nix/9983)

### Inferences
- **[inference]** None of the community setups found pins collections in Nix and is maintained. The common shape matches this repo's mise setup: Nix, or mise, supplies the interpreter and ansible, and Galaxy supplies the collections.

### Gaps
- No Reddit threads surfaced. The 2026 date for business-operations ADR-0018 comes from the search result, not the page.

## Payoff per option against failure modes (a)–(d), given Nix runs only in Docker on this Mac

The failure modes:
- **(a)** the Python interpreter changes under the environment;
- **(b)** Python dependencies drift between installs;
- **(c)** collections drift against ansible-core;
- **(d)** the 1Password vault script, ssh agent, VS Code extension and Mac workflow.

### Takeaway
Every Nix option fixes (a). Most fix (b). None fixes (c) for collections, and nixpkgs ansible-core
adds two (c) hazards: the umbrella's collections on `sys.path`, and a minor-version jump coupled
to the NixOS release. Every Docker-hosted option makes (d) worse. The earlier non-Nix research
(uv project, or uv-owned Python) already addresses (a) and (b) natively on the Mac.

### Cited Findings
- **[repo]** Per the earlier research, a uv project fixes (a) and (b): `.python-version` pins the minor, `uv sync` recreates a mismatched `.venv`, and `uv.lock` makes installs identical. VS Code paths stay unchanged. — `research/python-venv-interpreter-upgrades/README.md`, "Idiomatic setup"
- Each table cell draws on the findings cited in the sections above. Cells are **[inference]** unless marked otherwise.

| option | (a) interpreter changes under env | (b) Python dep drift | (c) collection / core drift | (d) vault script, ssh, VS Code, Mac |
|---|---|---|---|---|
| **O1** nixpkgs `python3.withPackages` (or `ansible-core.override { extraPackages }`) in a flake devShell, run via `nix-shell.sh` | Fixed. Python 3.13 is a store path named by `flake.lock` and changes only on a lock bump, rebuilt as one unit, so no orphaned `lib/python3.X`. At 26.11 it becomes 3.14 together with ansible. | Fixed between installs (same lock, same hashes). But versions are nixpkgs', not `requirements.txt`'s: bcrypt 5.0.0 and ansible-lint 25.8.2 break the pins, and ansible-core patches lag (2.21.1 vs 2.21.5) | Core minor is frozen at 2.21 for 26.05, which suits prometheus' `<=2.21.99`, but a host-driven bump to 26.11 likely moves it to 2.22 unless ansible gets its own nixpkgs input. Collections are still galaxy ranges, as today. **New hazard:** ansible 13.7.0's ~93 collections on `sys.path` silently satisfy unlisted collections unless `collections_scan_sys_path = False` | Worse. `op` desktop integration cannot be reached from the container. Collections vanish with `--rm` unless `collections_path` moves into the repo. The workdir needs `ANSIBLE_CONFIG`. Host VS Code cannot use the env, so `ansible/.venv` stays as a second env. The ssh agent works via `/run/host-services/ssh-auth.sock`, but `~/.ssh` is read-only |
| **O2** Nix supplies only the interpreter (+uv): `venvShellHook` or the pyproject.nix `impure` template, in Docker | Partly. The venv's `bin/python` links to a `/nix/store` path pinned by the lock. A lock bump leaves the existing venv pointing at the old path, and `venvShellHook`-style hooks skip creation when the directory exists, the same class as today's mise failure. `uv sync` (impure template) recreates a mismatched venv | `pip -r requirements.txt` drifts as today. `uv sync` with `uv.lock` is locked | Unchanged from today: `requirements.txt` or `uv.lock` picks core, galaxy picks collections. No umbrella on `sys.path`, because the venv does not include nixpkgs ansible | Same Docker problems as O1. The venv must not live at `ansible/.venv`, which the Mac uses |
| **O3** uv2nix from `uv.lock` (`mkVirtualEnv`), in Docker | Fixed. Interpreter and venv are immutable store paths | Fixed. Exact versions and hashes come from `uv.lock`, independent of nixpkgs (ansible-core 2.21.5 and ansible-lint 26.x possible) | Core version comes from `uv.lock`, so there is no forced jump at 26.11. Collections are untouched (galaxy) | Same Docker problems as O1. Requires the uv-project conversion first, which on its own already fixes (a) and (b) on the Mac (row above the table) |
| **O4** Collections as FODs (Discourse snippet, ansible2nix, Nixible) on top of O1/O3 | — | — | Collections become exact version plus hash. The `>=,<` ranges are lost and every bump needs a hash update. Roles tracking latest cannot be expressed, and the git+ssh role needs an https fetch. Tooling is small and stale (ansible2nix last push 2024-08) | Same Docker problems |
| **O5** Install Nix on macOS + nix-direnv (alternative path only) | As O1/O3, native on aarch64-darwin, with the env GC-rooted by nix-direnv | As O1 or O3 | As O1 or O3 | `op` desktop integration, ssh agent and VS Code run on the Mac, so the Docker breakages disappear. The cost is a system-wide install (APFS `/nix`, launchd daemon, `_nixbld` users, Determinate Nix by default) next to the Docker Nix the repo documents. uv2nix needs `darwinSdkVersion` on macOS |

### Inferences
- **[inference]** On this Mac, a Docker-hosted Nix environment cannot replace `ansible/.venv`, because VS Code, mise and `op` desktop integration are host-side. It can only be added beside the venv. That doubles the environments instead of stabilising the one that broke.
- **[inference]** The one thing Nix offers that the uv conversion does not is a store-immutable environment that cannot lose its packages (O1/O3). The uv conversion recovers automatically via `uv sync`, so the practical gap is small. (c) is not solved by any option: collections stay with `ansible-galaxy` and `requirements.yaml`.

### Gaps
- None of the options was built or run. Every behaviour above is from docs, source or inference, so "works" is unverified for all rows.
