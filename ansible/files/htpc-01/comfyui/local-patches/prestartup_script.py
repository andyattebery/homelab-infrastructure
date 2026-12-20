"""Re-apply this host's local patches to ComfyUI custom-node packs, at every ComfyUI start.

ComfyUI runs each custom-node folder's prestartup_script.py on every start, after ComfyUI-Manager's
own startup installs and updates and before any pack is imported (main.py:
comfyui_manager.prestartup(), then execute_prestartup_script()). A pack the Manager updated,
undoing a patch, is therefore patched again before it loads.

Each patches/*.patch is a unified diff whose paths start with the pack's folder name
(a/<pack>/<file>, b/<pack>/<file>), applied from custom_nodes with `git apply`. git requires the
context to match exactly, so a pack that changed is never half-patched. Each patch gets one
outcome:
  - applied;
  - already applied (its reverse applies);
  - skipped, because a file it patches is not installed;
  - not applied, because the pack changed so the patch no longer fits. That case is logged as a
    warning for a person to update or retire the patch.
Nothing here raises, so ComfyUI starts either way.

A patched git-clone pack has a dirty working tree. ComfyUI-Manager's git-based update of that pack
fails only if upstream changes the patched file, which is when the patch needs review anyway.

ansible/playbook-htpc-01.yaml ships this folder ("Install the ComfyUI local-patches startup
hook"). To retire a patch, delete it from the repo; the playbook deletes the host copy.
"""
import logging
import pathlib
import subprocess
import sys

LOG_PREFIX = "[local-patches]"


def _targets(patch: pathlib.Path) -> list[str]:
    """The files a patch changes, relative to custom_nodes, from its `+++ b/<path>` lines."""
    return [line[len("+++ b/"):].split("\t")[0]
            for line in patch.read_text().splitlines() if line.startswith("+++ b/")]


def _git_apply(custom_nodes: pathlib.Path, patch: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "apply", *args, str(patch)], cwd=custom_nodes,
                          capture_output=True, text=True, timeout=60)


def apply_patches(custom_nodes: pathlib.Path, patches_dir: pathlib.Path) -> list[tuple[str, str]]:
    """Apply every patch in patches_dir to custom_nodes; return (patch name, outcome) pairs."""
    results = []
    for patch in sorted(patches_dir.glob("*.patch")):
        try:
            targets = _targets(patch)
            missing = [t for t in targets if not (custom_nodes / t).is_file()]
            if not targets:
                outcome = "not applied: the patch names no '+++ b/' file"
            elif missing:
                outcome = "skipped: " + ", ".join(missing) + " not installed"
            elif _git_apply(custom_nodes, patch, "--check", "--reverse").returncode == 0:
                outcome = "already applied"
            else:
                check = _git_apply(custom_nodes, patch, "--check")
                if check.returncode != 0:
                    outcome = "not applied: the pack changed and the patch no longer fits: " + check.stderr.strip()
                else:
                    done = _git_apply(custom_nodes, patch)
                    outcome = "applied" if done.returncode == 0 else "not applied: " + done.stderr.strip()
        except Exception as error:  # a patch must never stop ComfyUI from starting
            outcome = f"not applied: {error}"
        log = logging.warning if outcome.startswith("not applied") else logging.info
        log("%s %s: %s", LOG_PREFIX, patch.name, outcome)
        results.append((patch.name, outcome))
    return results


# ComfyUI imports folder_paths before it runs prestartup scripts (main.py's module imports).
# A test that imports this file has not, so importing it here applies nothing.
if "folder_paths" in sys.modules:
    _here = pathlib.Path(__file__).resolve().parent
    apply_patches(_here.parent, _here / "patches")
