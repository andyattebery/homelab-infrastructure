"""Guards for the collector script behind textfile_collector_pcie_aer.

    cd ansible && .venv/bin/pytest roles/textfile_collector_pcie_aer/tests/ -q

Hermetic. The script takes its sysfs root and its setpci binary as arguments. The fake sysfs tree
copies the case set from a Proxmox node:
- a Samsung endpoint with the kernel's three AER counter files, in their real formats;
- the root port above it, with its two port-service children;
- a host bridge with no AER files.

The stub setpci models the registers. A `value:mask` write is a read-modify-write, as real
setpci does it. Writes to ECAP_AER+0x10 (Correctable Error Status) are write-1-to-clear. Every
call is logged.
"""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "files" / "pcie_aer_metrics.py"
PORT = "0000:c0:03.4"
DEV = "0000:c4:00.0"
BRIDGE = "0000:00:00.0"
MASK = "ECAP_AER+0x14.L"
STATUS = "ECAP_AER+0x10.L"

COR_NAMES = ["RxErr", "BadTLP", "BadDLLP", "Rollover", "Timeout", "NonFatalErr", "CorrIntErr", "HeaderOF"]
UNCOR_NAMES = ["Undefined", "DLP", "SDES", "TLP", "FCP", "CmpltTO", "CmpltAbrt", "UnxCmplt", "RxOF",
               "MalfTLP", "ECRC", "UnsupReq", "ACSViol", "UncorrIntErr", "BlockedTLP",
               "AtomicOpBlocked", "TLPBlockedErr", "PoisonTLPBlocked", "DMWrReqBlocked", "IDECheck",
               "MisIDETLP", "PCRC_CHECK", "TLPXlatBlocked"]

STUB = r'''#!%s
import json, os, sys
with open(os.environ["SETPCI_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\n")
if os.environ.get("SETPCI_FAIL"):
    sys.stderr.write("setpci: simulated failure\n")
    sys.exit(1)
dev, expr = sys.argv[2], sys.argv[3]
path = os.environ["SETPCI_STATE"]
state = json.load(open(path))
regs = state.setdefault(dev, {})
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
regs[reg] = (old & ~written) if reg == "ECAP_AER+0x10.L" else written
json.dump(state, open(path, "w"))
''' % sys.executable


def _counters(names, values, total):
    return "".join("%s %d\n" % (n, values.get(n, 0)) for n in names) + "%s %d\n" % (total, sum(values.values()))


def _tree(tmp_path, dev_rxerr=34, dev_badtlp=0, dev_nonfatal=0):
    sysfs = tmp_path / "devices"
    for child in (PORT + ":pcie001", PORT + ":pcie010", DEV):
        (sysfs / PORT / child).mkdir(parents=True)
    (sysfs / BRIDGE).mkdir()
    for device, cor, nonfatal in ((DEV, {"RxErr": dev_rxerr, "BadTLP": dev_badtlp}, {"MalfTLP": dev_nonfatal}),
                                  (PORT, {}, {})):
        d = sysfs / device
        d.mkdir(exist_ok=True)
        (d / "aer_dev_correctable").write_text(_counters(COR_NAMES, cor, "TOTAL_ERR_COR"))
        (d / "aer_dev_nonfatal").write_text(_counters(UNCOR_NAMES, nonfatal, "TOTAL_ERR_NONFATAL"))
        (d / "aer_dev_fatal").write_text(_counters(UNCOR_NAMES, {}, "TOTAL_ERR_FATAL"))
    (sysfs / PORT / "aer_rootport_total_err_cor").write_text("0\n")
    return sysfs


def _run(tmp_path, regs=None, ports=(PORT,), sysfs=None, fail=False):
    sysfs = sysfs if sysfs is not None else _tree(tmp_path)
    stub = tmp_path / "setpci"
    stub.write_text(STUB)
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    state = tmp_path / "state.json"
    state.write_text(json.dumps(regs or {}))
    log = tmp_path / "setpci.log"
    log.write_text("")
    env = dict(os.environ, SETPCI_STATE=str(state), SETPCI_LOG=str(log))
    if fail:
        env["SETPCI_FAIL"] = "1"
    args = [sys.executable, str(SCRIPT), "--sysfs", str(sysfs), "--setpci", str(stub)]
    for port in ports:
        args += ["--port", port]
    proc = subprocess.run(args, capture_output=True, text=True, check=False, env=env)
    calls = [line for line in log.read_text().splitlines() if line]
    return proc, calls, json.loads(state.read_text())


def test_script_exists():
    assert SCRIPT.exists(), "script missing at %s" % SCRIPT


def test_counters_per_type_and_severity_totals(tmp_path):
    proc, _, _ = _run(tmp_path, {DEV: {MASK: 0x1}}, ports=())
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout.splitlines()
    assert 'pcie_aer_correctable_errors_total{device="%s",error="RxErr"} 34' % DEV in out
    assert 'pcie_aer_correctable_errors_total{device="%s",error="RxErr"} 0' % PORT in out
    for device in (DEV, PORT):
        assert len([l for l in out if l.startswith('pcie_aer_correctable_errors_total{device="%s"' % device)]) == 8
        assert 'pcie_aer_uncorrectable_errors_total{device="%s",severity="nonfatal"} 0' % device in out
        assert 'pcie_aer_uncorrectable_errors_total{device="%s",severity="fatal"} 0' % device in out
    assert not any("TOTAL_" in l for l in out)


def test_uncorrectable_total_counts_every_type(tmp_path):
    proc, _, _ = _run(tmp_path, ports=(), sysfs=_tree(tmp_path, dev_nonfatal=2))
    assert proc.returncode == 0, proc.stderr
    assert 'pcie_aer_uncorrectable_errors_total{device="%s",severity="nonfatal"} 2' % DEV in proc.stdout.splitlines()


def test_device_without_aer_files_is_skipped(tmp_path):
    proc, _, _ = _run(tmp_path, ports=())
    assert proc.returncode == 0, proc.stderr
    assert BRIDGE not in proc.stdout


def test_no_ports_means_no_mask_metrics_and_no_setpci_calls(tmp_path):
    proc, calls, _ = _run(tmp_path, ports=())
    assert proc.returncode == 0, proc.stderr
    assert calls == []
    assert "pcie_aer_cor_mask" not in proc.stdout
    assert "pcie_aer_masked_errors_latched" not in proc.stdout


def test_latched_masked_bit_is_reported_and_cleared_with_a_plain_write(tmp_path):
    # RxErr (masked) and BadTLP (not masked, for the firmware to handle) both latched.
    proc, calls, regs = _run(tmp_path, {DEV: {MASK: 0x1, STATUS: 0x41}})
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout.splitlines()
    assert 'pcie_aer_cor_mask{device="%s"} 1' % DEV in out
    assert 'pcie_aer_masked_errors_latched{device="%s",error="RxErr"} 1' % DEV in out
    assert [c for c in calls if "=" in c] == ["-s %s %s=00000001" % (DEV, STATUS)]
    assert regs[DEV][STATUS] == 0x40, "an unmasked latched bit must be left for the firmware"


def test_nothing_latched_reports_0_and_writes_nothing(tmp_path):
    proc, calls, _ = _run(tmp_path, {DEV: {MASK: 0x1, STATUS: 0}})
    assert proc.returncode == 0, proc.stderr
    assert 'pcie_aer_masked_errors_latched{device="%s",error="RxErr"} 0' % DEV in proc.stdout.splitlines()
    assert [c for c in calls if "=" in c] == []


def test_unmasked_device_behind_port_reports_its_mask_and_no_latched_series(tmp_path):
    proc, calls, _ = _run(tmp_path, {DEV: {MASK: 0, STATUS: 0x1}})
    assert proc.returncode == 0, proc.stderr
    assert 'pcie_aer_cor_mask{device="%s"} 0' % DEV in proc.stdout.splitlines()
    assert "pcie_aer_masked_errors_latched{" not in proc.stdout
    assert [c for c in calls if "=" in c] == []


def test_only_the_endpoint_behind_the_port_is_read(tmp_path):
    _, calls, _ = _run(tmp_path, {DEV: {MASK: 0x1}})
    assert {c.split()[1] for c in calls} == {DEV}


def test_ffffffff_device_is_left_out(tmp_path):
    proc, calls, _ = _run(tmp_path, {DEV: {MASK: 0xFFFFFFFF}})
    assert proc.returncode == 0, proc.stderr
    assert 'pcie_aer_cor_mask{device="%s"}' % DEV not in proc.stdout
    assert [c for c in calls if "=" in c] == []
    assert "inaccessible" in proc.stderr


def test_missing_port_exits_1_and_prints_nothing(tmp_path):
    proc, _, _ = _run(tmp_path, ports=("0000:e0:01.1",))
    assert proc.returncode == 1
    assert proc.stdout == ""
    assert "root port 0000:e0:01.1 not found" in proc.stderr


def test_setpci_failure_exits_1_and_prints_nothing(tmp_path):
    proc, _, _ = _run(tmp_path, {DEV: {MASK: 0x1}}, fail=True)
    assert proc.returncode == 1
    assert proc.stdout == ""
    assert "setpci -s %s" % DEV in proc.stderr


def test_help_and_type_lines_present_once(tmp_path):
    proc, _, _ = _run(tmp_path, {DEV: {MASK: 0x1}})
    for metric, kind in (("pcie_aer_correctable_errors_total", "counter"),
                         ("pcie_aer_uncorrectable_errors_total", "counter"),
                         ("pcie_aer_cor_mask", "gauge"),
                         ("pcie_aer_masked_errors_latched", "gauge")):
        assert proc.stdout.count("# TYPE %s %s\n" % (metric, kind)) == 1
        assert proc.stdout.count("# HELP %s " % metric) == 1
