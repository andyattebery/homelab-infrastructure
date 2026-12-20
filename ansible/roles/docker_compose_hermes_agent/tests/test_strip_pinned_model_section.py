"""Guards for files/strip_pinned_model_section.py, the helper that keeps Hermes Agent's own config.yaml parseable.

    cd ansible && .venv/bin/pytest roles/docker_compose_hermes_agent/tests/ -q

Hermetic: every case writes a config.yaml and a managed config into a tempdir and runs the script on them, exactly as
the role does. No Hermes, no host.

The shapes are real:
- the seeded section is Hermes v0.23.1's cli-config.yaml.example `model:` block, trimmed of comment lines;
- the broken one is what Hermes's bulk save wrote in a deployment of this role (lines 78-82 of the live file);
- the inline form is what Hermes writes back once the block is gone.

Values are placeholders.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).resolve().parents[1] / "files" / "strip_pinned_model_section.py"

# The managed file's model keys, as templates/hermes-managed-config.yaml.j2 renders them.
MANAGED = """\
---
# managed
model:
  provider: custom
  default: "placeholder-model"
  base_url: "http://model.example.invalid:8080/v1"
  # The variable the compose file fills.
  key_env: OPENAI_API_KEY
  context_length: 131072
webapp:
  enabled: true
"""

HEAD = """\
# =============================================================================
# Model Configuration
# =============================================================================
"""

# The seeded block: three real keys, all pinned by MANAGED, between comments.
SEEDED_MODEL = """\
model:
  # Default model to use (can be overridden with --model flag)
  # Both "default" and "model" work as the key name here.
  default: "anthropic/claude-opus-4.6"

  # Inference provider selection:
  #   "auto"         - Auto-detect from credentials (default)
  provider: "auto"

  # API configuration (falls back to OPENROUTER_API_KEY env var)
  # api_key: "your-key-here"  # Uncomment to set here instead of .env
  base_url: "https://openrouter.example.invalid/api/v1"

"""

# What Hermes's bulk save wrote after stripping the three pinned keys: `{}` at column 0.
BROKEN_MODEL = """\
model:
  # Default model to use (can be overridden with --model flag)
  # Both "default" and "model" work as the key name here.
{}
"""

TAIL = """\
kanban:
  review_dispatch: true
browser:
  inactivity_timeout: 120
"""


def run(tmp_path: Path, config_text, managed_text: str = MANAGED):
    config = tmp_path / "config.yaml"
    managed = tmp_path / "managed-config.yaml"
    managed.write_text(managed_text)
    if config_text is not None:
        config.write_text(config_text)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(config), str(managed)], capture_output=True, text=True, check=False)
    return result, config


def test_broken_text_is_not_yaml():
    """Positive control: the broken shape really is what Hermes refuses to parse."""
    with pytest.raises(yaml.YAMLError):
        yaml.safe_load(HEAD + BROKEN_MODEL + TAIL)


def test_seeded_block_with_only_pinned_keys_is_removed(tmp_path):
    result, config = run(tmp_path, HEAD + SEEDED_MODEL + TAIL)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "removed"
    assert config.read_text() == HEAD + TAIL
    assert yaml.safe_load(config.read_text())["kanban"] == {"review_dispatch": True}


def test_broken_block_is_removed_and_the_file_parses(tmp_path):
    result, config = run(tmp_path, HEAD + BROKEN_MODEL + TAIL)
    assert result.stdout.strip() == "removed"
    assert config.read_text() == HEAD + TAIL
    assert "model" not in yaml.safe_load(config.read_text())


def test_block_at_end_of_file_is_removed(tmp_path):
    result, config = run(tmp_path, TAIL + SEEDED_MODEL)
    assert result.stdout.strip() == "removed"
    assert config.read_text() == TAIL


def test_second_run_changes_nothing(tmp_path):
    run(tmp_path, HEAD + SEEDED_MODEL + TAIL)
    before = (tmp_path / "config.yaml").read_text()
    result, config = run(tmp_path, before)
    assert result.stdout.strip() == "absent"
    assert config.read_text() == before


def test_inline_section_hermes_writes_back_is_kept(tmp_path):
    text = TAIL + "model: {}\nwebapp: {}\n"
    result, config = run(tmp_path, text)
    assert result.stdout.strip() == "kept: inline"
    assert config.read_text() == text


def test_unpinned_key_keeps_the_section(tmp_path):
    text = HEAD + SEEDED_MODEL.replace('  provider: "auto"\n', '  provider: "auto"\n  ollama_num_ctx: 65536\n') + TAIL
    result, config = run(tmp_path, text)
    assert result.stdout.strip() == "kept: unpinned keys ollama_num_ctx"
    assert config.read_text() == text


def test_unpinned_key_at_four_space_indent_keeps_the_section(tmp_path):
    """A hand-edited file with 4-space indentation must not read as 'no child keys'."""
    text = "model:\n    # comment\n    default: x\n    stream: false\n" + TAIL
    result, config = run(tmp_path, text)
    assert result.stdout.strip() == "kept: unpinned keys stream"
    assert config.read_text() == text


def test_nested_value_under_a_pinned_key_does_not_count_as_a_key(tmp_path):
    text = "model:\n  default: x\n  base_url:\n    nested: y\n" + TAIL
    result, _ = run(tmp_path, text)
    assert result.stdout.strip() == "removed"


def test_pinned_keys_come_from_the_managed_file(tmp_path):
    managed = MANAGED.replace('  base_url: "http://model.example.invalid:8080/v1"\n', "")
    result, config = run(tmp_path, HEAD + SEEDED_MODEL + TAIL, managed)
    assert result.stdout.strip() == "kept: unpinned keys base_url"
    assert config.read_text() == HEAD + SEEDED_MODEL + TAIL


def test_unknown_shape_is_kept(tmp_path):
    text = "model:\n  default: x\n - stray\n" + TAIL
    result, config = run(tmp_path, text)
    assert result.stdout.strip().startswith("kept: unrecognised")
    assert config.read_text() == text


def test_no_model_section_is_absent(tmp_path):
    result, config = run(tmp_path, HEAD + TAIL)
    assert result.stdout.strip() == "absent"
    assert config.read_text() == HEAD + TAIL


def test_missing_config_is_absent(tmp_path):
    result, config = run(tmp_path, None)
    assert result.returncode == 0
    assert result.stdout.strip() == "absent"
    assert not config.exists()


def test_mode_is_preserved(tmp_path):
    """The script replaces the file, so the new one must keep Hermes's 0640, not the umask's default."""
    config = tmp_path / "config.yaml"
    managed = tmp_path / "managed-config.yaml"
    config.write_text(HEAD + SEEDED_MODEL + TAIL)
    managed.write_text(MANAGED)
    os.chmod(config, 0o640)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(config), str(managed)], capture_output=True, text=True, check=False)
    assert result.stdout.strip() == "removed"
    assert oct(os.stat(config).st_mode & 0o777) == "0o640"


def test_usage_error_exits_2(tmp_path):
    result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, check=False)
    assert result.returncode == 2
    # Python itself exits 2 when the script is missing; the usage line proves the script ran.
    assert result.stderr.startswith("usage: strip_pinned_model_section.py")
