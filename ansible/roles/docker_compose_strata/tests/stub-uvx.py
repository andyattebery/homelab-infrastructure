#!/usr/bin/env python3
"""Stand-in for `uvx --from huggingface_hub==... hf download ...`.

--dry-run prints hf's summary line and downloads nothing, but, like huggingface_hub 2.5.0, it creates
--local-dir with .cache/huggingface/{.gitignore,CACHEDIR.TAG,download/<file>.lock}. $STUB_DIR/hf_dry_rc is its exit
code (default 0). A real download creates files under --local-dir, chosen by $STUB_DIR/hf_layout:
  flat  two shards directly in the folder (the default)
  sub   two shards in IQ3_S/, the way many GGUF repos keep each quantization
  two   one file each in A/ and B/
Every layout also writes hf's own bookkeeping under --local-dir, in huggingface_hub v2.5.0's layout
(_local_folder.py): .cache/huggingface/download/<file>.metadata, and a .incomplete while a file downloads.
$STUB_DIR/hf_rc is the exit code of a real download (default 0); a failing one creates nothing.

Every call is appended to $STUB_DIR/calls as a JSON argv.
"""

import json
import os
import sys

STUB = os.environ["STUB_DIR"]
ARGS = sys.argv[1:]
LAYOUTS = {
    "flat": ["m-00001-of-00002.gguf", "m-00002-of-00002.gguf"],
    "sub": ["IQ3_S/m-00001-of-00002.gguf", "IQ3_S/m-00002-of-00002.gguf"],
    "two": ["A/a.gguf", "B/b.gguf"],
}


def read(name, default):
    path = os.path.join(STUB, name)
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return f.read().strip()


with open(os.path.join(STUB, "calls"), "a") as f:
    f.write(json.dumps(["uvx", *ARGS]) + "\n")

local_dir = ARGS[ARGS.index("--local-dir") + 1]

if "--dry-run" in ARGS:
    for rel in (".cache/huggingface/.gitignore", ".cache/huggingface/CACHEDIR.TAG", ".cache/huggingface/download/README.md.lock"):
        path = os.path.join(local_dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").close()
    rc = int(read("hf_dry_rc", "0"))
    if rc:
        print("stub hf: dry run failed", file=sys.stderr)
        sys.exit(rc)
    print("[dry-run] Will download 2 files (out of 3) totalling 1.2G.")
    sys.exit(0)

rc = int(read("hf_rc", "0"))
if rc:
    print("stub hf: download failed", file=sys.stderr)
    sys.exit(rc)

BOOKKEEPING = [".cache/huggingface/download/m-00001-of-00002.gguf.metadata", ".cache/huggingface/download/3f2a.e1.incomplete"]
for rel in LAYOUTS[read("hf_layout", "flat")] + BOOKKEEPING:
    path = os.path.join(local_dir, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").close()
sys.exit(0)
