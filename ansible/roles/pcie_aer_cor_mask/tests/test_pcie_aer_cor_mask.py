"""Guards for the boot-time script behind pcie_aer_cor_mask.

    cd ansible && .venv/bin/pytest roles/pcie_aer_cor_mask/tests/ -q

Hermetic. The script takes its sysfs root and its setpci binary as arguments. Each case builds a
fake sysfs tree from the real case set: root port 0000:c0:03.4 with its two port-service children
and the Samsung behind it. It also writes a stub setpci that models the registers. A
`value:mask` write is a read-modify-write, as real setpci does it, and every call is logged.
"""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "files" / "pcie_aer_cor_mask.py"
PORT = "0000:c0:03.4"
DEV = "0000:c4:00.0"
MASK = "ECAP_AER+0x14.L"

STUB = r'''#!%s
import json, os, sys
with open(os.environ["SETPCI_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\n")
if os.environ.get("SETPCI_FAIL"):
    sys.stderr.write("setpci: simulated failure\n")
    sys.exit(1)
assert sys.argv[1] == "-s", sys.argv
dev, expr = sys.argv[2], sys.argv[3]
path = os.environ["SETPCI_STATE"]
state = json.load(open(path))
regs = state["regs"].setdefault(dev, {})
if "=" not in expr:
    print("%%08x" %% regs.get(expr, 0))
    sys.exit(0)
reg, val = expr.split("=", 1)
old = regs.get(reg, 0)
if ":" in val:
    v, m = (int(x, 16) for x in val.split(":"))
    written = (old & ~m) | (v & m)
else:
    written = int(val, 16)
if dev in state.get("stuck", []):
    pass
elif reg == "ECAP_AER+0x10.L":
    regs[reg] = old & ~written
else:
    regs[reg] = written
json.dump(state, open(path, "w"))
''' % sys.executable


def _tree(tmp_path, children=(PORT + ":pcie001", PORT + ":pcie010", DEV)):
    sysfs = tmp_path / "devices"
    for child in children:
        (sysfs / PORT / child).mkdir(parents=True)
    return sysfs


def _run(tmp_path, regs, *extra, sysfs=None, fail=False, stuck=()):
    sysfs = sysfs if sysfs is not None else _tree(tmp_path)
    stub = tmp_path / "setpci"
    stub.write_text(STUB)
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"regs": regs, "stuck": list(stuck)}))
    log = tmp_path / "setpci.log"
    log.write_text("")
    env = dict(os.environ, SETPCI_STATE=str(state), SETPCI_LOG=str(log))
    if fail:
        env["SETPCI_FAIL"] = "1"
    args = [sys.executable, str(SCRIPT), "--port", PORT, "--setpci", str(stub), "--sysfs", str(sysfs), *extra]
    proc = subprocess.run(args, capture_output=True, text=True, check=False, env=env)
    calls = [line for line in log.read_text().splitlines() if line]
    return proc, calls, json.loads(state.read_text())["regs"]


def test_script_exists():
    assert SCRIPT.exists(), "script missing at %s" % SCRIPT


def test_unmasked_device_gets_one_rmw_write_and_a_change_line(tmp_path):
    proc, calls, regs = _run(tmp_path, {DEV: {MASK: 0}})
    assert proc.returncode == 0, proc.stderr
    writes = [c for c in calls if "=" in c]
    assert writes == ["-s %s %s=00000001:00000001" % (DEV, MASK)]
    assert regs[DEV][MASK] == 0x1
    assert "%s (behind %s): COR_MASK 00000000 -> 00000001 (masked)" % (DEV, PORT) in proc.stdout


def test_already_masked_device_is_not_written(tmp_path):
    proc, calls, _ = _run(tmp_path, {DEV: {MASK: 0x1}})
    assert proc.returncode == 0, proc.stderr
    assert [c for c in calls if "=" in c] == []
    assert proc.stdout == ""


def test_other_mask_bits_survive_the_write(tmp_path):
    # A firmware-set bit (Advisory Non-Fatal, 0x2000) must not be touched.
    proc, _, regs = _run(tmp_path, {DEV: {MASK: 0x2000}})
    assert proc.returncode == 0, proc.stderr
    assert regs[DEV][MASK] == 0x2001


def test_unmasked_state_clears_only_the_managed_bits(tmp_path):
    proc, calls, regs = _run(tmp_path, {DEV: {MASK: 0x2001}}, "--state", "unmasked")
    assert proc.returncode == 0, proc.stderr
    assert [c for c in calls if "=" in c] == ["-s %s %s=00000000:00000001" % (DEV, MASK)]
    assert regs[DEV][MASK] == 0x2000
    assert "(unmasked)" in proc.stdout


def test_port_with_only_service_children_makes_no_calls(tmp_path):
    sysfs = _tree(tmp_path, children=(PORT + ":pcie001", PORT + ":pcie010"))
    proc, calls, _ = _run(tmp_path, {}, sysfs=sysfs)
    assert proc.returncode == 0, proc.stderr
    assert calls == []
    assert "warning: no device behind %s" % PORT in proc.stdout


def test_missing_port_exits_1(tmp_path):
    sysfs = tmp_path / "devices"
    sysfs.mkdir()
    proc, calls, _ = _run(tmp_path, {}, sysfs=sysfs)
    assert proc.returncode == 1
    assert "root port %s not found" % PORT in proc.stderr
    assert calls == []


def test_setpci_failure_exits_1(tmp_path):
    proc, _, _ = _run(tmp_path, {DEV: {MASK: 0}}, fail=True)
    assert proc.returncode == 1
    assert "setpci -s %s %s failed" % (DEV, MASK) in proc.stderr


def test_ffffffff_is_not_written_and_exits_1(tmp_path):
    proc, calls, regs = _run(tmp_path, {DEV: {MASK: 0xFFFFFFFF}})
    assert proc.returncode == 1
    assert [c for c in calls if "=" in c] == []
    assert regs[DEV][MASK] == 0xFFFFFFFF
    assert "reads ffffffff" in proc.stdout


def test_readback_mismatch_exits_1(tmp_path):
    proc, _, _ = _run(tmp_path, {DEV: {MASK: 0}}, stuck=[DEV])
    assert proc.returncode == 1
    assert "after the write" in proc.stderr
