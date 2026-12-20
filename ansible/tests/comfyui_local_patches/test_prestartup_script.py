"""Tests for files/htpc-01/comfyui/local-patches/prestartup_script.py, the ComfyUI startup hook.

The hook is loaded with importlib under a test name. ComfyUI's folder_paths module is not imported
here, so the hook's own guard keeps it from patching anything at import. Each test copies the real
upstream files (fixtures/README.md) into a temporary custom_nodes tree and runs apply_patches on it.
"""
import importlib.util
import pathlib
import shutil
import subprocess

import pytest

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
HOOK_DIR = HERE.parents[1] / "files" / "htpc-01" / "comfyui" / "local-patches"
PATCHES = HOOK_DIR / "patches"

# patch file -> the file it changes, relative to custom_nodes
TARGETS = {
    "ComfyUI-Custom-Scripts-math-expression-py314.patch": "ComfyUI-Custom-Scripts/py/math_expression.py",
    "ComfyUI_essentials-simplemath-py314.patch": "ComfyUI_essentials/misc.py",
}


@pytest.fixture
def hook():
    spec = importlib.util.spec_from_file_location("local_patches_under_test", HOOK_DIR / "prestartup_script.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def custom_nodes(tmp_path):
    tree = tmp_path / "custom_nodes"
    shutil.copytree(FIXTURES, tree, ignore=shutil.ignore_patterns("README.md"))
    return tree


def test_patch_set_and_defect():
    """The case set is exactly the two patches, and every fixture really has the Python 3.14 bug."""
    assert sorted(p.name for p in PATCHES.glob("*.patch")) == sorted(TARGETS)
    for target in TARGETS.values():
        assert "ast.Num" in (FIXTURES / target).read_text(), target


def test_applies_then_already_applied(hook, custom_nodes):
    first = dict(hook.apply_patches(custom_nodes, PATCHES))
    assert first == {name: "applied" for name in TARGETS}, first

    patched = {target: (custom_nodes / target).read_bytes() for target in TARGETS.values()}
    for target, data in patched.items():
        text = data.decode()
        assert "ast.Num" not in text, target
        assert "isinstance(node, ast.Constant)" in text and "return node.value" in text, target

    second = dict(hook.apply_patches(custom_nodes, PATCHES))
    assert second == {name: "already applied" for name in TARGETS}, second
    assert {target: (custom_nodes / target).read_bytes() for target in TARGETS.values()} == patched


def test_missing_pack_is_skipped(hook, custom_nodes):
    shutil.rmtree(custom_nodes / "ComfyUI_essentials")

    result = dict(hook.apply_patches(custom_nodes, PATCHES))
    assert result["ComfyUI_essentials-simplemath-py314.patch"] == (
        "skipped: ComfyUI_essentials/misc.py not installed")
    assert result["ComfyUI-Custom-Scripts-math-expression-py314.patch"] == "applied"


def test_changed_pack_is_left_alone(hook, custom_nodes):
    """Upstream changed a context line: the patch must not apply, and the file must stay as it is."""
    target = custom_nodes / "ComfyUI_essentials" / "misc.py"
    original = target.read_text()
    changed = original.replace("        def eval_(node):", "        def eval_(node):  # upstream moved on", 1)
    assert changed != original
    target.write_text(changed)

    result = dict(hook.apply_patches(custom_nodes, PATCHES))
    assert result["ComfyUI_essentials-simplemath-py314.patch"].startswith(
        "not applied: the pack changed and the patch no longer fits"), result
    assert target.read_text() == changed
    assert result["ComfyUI-Custom-Scripts-math-expression-py314.patch"] == "applied"


def test_packs_that_are_git_clones(hook, custom_nodes):
    """On htpc-01 both patched packs are git clones, while custom_nodes itself is not a repository."""
    for pack in ("ComfyUI-Custom-Scripts", "ComfyUI_essentials"):
        subprocess.run(["git", "init", "-q", str(custom_nodes / pack)], check=True)

    result = dict(hook.apply_patches(custom_nodes, PATCHES))
    assert result == {name: "applied" for name in TARGETS}, result
