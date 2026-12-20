# Collections, roles and ansible-core: compatibility and pinning on the control node

Scope: ansible-core 2.21 (latest tag `v2.21.5`, 2026-10-05) on an Apple Silicon Mac, with
`ansible/requirements.txt` (`ansible-core ~= 2.21.0`), `ansible/requirements.yaml` (11 collections in
major-version ranges, 7 unversioned roles, one of them from git) and `ansible/mise.toml` (`bootstrap`,
`upgrade`). `ansible/ansible.cfg` sets no `collections_path` or `roles_path`. Researched 2026-10-16.

Labels: **[doc]** is ansible-documentation at `stable-2.21` (or the release named), or the changelog at a tag.
**[source]** is code at a tag, or registry metadata (Galaxy API, PyPI JSON). **[community]** is a
dated third-party post or issue. **[inference]** follows from the cited items and was not observed.
Nothing was run on the Mac. No `ansible` or `ansible-galaxy` command was executed, so every claim
about runtime behaviour comes from reading source, not from a run.

Case set used throughout (from the three repo files):

- Collections (11): ansible.posix `>=2.2.2,<3.0.0`, ansible.windows `>=3.7.0,<4.0.0`, artis3n.tailscale
  `>=1.2.1,<2.0.0`, community.crypto `>=3.3.0,<4.0.0`, community.docker `>=5.2.2,<6.0.0`,
  community.general `>=13.3.0,<14.0.0`, community.library_inventory_filtering_v1 `>=1.1.5,<2.0.0`,
  community.proxmox `>=2.0.0,<3.0.0`, community.windows `>=3.3.0,<4.0.0`, gluster.gluster
  `>=1.0.2,<2.0.0`, prometheus.prometheus `>=0.30.1,<0.31.0`.
- Roles (7): geerlingguy.docker, .nfs, .ntp, .postfix, .security, ironicbadger.snapraid (all Galaxy,
  no version), oefenweb.locales (`src: git@github.com:Oefenweb/ansible-locales.git`, `scm: git`, no version).
- Commands: `bootstrap` = `ansible-galaxy install -r requirements.yaml`; `upgrade` =
  `ansible-galaxy collection install -r requirements.yaml --upgrade` plus
  `ansible-galaxy role install --role-file requirements.yaml --force`.

---

## ansible-core 2.21: lifecycle, Python support, Python 3.15, and what comes next

### Takeaway
ansible-core 2.21 went GA on 2026-05-18 and reaches EOL in Nov 2027. It supports Python 3.12–3.14 on the
controller and Python 3.9–3.14 on targets. **It does not support Python 3.15, and the source says it fails at
import under 3.15.** The fix is only in 2.22, which ships 2026-11-02 with controller Python 3.13–3.15.
Nothing in the package metadata stops pip from installing 2.21 into a 3.15 venv.

### Cited Findings
- [doc] Support matrix row for 2.21: "GA: May 2026 | Critical: Nov 2026 | Security: May 2027", End Of
  Life "Nov 2027", Control Node Python "Python 3.12 - 3.14", Target "Python 3.9 - 3.14 | PowerShell 5.1 - 7".
  For comparison, 2.20 also covers 3.12–3.14 on the controller and reaches EOL May 2027.
  — [release_and_maintenance.rst#L227-L242](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L227-L242)
- [doc] Policy: "Starting with ansible-core version 2.12, each release includes control node support for
  the three most recently released Python versions." Targets get "The 6 most recently released Python
  versions" and "The 7 most recently released Python versions every 6th ansible-core release (2.16, 2.22, etc.)".
  — [release_and_maintenance.rst#L138-L148](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L138-L148)
- [doc] Maintenance: the latest release gets "security and general bug fixes", then "security and critical
  bug fixes when the next ansible-core version is released, and **only** security fixes once the follow on to
  that version is released." Patch releases come every 4 weeks.
  — [release_and_maintenance.rst#L126](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L126),
  [#L428](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L428)
- [doc] Release dates: 2.21.0 "Release Date: 2026-05-18" and 2.21.5 "Release Date: 2026-10-05".
  — [CHANGELOG-v2.21.rst#L13](https://github.com/ansible/ansible/blob/v2.21.5/changelogs/CHANGELOG-v2.21.rst#L13),
  [#L122](https://github.com/ansible/ansible/blob/v2.21.5/changelogs/CHANGELOG-v2.21.rst#L122)
- [doc] The 2.21 porting guide has no Python-version item. Its one engine change is that `utils.encrypt` and
  the `password_hash` filter moved from passlib (deprecated) to libcrypt/libxcrypt, producing "compatible
  password hashes, but they will not be exactly the same".
  — [porting_guide_core_2.21.rst#L41](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/porting_guides/porting_guide_core_2.21.rst#L41),
  [#L96](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/porting_guides/porting_guide_core_2.21.rst#L96)
- [source] Install metadata does not cap Python. The package has `requires-python = ">=3.12"` with classifiers
  for 3.12, 3.13 and 3.14. The CLI checks only a floor: `_PY_MIN = (3, 12)` / `if sys.version_info < _PY_MIN:
  raise SystemExit(...)`. Neither pip nor uv will refuse ansible-core 2.21.5 on Python 3.15.
  — [pyproject.toml#L6-L30](https://github.com/ansible/ansible/blob/v2.21.5/pyproject.toml#L6-L30),
  [lib/ansible/cli/__init__.py#L26-L32](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/__init__.py#L26-L32)
- [source] **Startup failure on 3.15:**
  - `ansible/module_utils/compat/typing.py` runs `_dataclass_annotation_patch.DataclassesIsTypePatch.patch()`
    at import time.
    — [compat/typing.py#L23-L25](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/module_utils/compat/typing.py#L23-L25)
  - The patch targets `dataclasses._is_type`, and `patch()` first calls `is_patched()`, which calls
    `getattr(cls.target_container, cls.target_attribute)` with no default.
    — [_dataclass_annotation_patch.py#L19-L20](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/module_utils/_internal/_patches/_dataclass_annotation_patch.py#L19-L20),
    [_patches/__init__.py#L43-L50](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/module_utils/_internal/_patches/__init__.py#L43-L50)
  - `_is_type` "was removed in CPython 3.15.0b1 (python/cpython#140541)".
    — [ansible/ansible#87083 description](https://github.com/ansible/ansible/pull/87083)
- [source] The fix is ansible/ansible#86976, "Defer patch target attribute failure until verified needed". Its
  description says it "Fixes startup failure under Python 3.15.0b1 on dataclass ClassVar annotation patch". It
  was merged to `devel` on 2026-05-15.
  - `v2.22.0rc1` has `getattr(cls.target_container, cls.target_attribute, ...)`. `stable-2.21` still has the
    form without a default, and the last commit touching that file on `stable-2.21` is 2025-04-14. **So no
    backport.**
  - — [PR #86976](https://github.com/ansible/ansible/pull/86976),
    [stable-2.21 history of _patches/__init__.py](https://github.com/ansible/ansible/commits/stable-2.21/lib/ansible/module_utils/_internal/_patches/__init__.py)
- [community] On 2026-06-08 core maintainer sivel wrote: "This has been fixed in
  https://github.com/ansible/ansible/pull/86976 and will be included in the 2.22 release". The report was
  ansible-core 2.20.6 failing `gather_facts` against a **target** running Python 3.15 (Fedora rawhide), so the
  break also hits targets, not only the controller. Fedora backported the patch into its own rawhide package
  (`fix-compatibility-with-python-315.patch`).
  — [ansible/ansible#87081](https://github.com/ansible/ansible/issues/87081)
- [doc] Python 3.15.0 final was scheduled for "Friday, 2026-10-09".
  — [PEP 790](https://github.com/python/peps/blob/main/peps/pep-0790.rst)
  ansible-core 2.22.0rc1 (2026-10-13) notes that ansible-test containers now "include Python 3.15.0".
  — [CHANGELOG-v2.22.rst#L20](https://github.com/ansible/ansible/blob/v2.22.0rc1/changelogs/CHANGELOG-v2.22.rst#L20)
- [doc] Next version, ansible-core 2.22:
  - Support matrix: "GA: Nov 2026 | Critical: May 2027 | Security: Nov 2027", EOL "May 2028", Control Node
    "Python 3.13 - 3.15", Target "Python 3.9 - 3.15 | PowerShell 5.1 - 7".
    — [stable-2.22 release_and_maintenance.rst#L227-L234](https://github.com/ansible/ansible-documentation/blob/stable-2.22/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L227-L234)
  - Roadmap: "2026-11-02 Release". Planned work includes "Add Python 3.15 support" and "Drop Python 3.12 for
    controller".
    — [ROADMAP_2_22.rst#L40-L53](https://github.com/ansible/ansible-documentation/blob/stable-2.22/docs/docsite/rst/roadmap/ROADMAP_2_22.rst#L40-L53)
  - The 2.22.0b1 changelog says "ansible - Add support for Python 3.15." and "ansible - Drop support for
    Python 3.12 on the controller."
    — [CHANGELOG-v2.22.rst#L69-L70](https://github.com/ansible/ansible/blob/v2.22.0rc1/changelogs/CHANGELOG-v2.22.rst#L69-L70)
  - The source floor moves to `requires-python = ">=3.13"` and `_PY_MIN = (3, 13)`.
    — [v2.22.0rc1 pyproject.toml#L6](https://github.com/ansible/ansible/blob/v2.22.0rc1/pyproject.toml#L6)
- [doc] 2.21 stays maintained. A security fix for `ansible-galaxy collection install` that validates
  `FILES.json` paths (CVE-2026-89091) is in 2.22.0rc1. It was backported to `stable-2.21` on 2026-10-14
  (commit `74dbbd01`, #87667) but is not in any 2.21 release yet; 2.21.5 predates it.
  — [CHANGELOG-v2.22.rst#L26](https://github.com/ansible/ansible/blob/v2.22.0rc1/changelogs/CHANGELOG-v2.22.rst#L26),
  [stable-2.21 commits](https://github.com/ansible/ansible/commits/stable-2.21)

### Inferences
- [inference] The 3.14 → 3.15 move under `ansible/.venv` gives ansible-core 2.21.5 an unsupported
  interpreter, and per the source above it gives an `AttributeError` at import. `pip install -r
  requirements.txt` still succeeds, because `requires-python` has no ceiling. So the break appears when you run
  `ansible*`, not when you install it. This was not run.
- [inference] Python, ansible-core and prometheus.prometheus are coupled in a chain:
  - Python 3.15 needs ansible-core ≥ 2.22.
  - ansible-core 2.22 needs a prometheus.prometheus release whose `requires_ansible` covers 2.22, and that
    release will not exist before 2.22 ships.
  - So until then the venv has to stay on Python 3.12–3.14.
  - Python 3.13 and 3.14 are the only versions in both 2.21's range (3.12–3.14) and 2.22's range (3.13–3.15).
    Holding Python at 3.14 lets the core bump happen independently of the Python bump.
- [inference] Targets: under 2.21, any managed host whose Python becomes 3.15 fails module execution through
  the same patch (#87081). The repo has Arch hosts (`community.general.pacman` call sites), and a rolling
  distro's Python 3.15 upgrade lands in that path.

### Gaps
- No ansible-core maintainer statement says whether the 3.15 fix will be backported to 2.21 or 2.20. The only
  evidence is the absence of a backport commit on `stable-2.21` as of 2026-10-16.
- The import failure was established by reading source. It was not reproduced.
- Not checked: whether 2.21's switch from passlib to libcrypt/libxcrypt for `password_hash` behaves the same
  on macOS libc, and whether `passlib ~= 1.0` in `requirements.txt` is still consulted by 2.21.

---

## Default collection and role paths, sharing across projects, and what install does with existing versions

### Takeaway
With nothing set in `ansible.cfg`, collections install to `~/.ansible/collections/ansible_collections` and
roles to `~/.ansible/roles`. Both are per-user, shared by every project, and live outside the venv. The
install path ignores Python entirely.

`ansible-galaxy collection install -r` without flags never changes a collection that is already installed and
satisfies the range. `--upgrade` moves each one to the newest in-range version. `--force` reinstalls. For
roles, the absence of `--force` means "never change".

### Cited Findings
- [doc]/[source] `ANSIBLE_HOME` defaults to `~/.ansible`. `COLLECTIONS_PATHS` defaults to
  `'{{ ANSIBLE_HOME ~ "/collections:/usr/share/ansible/collections" }}'`. Its only ini key is
  `collections_path` and its only env var is `ANSIBLE_COLLECTIONS_PATH`.
  `DEFAULT_ROLES_PATH` defaults to `'{{ ANSIBLE_HOME ~ "/roles:/usr/share/ansible/roles:/etc/ansible/roles" }}'`.
  `COLLECTIONS_SCAN_SYS_PATH` defaults to `true`. The config reference page is generated from `base.yml`.
  — [base.yml#L95](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/config/base.yml#L95),
  [#L278-L303](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/config/base.yml#L278-L303),
  [#L1088-L1097](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/config/base.yml#L1088-L1097)
- [doc] "By default, Ansible installs the collection in `~/.ansible/collections` under the
  `ansible_collections` directory." Without `-p`, it installs "to the first path defined in COLLECTIONS_PATHS".
  — [collections_installing.rst#L20-L22](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_installing.rst#L20-L22),
  [#L72-L74](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_installing.rst#L72-L74)
- [doc] Roles download "to the first writable directory in the default list of paths
  `~/.ansible/roles:/usr/share/ansible/roles:/etc/ansible/roles`". Override with `ANSIBLE_ROLES_PATH`,
  `--roles-path`, or `roles_path` in `ansible.cfg`.
  — [galaxy/user_guide.rst#L131-L137](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/galaxy/user_guide.rst#L131-L137)
- [doc] Role search order: "in collections", then "a directory called `roles/`, relative to the playbook file",
  then the configured `roles_path`, then "the directory where the playbook file is located".
  — [playbooks_reuse_roles.rst#L101-L106](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/playbook_guide/playbooks_reuse_roles.rst#L101-L106)
- [doc] "You can only have one version of a collection installed at a time."
  — [installing_older_collection.txt#L2](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/shared_snippets/installing_older_collection.txt#L2)
- [source] Collection search order:
  - Playbook-adjacent `<playbook_dir>/collections` comes first, then configured `COLLECTIONS_PATHS`, then
    `sys.path` (site-packages) when `COLLECTIONS_SCAN_SYS_PATH` is true: `paths = self._n_playbook_paths +
    self._n_configured_paths`, and `if scan_sys_paths: paths.extend(sys.path)`.
    — [_collection_finder.py#L199-L200](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/utils/collection_loader/_collection_finder.py#L199-L200),
    [#L276-L280](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/utils/collection_loader/_collection_finder.py#L276-L280),
    [#L291](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/utils/collection_loader/_collection_finder.py#L291)
  - So a copy in `~/.ansible/collections` beats the same collection inside the venv's site-packages.
- [doc] Since 2.16: "`ansible-galaxy` now considers all collection paths when identifying which collection
  requirements are already installed... The install path will remain the only one potentially modified."
  In the same release, the plural `collections_paths` ini key and `ANSIBLE_COLLECTIONS_PATHS` env var were
  deprecated. They are absent from 2.21's `base.yml`, which lists only the singular forms.
  — [CHANGELOG-v2.16.rst#L563-L564, #L634](https://github.com/ansible/ansible/blob/stable-2.16/changelogs/CHANGELOG-v2.16.rst#L563-L564)
- [source] `collection install` without flags:
  - It drops every requirement already satisfied by an installed copy (`if req.fqcn == exs.fqcn and
    meets_requirements(exs.ver, req.ver)`).
  - If nothing is left and `--upgrade` was not given, it prints "Nothing to do. All requested collections are
    already installed. If you want to reinstall them, consider using `--force`." and returns.
  - During resolution, installed candidates are preferred over newer Galaxy versions ("Prefer pre-installed
    candidates over newer versions available from Galaxy").
  - — [galaxy/collection/__init__.py#L686-L700](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/collection/__init__.py#L686-L700),
    [providers.py#L170-L176](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/dependency_resolution/providers.py#L170-L176)
- [source] `--upgrade` ("Upgrade installed collection artifacts. This will also update dependencies unless
  --no-deps is provided"):
  - The pre-installed candidate is kept only if no newer version also satisfies the requirements. So it moves
    to the newest version inside the range and stops at the range's ceiling.
  - `--force` ("Force overwriting an existing role or collection") re-resolves and reinstalls even when the
    requirement is satisfied. `--force-with-deps` also discards installed dependencies as preferences.
  - — [galaxy.py#L253-L254](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/galaxy.py#L253-L254),
    [#L519-L539](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/galaxy.py#L519-L539),
    [providers.py#L367-L379](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/dependency_resolution/providers.py#L367-L379),
    [collection/__init__.py#L704-L714](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/collection/__init__.py#L704-L714)
- [source] Roles: if a role is installed and the requested version differs from the recorded one, and there is
  no `--force`, galaxy warns "- %s (%s) is already installed - use --force to change version to %s" and
  skips it. With `--force` it prints "changing role ... from ... to ...", removes the role and reinstalls.
  — [galaxy.py#L1478-L1491](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/galaxy.py#L1478-L1491)
- [source] What an unversioned Galaxy role resolves to:
  - The highest Galaxy-imported tag by `LooseVersion` sort.
  - If there are no tags, the repo's `github_branch`, else `master`.
  - The resolved version is written to `meta/.galaxy_install_info` (`version`, `install_date`).
  - — [role.py#L176-L186](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/role.py#L176-L186),
    [#L264-L289](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/role.py#L264-L289)
- [doc] An SCM role with no `version` "Defaults to the branch set as a default in the repository, otherwise
  defaults to the *master*." That is the case for `oefenweb.locales`.
  — [galaxy/user_guide.rst#L197-L198](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/galaxy/user_guide.rst#L197-L198)

### Inferences
- [inference] What the two mise tasks do on this Mac:
  - **`bootstrap`** (no flags) on a machine that already has content changes nothing for any of the 11
    collections still inside their ranges. It also changes nothing for the 7 roles: the Galaxy roles hit the
    "already installed - use --force" warning, and the git role is skipped as already installed.
  - **`upgrade`** moves collections to the newest in-range version and reinstalls every role at whatever is
    latest that day.
  - **Fresh machine:** `bootstrap` installs newest-in-range collections and latest roles.
  - Net effect: two machines, or one machine before and after a wipe, carry different versions, and nothing
    records which.
- [inference] Sharing and the venv:
  - `~/.ansible/collections` and `~/.ansible/roles` are shared with every other project run as this user that
    does not set its own paths. Any `ansible-galaxy` run elsewhere can replace a collection version this repo
    uses.
  - Recreating `ansible/.venv` for Python 3.15 leaves both directories untouched. They are plain files with no
    tie to an interpreter.
- [inference] Because galaxy treats copies on *any* configured path or `sys.path` as installed (2.16 change),
  a project-local `collections_path` that also lists `~/.ansible/collections` will see the old global copies
  as satisfying the requirements and install nothing locally.

### Gaps
- The rendered 2.21 config page (`docs.ansible.com/ansible-core/2.21/reference_appendices/config.html`) was
  not fetched; it redirects. `base.yml` at the tag, which generates that page, was used instead.

---

## Requirements file format in 2.21, and "no range support for roles"

### Takeaway
Collections accept comma-joined range specifiers (`* != == >= > <= <`, no `~=`), a `source` server, a `type`
(`galaxy`/`git`/`url`/`file`/`dir`/`subdirs`) and `signatures`. For `type: git`, `version` is a branch, tag or
commit. Roles accept `src`/`scm`/`version`/`name`, where `version` is one exact tag, commit hash or branch.
**The claim "no range support for roles" is confirmed by the docs.**

### Cited Findings
- [doc] Collection range identifiers: `*` (default), `!=`, `==`, `>=`, `>`, `<=`, `<`, comma-separated. "Ansible
  will always install the most recent version that meets the range identifiers you specify." Pre-releases are
  ignored "unless" you use `==`.
  — [installing_older_collection.txt#L8-L25](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/shared_snippets/installing_older_collection.txt#L8-L25)
- [doc] Collection entry keys: `name`, `version`, `signatures`, `source`, `type`. "The `type` key can be set to
  `file`, `galaxy`, `git`, `url`, `dir`, or `subdirs`." "When you install a collection with `type: git`, the
  `version` key can refer to a branch or to a git commit-ish object (commit or tag)."
  — [installing_multiple_collections.txt#L16-L49](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/shared_snippets/installing_multiple_collections.txt#L16-L49)
- [doc] Roles in the same file: `version: "1.9.6" # note that ranges are not supported for roles`.
  — [installing_multiple_collections.txt#L59](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/shared_snippets/installing_multiple_collections.txt#L59),
  [galaxy/user_guide.rst#L265](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/galaxy/user_guide.rst#L265)
- [doc] Role attributes: `src`, `scm` ("only *git* or *hg*"), `version` ("Provide a release tag value, commit
  hash, or branch name"), `name`. Galaxy imports "any Git tags matching the Semantic Version format as
  versions". A commit can be pinned via a git URL (`git+https://...,<sha>`).
  — [galaxy/user_guide.rst#L150-L201](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/galaxy/user_guide.rst#L150-L201)
- [source] For a Galaxy (non-SCM) role, a `version` that is not one of Galaxy's imported versions fails: "the
  specified version (%s) of %s was not found in the list of available versions". So for Galaxy roles,
  "version" means an imported tag.
  — [role.py#L285-L289](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/role.py#L285-L289)
- [doc] Constraint: "Installing both roles and collections from the same requirements file will not work when
  specifying a custom collection or role install path. In this scenario the collections will be skipped". This
  applies to `-p` on the CLI; paths set in `ansible.cfg` are the documented alternative.
  — [installing_multiple_collections.txt#L76-L77](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/shared_snippets/installing_multiple_collections.txt#L76-L77)
- [doc] Security context for git-sourced roles: 2.21.1 fixed CVE-2026-11332, where "a malicious role author
  could inject arbitrary git configuration in role dependencies".
  — [CHANGELOG-v2.21.rst#L101](https://github.com/ansible/ansible/blob/v2.21.5/changelogs/CHANGELOG-v2.21.rst#L101)

### Inferences
- [inference] The repo comments check out on two counts. The `requirements.yaml` claim "ansible-galaxy
  supports only == != > >= < <= * ... there is no `~=`" matches the doc list. "a version must be an exact tag"
  is right for the six Galaxy roles. For `oefenweb.locales`, which is SCM-sourced, `version` can also be a
  commit SHA. That is the one role here that can be frozen to an immutable ref rather than a re-pointable tag.

### Gaps
- Not checked: whether any of the 7 roles publishes an `N.x` branch. The repo comment says none do.

---

## Locking: what ansible-galaxy offers, and the patterns people use instead

### Takeaway
**ansible-galaxy has no lockfile or freeze command in 2.21.** The Galaxy lockfile request, open since 2016,
was closed "not planned" in May 2026. The building blocks that exist:
- `collection list --format yaml|json`, which gives installed versions but not in requirements format.
- `collection verify`, which checks installed files against server checksums.
- `collection download`, which writes tarballs plus a `requirements.yml` for offline install.

What people do instead: commit exact `==` pins (Renovate can bump them; Dependabot cannot), generate a lock
from `collection list`, install to a project-local gitignored path, vendor into a playbook-adjacent
`collections/` directory, use an Execution Environment image, or mirror through a private Galaxy.

### Cited Findings
- [community] ansible/galaxy#1358 (migrated from galaxy-issues#165, filed by geerlingguy 2016-06-24): "It
  would be helpful if Ansible Galaxy supported a 'lock' file... `ansible-galaxy install -r requirements.yml`
  ... could create a `requirements.lock` file". Closed 2026-05-12 with `state_reason=not_planned`. A 2023
  comment still asks "Is there any progress on enabling lock files?"
  — [ansible/galaxy#1358](https://github.com/ansible/galaxy/issues/1358),
  [galaxy-issues#165](https://github.com/ansible/galaxy-issues/issues/165)
- [source] The 2.21 CLI has no `--lock`, `freeze` or lockfile option. `collection list` takes `--format`
  with choices `('human', 'yaml', 'json')`. The yaml/json shape is `{<collection_path>: {<fqcn>: {'version':
  <ver>}}}`, which is not the requirements-file schema.
  — [galaxy.py#L389-L390](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/galaxy.py#L389-L390),
  [#L1676-L1678](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/galaxy.py#L1676-L1678)
- [community] A blog post claims a `ansible-galaxy collection install ... --lock` flag that writes
  `requirements.yml.lock`. **This is refuted by the 2.21 source above**; there is no such option.
  — [thecodeforge.io](https://thecodeforge.io/devops/ansible-galaxy-collections/)
- [doc] `role list` shows name and version only. It has no machine format.
  — [galaxy/user_guide.rst#L388-L397](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/galaxy/user_guide.rst#L388-L397)
- [doc] `collection verify`:
  - It checks "that the content of the installed collection matches the content of the collection on the
    server". Without a version it verifies "against the latest version available on the server", so a
    non-latest install needs `name:version`.
  - It accepts `-r requirements.yml`, but "Dependencies listed in requirements.yml are not included".
  - "Verifying against tar.gz files is not supported."
  - With `--offline`, signatures saved at install time are used.
  - — [collections_verifying.rst#L9-L48](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_verifying.rst#L9-L48),
    [#L76-L80](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_verifying.rst#L76-L80)
- [doc] `collection download` "downloads the collections specified and their dependencies to the specified
  folder and creates a `requirements.yml` file which can be used to install those collections on a host
  without access to a Galaxy server" (default `./collections`).
  — [collections_downloading.rst#L6-L13](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_downloading.rst#L6-L13)
- [doc] Playbook-adjacent collections, the documented project-local pattern: install "locally next to your
  playbooks... under a `collections/ansible_collections/` directory structure". Stated benefits:
  - "Ensuring that all users of the project use the same collection version"
  - "Managing collections locally lets you version them along with your playbooks"
  - "isolates them from global installations"
  - — [collections_installing.rst#L174-L196](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_installing.rst#L174-L196)
- [source] `ansible-playbook` registers each playbook's directory, and the finder adds `<dir>/collections`
  ahead of `COLLECTIONS_PATHS`.
  — [cli/playbook.py#L126-L128](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/playbook.py#L126-L128),
  [_collection_finder.py#L283-L291](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/utils/collection_loader/_collection_finder.py#L283-L291)
- [source] Installing outside the configured paths prints a warning: "The specified collections path '%s' is
  not part of the configured Ansible collections paths... will not be picked up in an Ansible run, unless
  within a playbook-adjacent collections directory." This is controlled by `GALAXY_COLLECTIONS_PATH_WARNING`,
  default true.
  — [galaxy.py#L1427-L1443](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/cli/galaxy.py#L1427-L1443)
- [source] **Renovate** (release 44.165.1), `ansible-galaxy` manager:
  - Default file pattern `/(^|/)(galaxy|requirements)(\.ansible)?\.ya?ml$/`, which matches
    `ansible/requirements.yaml`.
  - Datasources: `galaxy-collection` (Galaxy v3 API, `defaultVersioning = pep440`), `galaxy` for roles (v1
    API `api/v1/roles/`, pep440), `git-tags` and `github-tags`.
  - **A role or collection with no `version` is skipped with `skipReason = 'unspecified-version'`.** Private
    hubs are supported via `source:` or `registryUrls`.
  - — [manager/ansible-galaxy/index.ts#L13](https://github.com/renovatebot/renovate/blob/44.165.1/lib/modules/manager/ansible-galaxy/index.ts#L13),
    [roles.ts#L48-L51](https://github.com/renovatebot/renovate/blob/44.165.1/lib/modules/manager/ansible-galaxy/roles.ts#L48-L51),
    [collections.ts#L132-L133](https://github.com/renovatebot/renovate/blob/44.165.1/lib/modules/manager/ansible-galaxy/collections.ts#L132-L133),
    [datasource/galaxy-collection/index.ts#L37](https://github.com/renovatebot/renovate/blob/44.165.1/lib/modules/datasource/galaxy-collection/index.ts#L37),
    [datasource/galaxy/index.ts#L24-L41](https://github.com/renovatebot/renovate/blob/44.165.1/lib/modules/datasource/galaxy/index.ts#L24-L41),
    [datasource/galaxy-collection/readme.md](https://github.com/renovatebot/renovate/blob/44.165.1/lib/modules/datasource/galaxy-collection/readme.md)
- [doc] **Dependabot**'s supported package-manager table has no Ansible or Galaxy entry (0 matches for
  "ansible" or "galaxy").
  — [github/docs supported-package-managers.md](https://github.com/github/docs/blob/main/data/reusables/dependabot/supported-package-managers.md)
  [community] "Dependabot does not support Ansible collections" (2026-10-02).
  — [karldreher/ansible-playbooks#119](https://github.com/karldreher/ansible-playbooks/issues/119)
- [community] Jeff Geerling, "Ansible best practices: using project-local collections and roles" (2020-03-02):
  - Recommends `collections_paths = ./` and `roles_path = ./roles` in the project `ansible.cfg`, and says "you
    can commit the roles and collections to your project code repository" so coworkers and CI get the same
    revisions and runs work offline.
  - The plural `collections_paths` key it uses no longer exists in 2.21 (see the paths section).
  - — [jeffgeerling.com](https://www.jeffgeerling.com/blog/2020/ansible-best-practices-using-project-local-collections-and-roles/)
- [doc] A curated, tested exact-pin set exists:
  - ansible-build-data publishes `14/galaxy-requirements.yaml` ("Collections included in Ansible 14.5.0",
    every entry `version: X.Y.Z`, `source: https://galaxy.ansible.com`).
  - `ansible-14.5.0.deps` records `_ansible_core_version: 2.21.5` and each collection's exact version.
  - — [ansible-build-data/14/galaxy-requirements.yaml](https://github.com/ansible-community/ansible-build-data/blob/main/14/galaxy-requirements.yaml),
    [ansible-14.5.0.deps](https://github.com/ansible-community/ansible-build-data/blob/main/14/ansible-14.5.0.deps)
- [source] Transitive closure of the case set, from Galaxy metadata:
  - prometheus.prometheus 0.30.2 → community.general `>=1.0.0`
  - artis3n.tailscale 1.2.1 → community.general `>=10.3.0`
  - community.general 13.5.0 and community.docker 5.4.0 → community.library_inventory_filtering_v1 `>=1.0.0`
  - community.windows 3.3.0 → ansible.windows `>=3.0.0,<4.0.0`
  - The rest have none.
  - Every dependency is already a direct entry in `requirements.yaml`.
  — [Galaxy API, collection versions](https://galaxy.ansible.com/api/v3/plugin/ansible/content/published/collections/index/prometheus/prometheus/versions/0.30.2/)

### Inferences
[inference] **What each pattern changes for this repo.**

Failure modes:
- (a) collection vs ansible-core compatibility drift
- (b) collections differing between installs or machines
- (c) roles tracking latest
- (d) interaction with the Python environment choice

| pattern | (a) core/collection drift | (b) differs across installs/machines | (c) roles track latest | (d) Python env (venv / uv project / EE) |
|---|---|---|---|---|
| **Today:** ranges, roles unversioned, global `~/.ansible` | Core is held at 2.21.x by `requirements.txt`. prometheus `<0.31.0` with its `<=2.21.99` cap is fine until core moves | Yes. Newest-in-range on the day of install; `bootstrap` never updates; nothing records versions | Yes. `upgrade --force` takes whatever is latest; nothing records it except `meta/.galaxy_install_info` | Collections and roles survive any venv rebuild (outside the venv), and are shared with every other project |
| **Exact `==` pins** for all 11 collections, exact tags for the 6 Galaxy roles, a commit SHA for oefenweb.locales | A core bump with a pin whose `requires_ansible` excludes it becomes a resolution **error** on fresh installs and with `--upgrade`. Existing machines still take the "Nothing to do" path, and runtime only warns | Fixed for all 11 (the full dependency closure is listed). Machines converge once they run with `--force`, because `bootstrap` alone leaves different pre-existing versions in place | Fixed. Galaxy tags can be re-pointed by the author; the SHA is immutable | Unchanged. Still global and shared unless combined with a project path |
| **Exact pins + Renovate** | Renovate proposes bumps by version only. It does not read `requires_ansible`, so a prometheus 0.31 PR would not show that it needs core 2.22 (the Galaxy API exposes it, but nothing in Renovate's manager uses it) | Same as exact pins, with update PRs | Covered only once roles carry versions (unversioned ones are skipped) | Runs on GitHub, not on the Mac. Needs the public GitHub repo (or a Forgejo-hosted runner) |
| **Ranges in `requirements.yaml` + a generated `requirements.lock.yaml`** from `collection list --format yaml` and `meta/.galaxy_install_info` | Same as exact pins for the lock. The range file stays the human edit | Fixed, if `bootstrap` installs from the lock with `--force` | Fixed: role versions captured from install info | A committed script (repo rule). Output needs reshaping (path → fqcn → version) |
| **Project-local gitignored paths** in `ansible/ansible.cfg` (collections only on a repo path, roles on a dedicated dir *listed first*, not `ansible/roles` which holds the repo's own roles) | No change by itself | Isolates this repo from other projects' galaxy runs. Machines still differ unless combined with pins or a lock | No change by itself | Ties content to the checkout like `.venv`. `rm -rf` of that dir plus `bootstrap` is a clean reinstall. Paths must not also list `~/.ansible/collections`, or old global copies satisfy requirements (2.16 change) |
| **Vendored** `ansible/collections/ansible_collections` (committed) | Version changes become git diffs | Fixed: what is committed is what runs. Playbook-adjacent outranks `COLLECTIONS_PATHS` | Roles would need the same treatment (committed `roles_path`) | No install step at all. Public repo carries third-party code and large diffs (community.general) |
| **`ansible` umbrella** instead of core + galaxy | `ansible 14.x` requires `ansible-core~=2.21.5`, so umbrella and core move together by construction | 8 of 11 collections fixed per umbrella version. prometheus, gluster and tailscale still come from galaxy, and galaxy copies beat site-packages copies | No change | Collections become Python packages: a uv project with `uv.lock` would lock them universally. Ansible 14 is EOL once 15 ships (Nov 2026); 15 requires Python ≥ 3.13 and core 2.22 |
| **Execution Environment** (ansible-builder: `ansible_core: package_pip: ansible-core==X`, `galaxy: requirements.yml`, `python:`) | Image build fails if the resolver cannot satisfy `requires_ansible`, so the break shows at build time | Fixed per image tag | Fixed per image tag | Removes mise Python from the run path entirely. Adds a container runtime and ansible-navigator to every run on the Mac (vault script, ssh agent, inventory mounts not researched) |
| **Private Galaxy / Automation Hub mirror** | No change unless the mirror carries only approved versions | Fixed only if the mirror is curated | Roles are not served by galaxy_ng collections sync (not researched) | No change |

- [inference] Only two patterns make (b) true without discipline: vendoring, or a lock installed with
  `--force`. Exact pins alone still leave old installs in place on machines that only run `bootstrap`,
  because of the "Nothing to do" path.

### Gaps
- No forum.ansible.com thread was found in which maintainers recommend one locking pattern. The searches
  returned blogs and issue trackers only.
- Not verified: whether galaxy_ng/Pulp mirrors serve standalone roles to `ansible-galaxy role install`.
- Not researched: how Renovate's pep440 `rangeStrategy` default would rewrite the existing
  `>=X,<Y` ranges.

---

## requires_ansible in 2.21: install-time exclusion and runtime behaviour

### Takeaway
Since 2.21.0, ansible-galaxy treats a collection's `requires_ansible` as a resolver constraint against the
running core, so incompatible versions are never candidates. Depending on state, that means:
- **Silent:** an older compatible version within the range is picked.
- **Loud:** a resolution error aborts the install when no in-range version is compatible.
- **Not checked at all:** a collection that is already installed in a non-`--upgrade` run.

At runtime, a mismatching collection produces a **warning** by default, not an error.

### Cited Findings
- [doc] 2.21.0 Major Changes: "`ansible-galaxy install` and `ansible-galaxy collection install|download` -
  collections that declare a `requires_ansible` version that is not compatible with the running ansible-core
  version are now excluded from installation and download by default. In previous versions, ansible-galaxy
  would install such collections even if doing so resulted in an error at load time. To restore the previous
  behavior, set `COLLECTIONS_ON_ANSIBLE_VERSION_MISMATCH` to `ignore`" (ansible/ansible#78539).
  — [CHANGELOG-v2.21.rst#L128](https://github.com/ansible/ansible/blob/v2.21.5/changelogs/CHANGELOG-v2.21.rst#L128)
- [source] Mechanism:
  - Each candidate yields an `AnsibleRequirement` built from its `requires_ansible`. For Galaxy candidates
    this comes from the server's version metadata, so no download is needed.
  - It is skipped when `COLLECTIONS_ON_ANSIBLE_VERSION_MISMATCH == "ignore"`, and a warning is printed if the
    metadata is missing.
  - `has_candidate` is set only if `_does_collection_support_ansible_version(self.ver, __version__)`.
    Otherwise `find_matches` returns `[]` and the resolver backtracks to other versions.
  - — [dataclasses.py#L676-L713](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/dependency_resolution/dataclasses.py#L676-L713),
    [providers.py#L216-L219](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/dependency_resolution/providers.py#L216-L219),
    [providers.py#L433-L435](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/dependency_resolution/providers.py#L433-L435)
- [source] When no version can satisfy it, the install fails with "Failed to resolve the requested
  dependencies map. Could not satisfy the following requirements:", then `* <coll> (direct request) requires
  ansible-core <spec>`, plus the hint "To disregard whether the collection supports the current version of
  ansible-core, configure COLLECTIONS_ON_ANSIBLE_VERSION_MISMATCH as \"ignore\"."
  — [galaxy/collection/__init__.py#L1840-L1897](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/collection/__init__.py#L1840-L1897)
- [source] The "already installed" short-circuit compares only the requirement's version range
  (`meets_requirements(exs.ver, req.ver)`), not `requires_ansible`. It happens before the resolver runs.
  — [galaxy/collection/__init__.py#L686-L700](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/collection/__init__.py#L686-L700)
- [source] Compatibility test: `SpecifierSet(requirement_string).contains(Version(ansible_version).base_version)`.
  An empty `requires_ansible` counts as compatible. At load time, a mismatch goes to
  `COLLECTIONS_ON_ANSIBLE_VERSION_MISMATCH`, which has choices from `basic_error` and default `warning`:
  - `warning` → `display.warning('Collection {0} does not support Ansible version {1}')`
  - `error` → raises `AnsibleCollectionUnsupportedVersionError`
  — [plugins/loader.py#L1690-L1716](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/plugins/loader.py#L1690-L1716),
  [base.yml#L304-L311](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/config/base.yml#L304-L311)
- [doc] `requires_ansible` is a PEP 440 specifier, but "Ansible deviates from PEP440 behavior by truncating
  prerelease segments", so 2.11.0b1 satisfies `>=2.11`. Community package collections "MUST define the minimum
  version of ansible-core" with `requires_ansible`.
  — [developing_collections_structure.rst#L233-L241](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/dev_guide/developing_collections_structure.rst#L233-L241),
  [collection_requirements.rst#L198](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/community/collection_contributors/collection_requirements.rst#L198)
- [source] Live `requires_ansible` for the case set, from the Galaxy API on 2026-10-16:
  - **prometheus.prometheus is the only capped collection:**
    - 0.30.2 (2026-10-07), 0.30.1 and 0.30.0 (2026-05-27): `>=2.14.0,<=2.21.99`
    - 0.29.2 (2026-05-07): `>=2.14.0,<=2.20.99`
  - The rest have floors only:
    - community.general 13.5.0, artis3n.tailscale 1.2.1: `>=2.18.0`
    - community.docker 5.4.0, community.crypto 3.5.0, community.proxmox 2.1.0: `>=2.17.0`
    - ansible.posix 2.2.2, ansible.windows 3.8.0, community.windows 3.3.0: `>=2.16.0`
    - gluster.gluster 1.0.2, community.library_inventory_filtering_v1 1.1.5: `>=2.9.10`
  — [Galaxy API: prometheus.prometheus versions](https://galaxy.ansible.com/api/v3/plugin/ansible/content/published/collections/index/prometheus/prometheus/versions/)
- [source] prometheus.prometheus raises its cap per core release, with variable lag. In
  `meta/runtime.yml` history: "minor: bump ansible support to v2.20.*" on 2026-03-28, about 5 months after
  2.20 GA (2025-11-03), and "feat: Add Ansible Core 2.21 support" on 2026-05-25, a week after 2.21 GA. Earlier
  bumps were also labelled "minor:" (v2.17.* 2024-09-07, v2.18.* 2025-02-19).
  — [prometheus-community/ansible commits to meta/runtime.yml](https://github.com/prometheus-community/ansible/commits/main/meta/runtime.yml)

### Inferences
- [inference] The `requirements.txt` comment ("ansible-galaxy *skips* collections whose requires_ansible does
  not match... so that break would be silent") is **partly right**:
  - **Existing machine, `bootstrap` after core moves to 2.22:** silent at install. prometheus 0.30.x stays,
    and every run prints a runtime warning.
  - **Fresh machine, or `upgrade`, with core 2.22 and `<0.31.0`:** a loud resolution error, because every
    0.30.x is capped at `<=2.21.99`. The error aborts the collection install step.
  - **Silent downgrade:** only when an older in-range version is compatible, which does not happen in this
    case set today.
- [inference] Because the cap bumps have shipped as minor (0.x) releases, the 2.22-compatible prometheus will
  most likely be 0.31.0. That is outside the current `<0.31.0` ceiling, so moving core to 2.22 means editing
  `requirements.txt` and the prometheus range in the same change. The cap could take a week or months to
  appear (2.21 took one week, 2.20 took about five months).
- [inference] Setting `COLLECTIONS_ON_ANSIBLE_VERSION_MISMATCH=error` in `ansible.cfg` would make the existing-
  machine case fail at runtime instead of warning. This is a structural check: the run refuses to proceed,
  with no reliance on anyone noticing a warning.

### Gaps
- No issue or forum report was found describing the 2.21 exclusion in practice (searched forum.ansible.com and
  GitHub).
- Not checked: whether `--ignore-errors` lets the remaining collections install when one collection's
  `requires_ansible` makes resolution impossible.

---

## The `ansible` community package vs ansible-core + requirements.yaml (Oct 2026)

### Takeaway
Ansible 14.x is current and built on ansible-core 2.21. **14.5.0 (2026-10-06) requires `ansible-core~=2.21.5`.**
Ansible 15 (core 2.22, Python ≥ 3.13) is in alpha and ships 2026-11-17 or 11-24. Only one major is maintained,
so 14 goes EOL then.

The umbrella pins core plus about 95 collections at tested versions in one pip line. But it covers only 8 of
this repo's 11 collections, and galaxy-installed copies override it. The docs present ansible-core +
hand-picked collections as the option for "users who want to install only the collections they need".

### Cited Findings
- [doc] Package table on stable-2.21: "15.0.0 In development (unreleased) 2.22", "14.x Current- Latest 2.21",
  "13.x EOL in Jun 2026 2.20". The community team "guarantees maintenance for only one major community package
  release at a time".
  — [release_and_maintenance.rst#L55](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L55),
  [#L81-L98](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L81-L98)
- [doc] Minor community releases accept only non-major collection updates: "all minor releases of Ansible 3.x
  ... must include a 2.x release of community.general ... and not 3.x.x".
  — [release_and_maintenance.rst#L68](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L68)
- [doc] "The `ansible-core` option is primarily for developers and users who want to install only the
  collections they need." The install guide also says: "you can substitute `ansible-core` if you prefer to
  start with the minimal package and separately install only the Ansible Collections you require."
  — [release_and_maintenance.rst#L19](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/reference_appendices/release_and_maintenance.rst#L19),
  [intro_installation.rst#L47-L54](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/installation_guide/intro_installation.rst#L47-L54)
- [doc] "If you install a collection manually as described in this paragraph, the collection will not be
  upgraded automatically when you upgrade the `ansible` package or `ansible-core`."
  — [collections_installing.rst#L6-L8](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/collections_guide/collections_installing.rst#L6-L8)
- [source] PyPI on 2026-10-16:
  - `ansible` latest is 14.5.0 (uploaded 2026-10-06), `requires_python >=3.12`, `requires_dist
    ['ansible-core~=2.21.5']`.
  - 15.0.0a1–a3 were uploaded 2026-09-22 → 2026-10-14.
  - 14.0.0 was 2026-06-02; 13.8.0 (2026-06-18) was the last 13.x.
  — [pypi.org/pypi/ansible/json](https://pypi.org/pypi/ansible/json)
- [doc] Ansible 15 schedule: core 2.22.0 on 2026-11-02, then "2026-11-17: Ansible-15.0.0rc2 when necessary,
  otherwise Ansible-15.0.0 release" (or 11-24). `ansible-15.0.0a3.deps` has `_ansible_core_version:
  2.22.0rc1` and `_python: >=3.13`.
  — [COLLECTIONS_15.rst#L30-L36](https://github.com/ansible/ansible-documentation/blob/stable-2.22/docs/docsite/rst/roadmap/COLLECTIONS_15.rst#L30-L36),
  [ansible-15.0.0a3.deps](https://github.com/ansible-community/ansible-build-data/blob/main/15/ansible-15.0.0a3.deps)
- [source] Overlap with the case set in `ansible-14.5.0.deps`: ansible.posix 2.2.2, ansible.windows 3.8.0,
  community.crypto 3.5.0, community.docker 5.4.0, community.general 13.5.0,
  community.library_inventory_filtering_v1 1.1.5, community.proxmox 2.0.0, community.windows 3.3.0.
  **Absent: prometheus.prometheus, gluster.gluster, artis3n.tailscale.**
  — [ansible-14.5.0.deps](https://github.com/ansible-community/ansible-build-data/blob/main/14/ansible-14.5.0.deps)
- [community] A 2026-09-18 failure report: three CI workflows installed Ansible three ways (`ansible-core==2.18.4`
  in one, the `ansible` bundle `14.2.0` in two), and only one installed `requirements.yml`. The drift workflow
  "can APPLY to r1 using an unpinned collection". The fix was to make the toolchain "a file each workflow
  reads". Closed 2026-09-27.
  — [Stellar-Index/StellarIndex#896](https://github.com/Stellar-Index/StellarIndex/issues/896)

### Inferences
- [inference] The `requirements.txt` header says the umbrella duplicated "7 of the collections" declared in
  `requirements.yaml`. Against 14.5.0 the overlap is 8, community.proxmox included; it may have been 7 when
  that line was written.
- [inference] Using the umbrella as a pinning strategy here would:
  - fix core plus 8 collections to one tested set per `ansible==14.x.y`;
  - still need galaxy for 3 collections;
  - reintroduce the galaxy-beats-site-packages shadowing that the repo moved away from;
  - force a core and Python-floor change at each umbrella major (15 → core 2.22, Python ≥ 3.13).
  
  As a source of exact pins, `ansible-build-data/14/galaxy-requirements.yaml` gives the same tested versions
  without installing the umbrella.

### Gaps
- No forum.ansible.com maintainer post was found that recommends the umbrella over core + requirements (or
  the reverse) for reproducibility. The docs are the only official signal.

---

## Collection Python dependencies

### Takeaway
Collections declare controller-side Python and system dependencies in `meta/execution-environment.yml`, or by
default in root `requirements.txt` and `bindep.txt`. **Only ansible-builder (EE builds) installs them.**
`ansible-galaxy collection install` does not. On a venv control node they go into `requirements.txt` by hand,
which is what this repo does for `proxmoxer`.

### Cited Findings
- [doc] Collection structure: "If your collection has requirements, you can specify them in the
  `execution-environment.yml` file in the `meta` directory. This ensures users do not need to add these
  requirements manually when building Execution Environments".
  — [developing_collections_structure.rst#L302-L307](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/dev_guide/developing_collections_structure.rst#L302-L307)
- [doc] Community collection rule: controller-side Python and system requirements "SHOULD be listed in
  corresponding files under the `meta` directory, specified in `meta/execution-environment.yml`". Entries
  "SHOULD NOT have a version cap or be fixed... Only `>=x.x.x` entries".
  — [collection_requirements.rst#L202-L212](https://github.com/ansible/ansible-documentation/blob/stable-2.21/docs/docsite/rst/community/collection_contributors/collection_requirements.rst#L202-L212)
- [doc] ansible-builder 3.2.0: "When Ansible Builder installs collections into an execution environment, it
  also installs their controller-side Python or system package dependencies." Without
  `meta/execution-environment.yml`, it expects "the `requirements.txt` file in the collection root directory"
  and `bindep.txt`. `ansible-builder introspect COLLECTION_PATH` lists them for locally installed collections
  (default path `~/.ansible/collections/`).
  — [ansible-builder 3.2.0 collection_metadata.rst#L6-L29](https://github.com/ansible/ansible-builder/blob/3.2.0/docs/collection_metadata.rst#L6-L29),
  [#L56-L69](https://github.com/ansible/ansible-builder/blob/3.2.0/docs/collection_metadata.rst#L56-L69)
- [doc] EE definition: `ansible_core: package_pip: ansible-core==2.14.4`, `galaxy: requirements.yml`, `python:
  [...]`, `system: bindep.txt`. `package_pip` "is passed directly to pip".
  — [ansible-builder 3.2.0 definition.rst#L54-L71](https://github.com/ansible/ansible-builder/blob/3.2.0/docs/definition.rst#L54-L71),
  [#L226-L236](https://github.com/ansible/ansible-builder/blob/3.2.0/docs/definition.rst#L226-L236)
- [community] Forum thread noting "python module dependencies are not installed by ansible-galaxy".
  — [forum.ansible.com/t/ansible-galaxy-dependency-install/43047](https://forum.ansible.com/t/ansible-galaxy-dependency-install/43047)
  (seen as a search summary only; the page was not fetched)
- [source] The 2.21 `install_collections` path has no pip invocation. It resolves, downloads and extracts
  collection artifacts only.
  — [galaxy/collection/__init__.py#L638-L760](https://github.com/ansible/ansible/blob/v2.21.5/lib/ansible/galaxy/collection/__init__.py#L638-L760)

### Inferences
- [inference] For this repo, `requirements.txt` already carries a hand-maintained collection Python dependency
  (`proxmoxer ~= 2.3` for community.proxmox, plus `jc`, `jmespath` and `dnspython` for community.general
  filters and lookups). A collection bump that adds a Python dependency is invisible until a task imports it.
  `ansible-builder introspect ~/.ansible/collections`, run as a check, would surface additions without
  adopting EEs. It is a read-only listing.
- [inference] In a uv project (from the earlier venv research), these Python dependencies get locked in
  `uv.lock`, but the collections that need them do not. The two lock domains stay separate unless collections
  come from the umbrella or an EE.

### Gaps
- `ansible-builder introspect` was not run against the 11 collections, so their declared Python dependencies
  are not enumerated here.

---

## Community practice and failure stories

### Takeaway
Practitioners converge on these points:
- Ansible has no lockfile, so the pin in `requirements.yml` is all you get.
- Ranges let machines drift; exact pins plus a bump tool (Renovate, or a script) are the reproducible option.
- Project-local install paths, committed or gitignored, isolate projects.

Recorded failures are drift between workflows or machines that install differently. No report was found of
the 2.21 `requires_ansible` exclusion biting in practice.

### Cited Findings
- [community] 2026-10-02, karldreher/ansible-playbooks#119:
  - "When `version` is omitted, `ansible-galaxy collection install -r requirements.yml` installs the latest
    release" if not installed. "If any copy is already installed, Galaxy treats the requirement as satisfied
    and does not upgrade it" without `--upgrade`.
  - "Ansible has no lockfile for collections, so the pin in `requirements.yml` is the only version control."
  - Proposes exact pins, a `uv run` PEP 723 script that reports and rewrites pins and checks them in CI, and
    optionally Renovate.
  - — [karldreher/ansible-playbooks#119](https://github.com/karldreher/ansible-playbooks/issues/119)
  - The "already installed" behaviour matches the 2.21 source cited in the paths section.
- [community] 2026-09-18, Stellar-Index#896: "a >=8.0.0 constraint allowed silent drift across runs of the
  same repo revision". The repo moved to exact versions. (Details in the umbrella section.)
  — [Stellar-Index/StellarIndex#896](https://github.com/Stellar-Index/StellarIndex/issues/896)
- [community] 2020-03-02, Jeff Geerling: project-local `collections_paths = ./` and `roles_path = ./roles`,
  committed to the repo, for same-revision installs across coworkers and CI and for offline runs.
  — [jeffgeerling.com](https://www.jeffgeerling.com/blog/2020/ansible-best-practices-using-project-local-collections-and-roles/)
- [community] 2026-02-21, OneUptime blog: generate your own lock file from `ansible-galaxy collection list`
  after installing to a temporary directory, and commit both the human-edited ranges file and the generated
  lock. This was seen only as a search-result summary; the page was not fetched.
  — [oneuptime.com](https://oneuptime.com/blog/post/2026-02-21-how-to-lock-collection-versions-in-ansible-galaxy/view)
- [community] The 2016 Galaxy lockfile request, by the author of 6 of this repo's 7 roles (geerlingguy), was
  closed not-planned on 2026-05-12.
  — [ansible/galaxy#1358](https://github.com/ansible/galaxy/issues/1358)
- [community] A Fedora packaging thread on running 2.20 against a Python 3.15 target (2026-06-08/09) shows
  the core team expects distro packagers to move to the next core release for a new Python, not to get
  backports: "We explicitly align our autumn releases so that Fedora can include a version that will support
  the Python version added by Fedora."
  — [ansible/ansible#87081](https://github.com/ansible/ansible/issues/87081)

### Inferences
- [inference] The community advice has two halves:
  - **Structural, enforced by a file:** exact pins, a generated lock, or vendored collections.
  - **Exhortation:** "run upgrade regularly", "check the changelog".
  
  Only the structural half addresses (b). None of the community sources addresses (a). Coupling core and a
  capped collection is specific to collections like prometheus.prometheus that set an upper bound.

### Gaps
- No r/ansible threads surfaced in two searches, so Reddit practice is not represented.
- The Fedora infrastructure commit and revert ("batcave: switch to ansible-core + some collections instead
  of ansible 'classic'") was found, but the host returned HTTP 503, so the reason for the revert is unknown.
