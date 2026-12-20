"""Tests for files/strata-model.

No docker, uv, mise or Strata: the stubs beside this file play their parts (stub-docker.py says how), and
DOCKER_COMPOSE_DIR points at a scratch directory with its own .env. PATH holds only the stubs a test asks for and the
system tools the script uses, so a real uvx or mise on this machine can never answer for a stub.

The script runs under dash when this machine has it: that is /bin/sh on the Debian and Ubuntu hosts it is deployed to.

Not covered: the y/N question before a download, which needs a terminal.
"""

import json
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
SCRIPT = TESTS.parent / "files" / "strata-model"
SH = shutil.which("dash") or "/bin/sh"
SYSTEM_TOOLS = ("python3", "sed", "grep", "find", "mktemp", "cat", "date", "sleep", "chmod", "mv", "cp", "rm", "rmdir", "tail", "tr", "wc")
# Sits in the fake .env beside DOCKER_DATA_DIRECTORY. The script reads only that one key, so this must never show.
SECRET = "do-not-print-this-key"
HEADER = (
    "# Written by strata-model: the model Strata serves. The compose service reads this file (env_file).\n"
    "# Change it with strata-model, not by hand.\n"
)
# strata-models.conf as the role writes it: a comment, then a name and its arguments per line.
NAMES = (
    "# Models by name, for strata-model.\n"
    "qwen3.8 --preset docker --family qwen IQ3_S\n"
    "qwen4 --family qwen4-35b-a3b --context 1048576 --drafting mtp UD-Q4_K_XL\n"
)


class Env:
    def __init__(self, root):
        self.root = root
        self.compose = root / "compose"
        self.compose.mkdir()
        self.data = root / "data"
        self.models = self.data / "strata-models"
        self.models.mkdir(parents=True)
        (self.compose / ".env").write_text(f"PUID=1000\nDOCKER_DATA_DIRECTORY={self.data}\nSTRATA_API_KEY={SECRET}\n")
        (self.compose / "docker-compose-strata.yaml").write_text("services: {}\n")
        self.model_file = self.compose / "strata-model.env"
        self.stub = root / "stub"
        self.stub.mkdir()
        self.bin = root / "bin"
        self.bin.mkdir()
        self.sysbin = root / "sysbin"
        self.sysbin.mkdir()
        (self.sysbin / "sh").symlink_to(SH)
        for tool in SYSTEM_TOOLS:
            (self.sysbin / tool).symlink_to(shutil.which(tool))
        self.tools("docker")

    def tools(self, *names):
        """Exactly these stubs on PATH."""
        for link in self.bin.iterdir():
            link.unlink()
        for name in names:
            (self.bin / name).symlink_to(TESTS / f"stub-{name}.py")

    def state(self, **files):
        """Scripted state for the stubs: pre, post (a list of lines), plan_rc, served, up_rc (stub-docker.py);
        hf_dry_rc, hf_layout, hf_rc (stub-uvx.py)."""
        for name, value in files.items():
            text = "\n".join(value) if isinstance(value, list) else str(value)
            (self.stub / name).write_text(text + "\n")

    def names(self, text=NAMES):
        (self.compose / "strata-models.conf").write_text(text)

    def files(self, *rels):
        """Files (or, ending in /, folders) under the models folder."""
        for rel in rels:
            path = self.models / rel
            if rel.endswith("/"):
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("")

    def run(self, *args, cwd=None):
        environ = {
            "PATH": f"{self.bin}:{self.sysbin}",
            "HOME": str(self.root),
            "STUB_DIR": str(self.stub),
            "DOCKER_COMPOSE_DIR": str(self.compose),
            "STRATA_MODEL_POLL_SECONDS": "0",
        }
        result = subprocess.run(
            [str(SCRIPT), *args], env=environ, cwd=cwd or self.root, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=60,
        )
        assert SECRET not in result.stdout + result.stderr
        return result

    def calls(self, tool=None):
        path = self.stub / "calls"
        calls = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        return [call for call in calls if tool is None or call[0] == tool]

    def plans(self):
        return [call for call in self.calls("docker") if call[1:4] == ["exec", "strata", "strata"]]

    def served_reads(self):
        return [call for call in self.calls("docker") if call[1:4] == ["exec", "strata", "/opt/strata/terminal/python/bin/python3"]]

    def composes(self):
        return [call for call in self.calls("docker") if call[1] == "compose"]

    def leftovers(self):
        """The script's mktemp and backup files, which it must never leave behind."""
        return sorted(p.name for p in self.compose.iterdir() if p.name.startswith("strata-model.env."))


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


# ---------------------------------------------------------------------------------------------- no choice, bad input


def test_no_arguments_says_nothing_is_chosen(env):
    env.state(pre="running healthy 0")
    r = env.run()
    assert r.returncode == 0
    assert "Not chosen with strata-model: Strata starts the model saved in its preset." in r.stdout
    assert "Strata: running, health healthy\nServing:\n  qwen3.8-flash-next-iq3_s\n  strata (alias of qwen3.8-flash-next-iq3_s)\n" in r.stdout
    assert "Usage:" in r.stdout
    assert env.plans() == [] and env.composes() == []


def test_no_arguments_when_strata_cannot_answer(env):
    env.state(pre="running healthy 0", served="fail")
    r = env.run()
    assert r.returncode == 0
    assert "Strata: running, health healthy\n" in r.stdout
    assert "Serving:" not in r.stdout


def test_no_arguments_shows_the_choice(env):
    env.model_file.write_text(HEADER + "FAMILY=unsloth\nMODEL=UD-IQ4_XS\nPRESET=unsloth-ud-iq4_xs\nCONTEXT=64k\nDRAFTING=mtp\n")
    r = env.run()
    assert r.returncode == 0
    assert "  FAMILY=unsloth\n  MODEL=UD-IQ4_XS\n  PRESET=unsloth-ud-iq4_xs\n  CONTEXT=64k\n  DRAFTING=mtp\n" in r.stdout
    assert "Strata: missing, health none" in r.stdout
    assert env.served_reads() == []


def test_help(env):
    r = env.run("--help")
    assert r.returncode == 0 and "Usage:" in r.stdout
    assert env.calls() == []


@pytest.mark.parametrize("args", [
    ["IQ3 S"], ["IQ3#S"], ["IQ3_S", "IQ3_XXS"], ["--family", "qw en", "IQ3_S"], ["--family", "qwen"],
    ["--path", "../x"], ["--path", "/abs"], ["--path", "a/../b"], ["--path", "a/./b"], ["--path", "a b"], ["--path"],
    ["--hf", "owner/repo"], ["--hf", "owner", "--path", "n"], ["--hf", "o/r/x", "--path", "n"],
    ["--hf", "o/r", "--path", "n", "--include", "a b"], ["--hf", "o/r", "--path", "n", "--include", "a#b"],
    ["--include", "*.gguf", "IQ3_S"], ["--yes", "IQ3_S"], ["--bogus"],
    ["--preset"], ["--preset", "a b", "IQ3_S"], ["--preset", "x"],
    ["--context"], ["--context", "big", "IQ3_S"], ["--context", "k", "IQ3_S"], ["--context", "1m"],
    ["--drafting"], ["--drafting", "a b", "IQ3_S"], ["--drafting", "mtp"],
])
def test_bad_input_changes_nothing(env, args):
    env.state(pre="running healthy 0")
    r = env.run(*args)
    assert r.returncode == 2, r.stdout + r.stderr
    assert env.calls() == []
    assert not env.model_file.exists()


# ---------------------------------------------------------------------------------------------- catalog switches


def test_catalog_switch(env):
    env.state(pre="running healthy 0", post=["running starting 0", "running healthy 0"])
    r = env.run("IQ3_XXS")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_XXS\nPRESET=iq3_xxs\n"
    assert stat.S_IMODE(env.model_file.stat().st_mode) == 0o644
    assert env.plans() == [
        ["docker", "exec", "strata", "strata", "launch", "--plan", "--data-dir", "/data/Strata-data", "--model", "IQ3_XXS"],
    ]
    assert env.composes() == [[
        "docker", "compose", "--file", str(env.compose / "docker-compose-strata.yaml"),
        "--env-file", str(env.compose / ".env"), "up", "--detach", "--force-recreate", "strata",
    ]]
    assert (env.stub / "env_at_up").read_text() == HEADER + "MODEL=IQ3_XXS\nPRESET=iq3_xxs\n"
    assert env.leftovers() == []
    assert "Strata serves the new model.\nServing:\n  qwen3.8-flash-next-iq3_s\n" in r.stdout


def test_catalog_switch_with_family(env):
    env.state(pre="running healthy 0")
    r = env.run("--family", "unsloth", "UD-IQ4_XS")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "FAMILY=unsloth\nMODEL=UD-IQ4_XS\nPRESET=unsloth-ud-iq4_xs\n"
    assert env.plans()[0][-4:] == ["--family", "unsloth", "--model", "UD-IQ4_XS"]


def test_a_refused_plan_changes_nothing(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\n")
    env.state(pre="running healthy 0", plan_rc=2)
    r = env.run("IQ3_SS")
    assert r.returncode == 2
    assert "Did you mean 'IQ3_S'?" in r.stderr
    assert env.composes() == []
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_S\n"
    assert env.leftovers() == []


def test_a_refusal_counts_after_earlier_restarts(env):
    env.state(pre="running starting 3", plan_rc=2)
    r = env.run("IQ3_SS")
    assert r.returncode == 2
    assert "Nothing changed." in r.stderr
    assert env.composes() == [] and not env.model_file.exists()


# A model that keeps crashing takes the check down with it, and that says nothing about the new choice.
@pytest.mark.parametrize("after", ["running starting 2", "restarting starting 1", "exited none 1", "missing"])
def test_a_restart_during_the_check_switches_anyway(env, after):
    env.state(pre=["running starting 1", after], plan_rc=137)
    r = env.run("IQ3_S")
    assert r.returncode == 0, r.stderr
    assert "Strata restarted during the check" in r.stdout
    assert "Nothing changed." not in r.stderr
    assert len(env.plans()) == 1 and len(env.composes()) == 1
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\n"


@pytest.mark.parametrize("pre", ["exited none 0", "restarting starting 3", None])
def test_without_a_running_strata_it_switches_unchecked(env, pre):
    if pre is not None:
        env.state(pre=pre)
    r = env.run("IQ3_S")
    assert r.returncode == 0, r.stderr
    assert "so it can't check this choice first. Switching anyway." in r.stdout
    assert env.plans() == []
    assert len(env.composes()) == 1


def test_the_same_choice_while_healthy_does_nothing(env):
    env.model_file.write_text(HEADER + "FAMILY=unsloth\nMODEL=UD-IQ4_XS\nPRESET=unsloth-ud-iq4_xs\n")
    env.state(pre="running healthy 0")
    r = env.run("--family", "unsloth", "UD-IQ4_XS")
    assert r.returncode == 0
    assert "Strata already serves this choice." in r.stdout
    assert env.plans() == [] and env.composes() == []


def test_the_same_choice_while_unhealthy_recreates(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\n")
    env.state(pre="running unhealthy 0")
    r = env.run("IQ3_S")
    assert r.returncode == 0, r.stderr
    assert len(env.plans()) == 1 and len(env.composes()) == 1


# ---------------------------------------------------------------------------------------------- names


def test_a_name_stands_for_its_arguments(env):
    env.names()
    env.state(pre="running healthy 0")
    r = env.run("qwen4")
    assert r.returncode == 0, r.stderr
    assert env.plans() == [[
        "docker", "exec", "strata", "strata", "launch", "--plan", "--data-dir", "/data/Strata-data",
        "--family", "qwen4-35b-a3b", "--model", "UD-Q4_K_XL", "--context", "1048576", "--drafting", "mtp",
    ]]
    assert env.model_file.read_text() == HEADER + (
        "FAMILY=qwen4-35b-a3b\nMODEL=UD-Q4_K_XL\nPRESET=qwen4-35b-a3b-ud-q4_k_xl\nCONTEXT=1048576\nDRAFTING=mtp\n"
    )


def test_a_name_can_set_its_preset(env):
    env.names()
    env.state(pre="running healthy 0")
    r = env.run("qwen3.8")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "FAMILY=qwen\nMODEL=IQ3_S\nPRESET=docker\n"


@pytest.mark.parametrize("names,args,model", [
    (NAMES, ["IQ3_XXS"], "IQ3_XXS"),
    (NAMES, ["qwen3x8"], "qwen3x8"),  # the dot in qwen3.8 is only a dot
    (NAMES, ["qwen4", "--family", "qwen"], "qwen4"),
    (None, ["qwen4"], "qwen4"),
])
def test_any_other_word_is_a_model(env, names, args, model):
    if names is not None:
        env.names(names)
    env.state(pre="running healthy 0")
    r = env.run(*args)
    assert r.returncode == 0, r.stderr
    assert f"MODEL={model}\n" in env.model_file.read_text()


def test_no_arguments_lists_the_names(env):
    env.names()
    r = env.run()
    assert r.returncode == 0
    assert (
        "Models by name:\n"
        "  qwen3.8 --preset docker --family qwen IQ3_S\n"
        "  qwen4 --family qwen4-35b-a3b --context 1048576 --drafting mtp UD-Q4_K_XL\n"
    ) in r.stdout
    assert "# Models by name" not in r.stdout


@pytest.mark.parametrize("names", [None, "# Models by name, for strata-model.\n"])
def test_no_arguments_without_names_lists_none(env, names):
    if names is not None:
        env.names(names)
    r = env.run()
    assert r.returncode == 0
    assert "Models by name:" not in r.stdout


# ---------------------------------------------------------------------------------------------- presets and windows


@pytest.mark.parametrize("args,files,preset", [
    (["IQ3_XXS"], [], "iq3_xxs"),
    (["--family", "unsloth", "UD-IQ4_XS"], [], "unsloth-ud-iq4_xs"),
    (["--path", "Mine/v1.2"], ["Mine/v1.2/a.gguf"], "path-mine_v1_2"),
    # Your own files under a catalog size's name are another model to Strata, so the path names the preset.
    (["--path", "mine", "--family", "qwen", "IQ3_S"], ["mine/a.gguf"], "path-mine"),
])
def test_every_choice_has_its_own_preset(env, args, files, preset):
    env.files(*files)
    env.state(pre="running healthy 0")
    r = env.run(*args)
    assert r.returncode == 0, r.stderr
    assert f"PRESET={preset}\n" in env.model_file.read_text()


def test_a_choice_without_a_preset_is_redone(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\n")
    env.state(pre="running healthy 0")
    r = env.run("IQ3_S")
    assert r.returncode == 0, r.stderr
    assert len(env.composes()) == 1
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\n"


def test_another_window_is_another_choice(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\nCONTEXT=128k\n")
    env.state(pre="running healthy 0")
    r = env.run("--context", "256k", "IQ3_S")
    assert r.returncode == 0, r.stderr
    assert len(env.composes()) == 1
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\nCONTEXT=256k\n"


def test_the_same_window_is_the_same_choice(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\nCONTEXT=128k\n")
    env.state(pre="running healthy 0")
    r = env.run("--context", "128k", "IQ3_S")
    assert r.returncode == 0, r.stderr
    assert "Strata already serves this choice." in r.stdout
    assert env.composes() == []


def test_another_drafter_is_another_choice(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\nDRAFTING=mtp\n")
    env.state(pre="running healthy 0")
    r = env.run("--drafting", "off", "IQ3_S")
    assert r.returncode == 0, r.stderr
    assert len(env.composes()) == 1
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\nDRAFTING=off\n"


def test_the_same_drafter_is_the_same_choice(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\nPRESET=iq3_s\nDRAFTING=mtp\n")
    env.state(pre="running healthy 0")
    r = env.run("--drafting", "mtp", "IQ3_S")
    assert r.returncode == 0, r.stderr
    assert "Strata already serves this choice." in r.stdout
    assert env.composes() == []


# Strata keeps 48 characters of a preset's name, so two longer ones can be the same preset.
@pytest.mark.parametrize("args,files", [
    (["--preset", "p" * 49, "IQ3_S"], []),
    (["--path", "Huihui-Qwen3.8-Flash-Next-abliterated-GGUF/IQ3_S"], ["Huihui-Qwen3.8-Flash-Next-abliterated-GGUF/IQ3_S/a.gguf"]),
])
def test_a_preset_name_strata_would_cut_is_refused(env, args, files):
    env.files(*files)
    env.state(pre="running healthy 0")
    r = env.run(*args)
    assert r.returncode == 2
    assert "48 characters" in r.stderr and "--preset" in r.stderr
    assert env.calls() == []
    assert not env.model_file.exists()


def test_a_preset_name_of_48_characters_is_fine(env):
    env.state(pre="running healthy 0")
    r = env.run("--preset", "p" * 48, "IQ3_S")
    assert r.returncode == 0, r.stderr
    assert f"PRESET={'p' * 48}\n" in env.model_file.read_text()


# ---------------------------------------------------------------------------------------------- compose and the wait


def test_a_failed_compose_restores_the_previous_choice(env):
    env.model_file.write_text(HEADER + "MODEL=IQ3_S\n")
    env.state(pre="running healthy 0", up_rc=1)
    r = env.run("IQ3_XXS")
    assert r.returncode == 1
    assert (env.stub / "env_at_up").read_text() == HEADER + "MODEL=IQ3_XXS\nPRESET=iq3_xxs\n"
    assert env.model_file.read_text() == HEADER + "MODEL=IQ3_S\n"
    assert env.leftovers() == []


def test_a_failed_compose_removes_a_first_choice(env):
    env.state(pre="running healthy 0", up_rc=1)
    r = env.run("IQ3_XXS")
    assert r.returncode == 1
    assert not env.model_file.exists()
    assert env.leftovers() == []


def test_it_waits_through_loading(env):
    env.state(pre="running healthy 0",
              post=["created none 0", "running starting 0", "running starting 0", "running healthy 0"])
    r = env.run("IQ3_XXS")
    assert r.returncode == 0, r.stderr
    calls = env.calls("docker")
    after_up = calls[calls.index(env.composes()[0]) + 1:]
    assert [call[1] for call in after_up] == ["inspect"] * 4 + ["exec"]
    assert after_up[-1] in env.served_reads()


@pytest.mark.parametrize("post", [
    "running starting 1", "restarting starting 1", "running unhealthy 0", "exited none 0", "dead none 0", "missing",
])
def test_a_failed_start_exits_1(env, post):
    env.state(pre="running healthy 0", post=[post])
    r = env.run("IQ3_XXS")
    assert r.returncode == 1
    assert "docker logs --tail 50 strata says why" in r.stderr


# ---------------------------------------------------------------------------------------------- --path


def test_path_with_files_in_the_folder(env):
    env.files("mine/m-00001-of-00002.gguf", "mine/m-00002-of-00002.gguf")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "MODEL_PATH=/models/mine\nPRESET=path-mine\n"
    assert env.plans()[0][-2:] == ["--model-path", "/models/mine"]


def test_the_same_path_is_the_same_choice(env):
    env.files("mine/a.gguf")
    env.model_file.write_text(HEADER + "MODEL_PATH=/models/mine\nPRESET=path-mine\n")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine")
    assert r.returncode == 0, r.stderr
    assert "Strata already serves this choice." in r.stdout
    assert env.composes() == []


def test_path_to_one_file(env):
    env.files("mine/one.gguf")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine/one.gguf")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "MODEL_PATH=/models/mine/one.gguf\nPRESET=path-mine_one_gguf\n"


def test_path_finds_the_one_subfolder(env):
    env.files("mine/IQ3_S/m-00001-of-00002.gguf", "mine/README.md",
              "mine/.cache/huggingface/download/IQ3_S/m-00001-of-00002.gguf.metadata")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "MODEL_PATH=/models/mine/IQ3_S\nPRESET=path-mine_iq3_s\n"


def test_path_with_family_and_model(env):
    env.files("mine/a.gguf")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine", "--family", "qwen", "IQ3_S")
    assert r.returncode == 0, r.stderr
    assert env.model_file.read_text() == HEADER + "MODEL_PATH=/models/mine\nFAMILY=qwen\nMODEL=IQ3_S\nPRESET=path-mine\n"
    assert env.plans()[0][-6:] == ["--model-path", "/models/mine", "--family", "qwen", "--model", "IQ3_S"]


@pytest.mark.parametrize("layout,path,message", [
    ([], "mine", "no such file or folder"),
    (["mine/"], "mine", "no .gguf, .strata or .safetensors files"),
    (["mine/notes.txt"], "mine", "no .gguf, .strata or .safetensors files"),
    (["mine/notes.txt"], "mine/notes.txt", "is not a .gguf, .strata or .safetensors file"),
    (["mine/A/a.gguf", "mine/B/b.gguf"], "mine", "model files are in more than one folder"),
])
def test_path_without_one_set_of_model_files_changes_nothing(env, layout, path, message):
    env.files(*layout)
    env.state(pre="running healthy 0")
    r = env.run("--path", path)
    assert r.returncode == 2
    assert message in r.stderr
    assert env.calls() == []
    assert not env.model_file.exists()


def test_path_needs_the_data_directory(env):
    (env.compose / ".env").write_text("PUID=1000\n")
    r = env.run("--path", "mine")
    assert r.returncode == 2
    assert "DOCKER_DATA_DIRECTORY is not set" in r.stderr
    assert env.calls() == []


# ---------------------------------------------------------------------------------------------- --hf


def hf_argv(env, *extra):
    return ["--from", "huggingface_hub==2.5.0", "hf", "download", "o/r", *extra, "--local-dir", str(env.models / "mine")]


def test_hf_downloads_then_switches(env):
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0", hf_layout="sub")
    r = env.run("--path", "mine", "--hf", "o/r", "--include", "*IQ3_S*", "--yes")
    assert r.returncode == 0, r.stderr
    base = hf_argv(env, "--include", "*IQ3_S*")
    assert env.calls("uvx") == [["uvx", *base, "--dry-run"], ["uvx", *base]]
    assert "Will download 2 files" in r.stdout
    assert env.model_file.read_text() == HEADER + "MODEL_PATH=/models/mine/IQ3_S\nPRESET=path-mine_iq3_s\n"


def test_hf_patterns_reach_hf_unexpanded(env):
    # Files in the working directory that the patterns match: a shell glob would turn them into these names.
    (env.root / "x-IQ3_S-y").write_text("")
    (env.root / "config.json").write_text("")
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine", "--hf", "o/r", "--include", "*IQ3_S*", "--include", "*.json", "--yes")
    assert r.returncode == 0, r.stderr
    assert env.calls("uvx")[1] == ["uvx", *hf_argv(env, "--include", "*IQ3_S*", "--include", "*.json")]


def test_hf_without_a_terminal_or_yes_stops_after_the_dry_run(env):
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine", "--hf", "o/r")
    assert r.returncode == 2
    assert "Will download 2 files" in r.stdout
    assert "add --yes to download" in r.stderr
    assert env.calls("uvx") == [["uvx", *hf_argv(env), "--dry-run"]]
    assert env.calls("docker") == []
    assert not (env.models / "mine").exists()  # the stub's dry run created it, as hf does


def test_a_stopped_dry_run_keeps_a_folder_that_was_there(env):
    env.files("mine/m-00001-of-00002.gguf")
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine", "--hf", "o/r")
    assert r.returncode == 2
    assert (env.models / "mine" / "m-00001-of-00002.gguf").exists()
    assert (env.models / "mine" / ".cache" / "huggingface" / "CACHEDIR.TAG").exists()


def test_a_failed_dry_run_removes_the_new_folder(env):
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0", hf_dry_rc=1)
    r = env.run("--path", "mine", "--hf", "o/r", "--yes")
    assert r.returncode == 1
    assert "dry-run failed; nothing was downloaded" in r.stderr
    assert len(env.calls("uvx")) == 1
    assert not (env.models / "mine").exists()


def test_hf_through_mise(env):
    env.tools("docker", "mise")
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine", "--hf", "o/r", "--yes")
    assert r.returncode == 0, r.stderr
    assert env.calls("mise") == [["mise", "exec", "--", "uvx", *hf_argv(env), "--dry-run"],
                                 ["mise", "exec", "--", "uvx", *hf_argv(env)]]
    assert env.model_file.read_text() == HEADER + "MODEL_PATH=/models/mine\nPRESET=path-mine\n"


def test_hf_without_uv_or_mise(env):
    env.state(pre="running healthy 0")
    r = env.run("--path", "mine", "--hf", "o/r", "--yes")
    assert r.returncode == 2
    assert "--hf needs uv" in r.stderr
    assert env.calls() == []


def test_a_failed_download_switches_nothing(env):
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0", hf_rc=1)
    r = env.run("--path", "mine", "--hf", "o/r", "--yes")
    assert r.returncode == 1
    assert "The same command again resumes it." in r.stderr
    assert env.calls("docker") == []
    assert not env.model_file.exists()


def test_hf_files_in_two_folders_stop_before_the_switch(env):
    env.tools("docker", "uvx")
    env.state(pre="running healthy 0", hf_layout="two")
    r = env.run("--path", "mine", "--hf", "o/r", "--yes")
    assert r.returncode == 2
    assert "  mine/A" in r.stderr and "  mine/B" in r.stderr
    assert env.calls("docker") == []
