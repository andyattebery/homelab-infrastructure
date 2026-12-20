"""Tests for files/rockchip_metrics.py. No device: the reads, the sleep and the files are injected."""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "files" / "rockchip_metrics.py"
_spec = importlib.util.spec_from_file_location("rockchip_metrics", SCRIPT)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

# Read on an RK1 on 2026-11-22, with the NPU idle and no dma-bufs.
NPU_LOAD_IDLE = "NPU load:  Core0:  0%, Core1:  0%, Core2:  0%,\n"
NPU_POWER_OFF = "off\n"
NPU_CUR_FREQ = "1000000000\n"
DMC_CUR_FREQ = "528000000\n"
NPU_VOLT = "837500\n"
DMABUF_SIZE = "Total: 0 KiB\n"
DMABUF_PEAK = "Peak: 0 MiB\n"
DMABUF_DEV_EMPTY = "          DMABUF NAME             EXPORT                 SIZE:KiB AttachedDevices\n\n"
# The driver's format ("%2.d%%,") at 28, 100 and 5 percent.
NPU_LOAD_BUSY = "NPU load:  Core0: 28%, Core1:100%, Core2:  5%,\n"

PATHS = m.source_paths("npu-debugfs", "npu-devfreq", "dmc-devfreq", "dmabuf")
PER_SECOND = ("npu_load", "npu_power", "npu_cur_freq", "dmc_cur_freq")
ONCE = ("npu_volt", "dmabuf_size", "dmabuf_peak", "dmabuf_dev")


def dmabuf_row(name, exporter, kib, *devices):
    """A /proc/rk_dmabuf/dev row in rk_dmabuf_procfs.c's format."""
    return (f"ffffff8012345000 {name:<16.16} {exporter:<16.16} {kib:>10} KiB"
            + "".join(f" {device}" for device in devices) + "\n")


class Files:
    """read(path): each path's texts in turn, the last repeating; an exception instance is raised."""

    def __init__(self, files):
        self.files = {path: list(t) if isinstance(t, list) else [t] for path, t in files.items()}
        self.read_paths = []

    def __call__(self, path):
        self.read_paths.append(path)
        if path not in self.files:
            raise FileNotFoundError(2, "No such file or directory", path)
        texts = self.files[path]
        item = texts.pop(0) if len(texts) > 1 else texts[0]
        if isinstance(item, Exception):
            raise item
        return item


def idle_files(**overrides):
    """The idle node's files, with some replaced; None removes a file."""
    files = {
        PATHS["npu_load"]: NPU_LOAD_IDLE,
        PATHS["npu_power"]: NPU_POWER_OFF,
        PATHS["npu_cur_freq"]: NPU_CUR_FREQ,
        PATHS["dmc_cur_freq"]: DMC_CUR_FREQ,
        PATHS["npu_volt"]: NPU_VOLT,
        PATHS["dmabuf_size"]: DMABUF_SIZE,
        PATHS["dmabuf_peak"]: DMABUF_PEAK,
        PATHS["dmabuf_dev"]: DMABUF_DEV_EMPTY,
    }
    for key, value in overrides.items():
        if value is None:
            del files[PATHS[key]]
        else:
            files[PATHS[key]] = value
    return Files(files)


def series(text):
    """{'name{labels}': value} for every sample line of Prometheus text."""
    out = {}
    for line in text.splitlines():
        if line and not line.startswith("#"):
            key, value = line.rsplit(" ", 1)
            out[key] = float(value)
    return out


def no_sleep(_seconds):
    pass


def test_parse_npu_load_idle_line_read_on_a_node():
    assert m.parse_npu_load(NPU_LOAD_IDLE) == {0: 0, 1: 0, 2: 0}


def test_parse_npu_load_driver_format_with_three_digits_and_padding():
    assert m.parse_npu_load(NPU_LOAD_BUSY) == {0: 28, 1: 100, 2: 5}


def test_parse_npu_load_without_core_fields_raises():
    with pytest.raises(m.ParseError):
        m.parse_npu_load("garbage\n")


def test_parse_power_on_and_off_and_nothing_else():
    assert m.parse_power("on\n") is True
    assert m.parse_power(NPU_POWER_OFF) is False
    with pytest.raises(m.ParseError):
        m.parse_power("standby\n")


def test_parse_microvolts_read_on_a_node_and_an_errno_printed_unsigned():
    assert m.parse_microvolts(NPU_VOLT) == 837500
    with pytest.raises(m.ParseError):
        m.parse_microvolts("18446744073709551594\n")


def test_parse_dmabuf_size_and_peak():
    assert m.parse_dmabuf_total(DMABUF_SIZE) == 0
    assert m.parse_dmabuf_peak(DMABUF_PEAK) == 0
    assert m.parse_dmabuf_total("Total: 2048 KiB\n") == 2048 * 1024
    assert m.parse_dmabuf_peak("Peak: 3 MiB\n") == 3 * 1024 * 1024
    with pytest.raises(m.ParseError):
        m.parse_dmabuf_total("Total: 2048 MiB\n")


def test_parse_dmabuf_dev_empty_table_read_on_a_node():
    assert m.parse_dmabuf_dev(DMABUF_DEV_EMPTY) == {}


def test_parse_dmabuf_dev_sums_by_exporter_including_an_unnamed_buffer():
    text = (DMABUF_DEV_EMPTY
            + dmabuf_row("rknn", "rknpu", 2048, "fdab0000.npu")
            + dmabuf_row("", "rknpu", 1024)
            + dmabuf_row("vdec", "system", 512, "fdc38100.rkvdec-core"))
    assert m.parse_dmabuf_dev(text) == {"rknpu": 3072 * 1024, "system": 512 * 1024}


def test_source_paths_never_name_the_files_that_are_not_passive():
    avoided = ("npu-debugfs/freq", "npu-devfreq/load", "dmc-devfreq/load", "dmabuf/sgt")
    assert not [path for path in PATHS.values() if path.endswith(avoided)]


def test_collect_averages_the_per_second_sources_and_sleeps_between_reads():
    files = idle_files(
        npu_load=[NPU_LOAD_BUSY, NPU_LOAD_IDLE, NPU_LOAD_BUSY],
        npu_power=["off\n", "on\n", "on\n"],
        dmc_cur_freq=["528000000\n", "528000000\n", "2112000000\n"],
    )
    sleeps = []
    values, ok = m.collect(files, PATHS, reads=3, period=1.0, sleep=sleeps.append)
    assert all(ok.values())
    assert values["npu_load"] == pytest.approx({0: 56 / 300, 1: 200 / 300, 2: 10 / 300})
    assert values["npu_powered"] == pytest.approx(2 / 3)
    assert values["dmc_frequency"] == pytest.approx(1056e6)
    assert values["npu_frequency"] == pytest.approx(1e9)
    assert values["npu_voltage"] == pytest.approx(0.8375)
    assert sleeps == [1.0, 1.0]


def test_collect_reads_the_once_a_run_sources_once_and_nothing_else():
    files = idle_files()
    m.collect(files, PATHS, reads=3, period=0, sleep=no_sleep)
    assert [files.read_paths.count(PATHS[key]) for key in PER_SECOND] == [3, 3, 3, 3]
    assert [files.read_paths.count(PATHS[key]) for key in ONCE] == [1, 1, 1, 1]
    assert set(files.read_paths) <= set(PATHS.values())


def test_collect_a_missing_source_fails_alone():
    values, ok = m.collect(idle_files(npu_power=None), PATHS, reads=2, period=0, sleep=no_sleep)
    assert not ok["npu_power"]
    assert all(ok[source] for source in m.SOURCES if source != "npu_power")
    assert values["npu_powered"] is None


def test_collect_an_errno_voltage_fails_npu_voltage_alone():
    values, ok = m.collect(idle_files(npu_volt="18446744073709551594\n"), PATHS, reads=1, period=0,
                           sleep=no_sleep)
    assert not ok["npu_voltage"]
    assert values["npu_voltage"] is None
    assert ok["npu_load"] and ok["dmabuf"]


def test_render_an_idle_node():
    out = m.render(*m.collect(idle_files(), PATHS, reads=2, period=0, sleep=no_sleep))
    s = series(out)
    assert s['rockchip_npu_load_ratio{core="0"}'] == 0
    assert s["rockchip_npu_powered_ratio"] == 0
    assert s["rockchip_npu_frequency_hertz"] == 1e9
    assert s["rockchip_npu_voltage_volts"] == pytest.approx(0.8375)
    assert s["rockchip_dmc_frequency_hertz"] == 528e6
    assert s["rockchip_dmabuf_bytes"] == 0
    assert s["rockchip_dmabuf_peak_bytes"] == 0
    assert not [key for key in s if key.startswith("rockchip_dmabuf_exporter_bytes")]
    assert [s[f'rockchip_metrics_read_success{{source="{x}"}}'] for x in m.SOURCES] == [1] * 6
    assert out.endswith("\n")


def test_render_failed_sources_report_zero_and_drop_their_samples():
    out = m.render(*m.collect(Files({}), PATHS, reads=2, period=0, sleep=no_sleep))
    s = series(out)
    assert [s[f'rockchip_metrics_read_success{{source="{x}"}}'] for x in m.SOURCES] == [0] * 6
    assert [key for key in s if not key.startswith("rockchip_metrics_read_success")] == []


def test_render_escapes_label_values():
    values = dict.fromkeys(("npu_powered", "npu_frequency", "dmc_frequency", "npu_voltage",
                            "dmabuf_total", "dmabuf_peak"))
    values.update(npu_load={}, dmabuf_by_exporter={'a"b\\c': 1024})
    out = m.render(values, dict.fromkeys(m.SOURCES, True))
    assert 'rockchip_dmabuf_exporter_bytes{exporter="a\\"b\\\\c"} 1024' in out.splitlines()


def test_main_end_to_end_on_files_read_on_a_node(tmp_path, capsys):
    dirs = {name: tmp_path / name for name in ("rknpu", "npu-devfreq", "dmc", "rk_dmabuf")}
    for directory in dirs.values():
        directory.mkdir()
    (dirs["rknpu"] / "load").write_text(NPU_LOAD_IDLE)
    (dirs["rknpu"] / "power").write_text(NPU_POWER_OFF)
    (dirs["rknpu"] / "volt").write_text(NPU_VOLT)
    (dirs["npu-devfreq"] / "cur_freq").write_text(NPU_CUR_FREQ)
    (dirs["dmc"] / "cur_freq").write_text(DMC_CUR_FREQ)
    (dirs["rk_dmabuf"] / "size").write_text(DMABUF_SIZE)
    (dirs["rk_dmabuf"] / "peak").write_text(DMABUF_PEAK)
    (dirs["rk_dmabuf"] / "dev").write_text(DMABUF_DEV_EMPTY)
    argv = ["--npu-debugfs", str(dirs["rknpu"]), "--npu-devfreq", str(dirs["npu-devfreq"]),
            "--dmc-devfreq", str(dirs["dmc"]), "--dmabuf", str(dirs["rk_dmabuf"]),
            "--reads", "2", "--period", "0"]
    assert m.main(argv) == 0
    s = series(capsys.readouterr().out)
    assert s["rockchip_npu_powered_ratio"] == 0
    assert s["rockchip_dmc_frequency_hertz"] == 528e6
    assert [s[f'rockchip_metrics_read_success{{source="{x}"}}'] for x in m.SOURCES] == [1] * 6


def test_main_with_missing_directories_exits_zero_and_reports_failure(tmp_path, capsys):
    missing = str(tmp_path / "absent")
    argv = ["--npu-debugfs", missing, "--npu-devfreq", missing, "--dmc-devfreq", missing,
            "--dmabuf", missing, "--reads", "1", "--period", "0"]
    assert m.main(argv) == 0
    captured = capsys.readouterr()
    s = series(captured.out)
    assert [s[f'rockchip_metrics_read_success{{source="{x}"}}'] for x in m.SOURCES] == [0] * 6
    assert "No such file" in captured.err
