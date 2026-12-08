"""Guards for the poller script behind textfile_collector_bmc_chassis_status.

    cd ansible && .venv/bin/pytest roles/textfile_collector_bmc_chassis_status/tests/ -q

Hermetic. The script takes ipmitool, its credentials directory and its state directory as
arguments. Each case writes a stub ipmitool that logs its argv and answers like `ipmitool raw
0x00 0x01` does: hex bytes on stdout, a non-zero exit, or a hang. The bytes come from real
readings. `41 01 00 70` is what the BMC this was written for reports with the host on after an
AC cycle (power on, restore policy always-on, last power event ac-failed).
"""

import os
import stat
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "files" / "bmc_chassis_status.py"
HOST = "bmc.example.test"
PASSWORD = "s3cret-pass"

STUB = r'''#!%s
import os, sys, time
with open(os.environ["STUB_LOG"], "a") as log:
    log.write("\0".join(sys.argv[1:]) + "\n")
host = sys.argv[sys.argv.index("-H") + 1]
mode = os.environ.get("STUB_MODE_" + host.replace(".", "_"), os.environ.get("STUB_MODE", "ok"))
if mode == "fail":
    sys.stderr.write("Error: Unable to establish IPMI v2 / RMCP+ session\n")
    sys.exit(1)
if mode == "hang":
    time.sleep(5)
print(" " + os.environ.get("STUB_BYTES_" + host.replace(".", "_"), os.environ.get("STUB_BYTES", "41 01 00 70")))
''' % sys.executable


def _setup(tmp_path, hosts=(HOST,)):
    conf = tmp_path / "conf"
    state = tmp_path / "state"
    conf.mkdir()
    state.mkdir()
    for h in hosts:
        (conf / (h + ".user")).write_text("monitor\n")
        (conf / (h + ".pass")).write_text(PASSWORD + "\n")
    stub = tmp_path / "ipmitool"
    stub.write_text(STUB)
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    return conf, state, stub


def _run(tmp_path, conf, state, stub, hosts=(HOST,), timeout=None, **env_extra):
    log = tmp_path / "ipmitool.log"
    env = dict(os.environ, STUB_LOG=str(log), **env_extra)
    args = [sys.executable, str(SCRIPT), "--config-dir", str(conf), "--state-dir", str(state),
            "--ipmitool", str(stub)]
    for h in hosts:
        args += ["--host", h]
    if timeout is not None:
        args += ["--timeout", str(timeout)]
    proc = subprocess.run(args, capture_output=True, text=True, check=False, env=env)
    calls = [line.split("\0") for line in log.read_text().splitlines()] if log.exists() else []
    return proc, calls


def _metric(out, name, **labels):
    want = "%s{%s}" % (name, ",".join('%s="%s"' % kv for kv in labels.items()))
    vals = [l.split()[-1] for l in out.splitlines() if l.startswith(want + " ")]
    assert len(vals) == 1, (want, out)
    return int(vals[0])


def test_script_exists():
    assert SCRIPT.exists(), "script missing at %s" % SCRIPT


def test_host_on_after_an_ac_cycle(tmp_path):
    conf, state, stub = _setup(tmp_path)
    proc, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 00 70")
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert _metric(out, "bmc_chassis_status_up", bmc=HOST) == 1
    assert _metric(out, "bmc_chassis_status", bmc=HOST, flag="power_on") == 1
    for flag in ("power_overload", "power_interlock", "main_power_fault", "power_control_fault",
                 "chassis_intrusion", "front_panel_lockout", "drive_fault", "cooling_fault"):
        assert _metric(out, "bmc_chassis_status", bmc=HOST, flag=flag) == 0
    assert _metric(out, "bmc_chassis_last_power_event", bmc=HOST, cause="ac_failed") == 1
    assert _metric(out, "bmc_chassis_last_power_event", bmc=HOST, cause="power_fault") == 0
    assert _metric(out, "bmc_chassis_power_restore_policy", bmc=HOST) == 2
    assert "%s: chassis status none -> 41 01 00: power on; no fault flags; last power event: ac_failed; restore policy always-on" % HOST in proc.stderr


def test_off_with_main_power_fault(tmp_path):
    # power off, main power fault set, policy always-on (0x40 | 0x08); last event: power fault
    conf, state, stub = _setup(tmp_path)
    proc, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="48 08 00")
    assert proc.returncode == 0, proc.stderr
    assert _metric(proc.stdout, "bmc_chassis_status", bmc=HOST, flag="power_on") == 0
    assert _metric(proc.stdout, "bmc_chassis_status", bmc=HOST, flag="main_power_fault") == 1
    assert _metric(proc.stdout, "bmc_chassis_status", bmc=HOST, flag="power_control_fault") == 0
    assert _metric(proc.stdout, "bmc_chassis_last_power_event", bmc=HOST, cause="power_fault") == 1
    assert "power off; main_power_fault; last power event: power_fault" in proc.stderr


def test_overload_in_both_bytes(tmp_path):
    conf, state, stub = _setup(tmp_path)
    proc, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="42 02 00")
    assert _metric(proc.stdout, "bmc_chassis_status", bmc=HOST, flag="power_overload") == 1
    assert _metric(proc.stdout, "bmc_chassis_status", bmc=HOST, flag="main_power_fault") == 0
    assert _metric(proc.stdout, "bmc_chassis_last_power_event", bmc=HOST, cause="power_overload") == 1


def test_three_and_four_byte_responses_decode_the_same(tmp_path):
    conf, state, stub = _setup(tmp_path)
    p3, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 0c")
    p4, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 0c 70")
    for p in (p3, p4):
        assert _metric(p.stdout, "bmc_chassis_status", bmc=HOST, flag="drive_fault") == 1
        assert _metric(p.stdout, "bmc_chassis_status", bmc=HOST, flag="cooling_fault") == 1
    assert [l for l in p3.stdout.splitlines() if not l.startswith("#")] == \
           [l for l in p4.stdout.splitlines() if not l.startswith("#")]


def test_failed_poll_is_up_0_exit_0_and_logged_once(tmp_path):
    conf, state, stub = _setup(tmp_path)
    first, _ = _run(tmp_path, conf, state, stub, STUB_MODE="fail")
    second, _ = _run(tmp_path, conf, state, stub, STUB_MODE="fail")
    for p in (first, second):
        assert p.returncode == 0, p.stderr
        assert _metric(p.stdout, "bmc_chassis_status_up", bmc=HOST) == 0
        assert 'bmc_chassis_status{bmc="%s"' % HOST not in p.stdout
        assert "bmc_chassis_power_restore_policy{" not in p.stdout
    assert "Get Chassis Status failed: ipmitool rc=1" in first.stderr
    assert second.stderr == ""


def test_recovery_after_a_failure_is_logged(tmp_path):
    conf, state, stub = _setup(tmp_path)
    _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 00")
    _run(tmp_path, conf, state, stub, STUB_MODE="fail")
    back, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 00")
    assert "41 01 00 (was unreachable) -> 41 01 00" in back.stderr


def test_a_hang_is_up_0(tmp_path):
    conf, state, stub = _setup(tmp_path)
    proc, _ = _run(tmp_path, conf, state, stub, timeout=1, STUB_MODE="hang")
    assert proc.returncode == 0, proc.stderr
    assert _metric(proc.stdout, "bmc_chassis_status_up", bmc=HOST) == 0
    assert "no answer within 1.0s" in proc.stderr


def test_garbage_response_is_up_0(tmp_path):
    conf, state, stub = _setup(tmp_path)
    proc, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="Unable to send RAW command")
    assert _metric(proc.stdout, "bmc_chassis_status_up", bmc=HOST) == 0
    assert "unexpected response" in proc.stderr


def test_unchanged_state_is_not_logged_and_a_change_is(tmp_path):
    conf, state, stub = _setup(tmp_path)
    _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 00 70")
    same, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="41 01 00 70")
    changed, _ = _run(tmp_path, conf, state, stub, STUB_BYTES="48 08 00 70")
    assert same.stderr == ""
    assert "%s: chassis status 41 01 00 -> 48 08 00:" % HOST in changed.stderr


def test_argv_carries_the_session_settings_and_never_the_password(tmp_path):
    conf, state, stub = _setup(tmp_path)
    _, calls = _run(tmp_path, conf, state, stub)
    assert len(calls) == 1
    argv = calls[0]
    for opt, val in (("-I", "lanplus"), ("-H", HOST), ("-U", "monitor"), ("-L", "USER"), ("-C", "3"),
                     ("-f", str(conf / (HOST + ".pass")))):
        assert argv[argv.index(opt) + 1] == val, (opt, argv)
    assert argv[-3:] == ["raw", "0x00", "0x01"]
    assert not any(PASSWORD in a for a in argv)


def test_each_bmc_is_independent(tmp_path):
    other = "bmc2.example.test"
    conf, state, stub = _setup(tmp_path, hosts=(HOST, other))
    proc, _ = _run(tmp_path, conf, state, stub, hosts=(HOST, other), STUB_MODE_bmc2_example_test="fail")
    assert proc.returncode == 0, proc.stderr
    assert _metric(proc.stdout, "bmc_chassis_status_up", bmc=HOST) == 1
    assert _metric(proc.stdout, "bmc_chassis_status_up", bmc=other) == 0


def test_missing_credentials_exit_1_and_print_nothing(tmp_path):
    conf, state, stub = _setup(tmp_path)
    (conf / (HOST + ".pass")).unlink()
    proc, calls = _run(tmp_path, conf, state, stub)
    assert proc.returncode == 1
    assert proc.stdout == ""
    assert calls == []
    assert "missing password file" in proc.stderr


def test_help_and_type_lines_present_once(tmp_path):
    conf, state, stub = _setup(tmp_path)
    proc, _ = _run(tmp_path, conf, state, stub)
    for metric in ("bmc_chassis_status_up", "bmc_chassis_status", "bmc_chassis_last_power_event",
                   "bmc_chassis_power_restore_policy"):
        assert proc.stdout.count("# TYPE %s gauge\n" % metric) == 1
        assert proc.stdout.count("# HELP %s " % metric) == 1
