#!/usr/bin/env python3
"""Remove a block-style top-level `model:` section from Hermes Agent's own config.yaml when every key in it is also
pinned under `model` in the managed config. README.md, "Hermes's own config.yaml", gives the reason.

Hermes v0.23.1 seeds config.yaml with a `model:` block whose only keys the managed config pins. A bulk save strips
pinned keys and then writes the emptied block as a stray `{}` at column 0, which leaves the file unparseable. With the
block gone, Hermes writes `model: {}` inline instead, which parses, so this script leaves an inline section alone.

usage: strip_pinned_model_section.py CONFIG MANAGED_CONFIG

Prints one line and exits 0:
- "removed" (the section was removed);
- "kept: <reason>" (the section is left as it is);
- "absent" (there is no section, or no config).

Standard library only, and line-based: the host has no YAML library to rely on, and a parser would drop the comments
Hermes keeps in the file.
"""

import os
import re
import sys
import tempfile

TOP_LEVEL_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:(?:\s|$)")
CHILD_KEY = re.compile(r"^( +)([A-Za-z_][A-Za-z0-9_-]*)\s*:(?:\s|$)")
COMMENT = re.compile(r"^\s*#")
STRAY_EMPTY_FLOW = re.compile(r"^\s*\{\}\s*$")


def find_section(lines, name):
    """(start, end) of the top-level `name:` section, end exclusive; None when there is none."""
    for start, line in enumerate(lines):
        match = TOP_LEVEL_KEY.match(line)
        if match and match.group(1) == name:
            end = start + 1
            while end < len(lines) and not TOP_LEVEL_KEY.match(lines[end]):
                end += 1
            return start, end
    return None


def is_inline(key_line):
    """True when the key line carries its own value (`model: {}`, `model: some/model`), not just a comment."""
    rest = key_line.split(":", 1)[1].strip()
    return bool(rest) and not rest.startswith("#")


def child_keys(body):
    """The section's direct keys, or None for a shape this script does not recognise.

    The direct-child indent is taken from the first key line, so 2- and 4-space files both read correctly. Deeper lines
    belong to a child's value. Blank lines, comments and a stray `{}` are skipped."""
    keys, indent = [], None
    for line in body:
        if not line.strip() or COMMENT.match(line) or STRAY_EMPTY_FLOW.match(line):
            continue
        match = CHILD_KEY.match(line)
        line_indent = len(line) - len(line.lstrip(" "))
        if indent is None:
            if not match:
                return None
            indent = line_indent
        if line_indent > indent:
            continue
        if line_indent < indent or not match:
            return None
        keys.append(match.group(2))
    return keys


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read().splitlines(keepends=True)


def replace_preserving_stat(path, text):
    """Write *text* over *path* atomically, keeping its mode and, where permitted, its owner."""
    stat = os.stat(path)
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".config.yaml.", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(tmp, stat.st_mode & 0o7777)
        if os.geteuid() == 0:
            os.chown(tmp, stat.st_uid, stat.st_gid)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: strip_pinned_model_section.py CONFIG MANAGED_CONFIG\n")
        return 2
    config_path, managed_path = argv[1], argv[2]
    if not os.path.exists(config_path):
        print("absent")
        return 0

    lines = read_lines(config_path)
    section = find_section(lines, "model")
    if section is None:
        print("absent")
        return 0
    start, end = section
    if is_inline(lines[start]):
        print("kept: inline")
        return 0
    keys = child_keys(lines[start + 1:end])
    if keys is None:
        print("kept: unrecognised shape")
        return 0

    managed_lines = read_lines(managed_path)
    managed_section = find_section(managed_lines, "model")
    pinned = set(child_keys(managed_lines[managed_section[0] + 1:managed_section[1]]) or ()) if managed_section else set()
    unpinned = [key for key in keys if key not in pinned]
    if unpinned:
        print("kept: unpinned keys " + " ".join(unpinned))
        return 0

    replace_preserving_stat(config_path, "".join(lines[:start] + lines[end:]))
    print("removed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
