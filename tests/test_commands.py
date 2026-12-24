import shutil
import subprocess

import pytest
from conftest import ROOT

from sheet2silicon.compare import compare, format_comparison
from sheet2silicon.pipeline import build
from sheet2silicon.render import render_all
from sheet2silicon.validate import to_json, validate

GCC = shutil.which("gcc")
GXX = shutil.which("g++")
C_FLAGS = ["-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror"]


def command(raw: dict, name: str) -> dict:
    return next(c for c in raw["commands"] if c["name"] == name)


def _render(raw: dict) -> dict[str, str]:
    reg_map, report = validate(raw)
    assert report.errors == []
    return render_all(reg_map, source="test.json")


def test_hand_checked_map_is_clean(ssd1306):
    reg_map, report = validate(ssd1306)
    assert report.errors == [] and report.warnings == []
    assert reg_map.is_command_device
    assert len(reg_map.commands) == 22
    assert reg_map.device.control_command == 0x00 and reg_map.device.control_data == 0x40


def test_round_trip_keeps_the_map(ssd1306):
    reg_map, _ = validate(ssd1306)
    ssd1306["commands"].sort(key=lambda c: int(c["opcode"], 16))  # the checked map is sorted by opcode
    assert to_json(reg_map) == ssd1306


def test_generates_command_files_only(ssd1306):
    assert sorted(_render(ssd1306)) == ["ssd1306.c", "ssd1306.h", "ssd1306_cmds.h"]


def test_wrappers_have_typed_named_parameters(ssd1306):
    header = _render(ssd1306)["ssd1306.h"]
    assert "int ssd1306_cmd_set_column_address(const ssd1306_dev_t *dev, uint8_t start, uint8_t end);" in header
    assert "int ssd1306_cmd_display_on(const ssd1306_dev_t *dev);" in header


def test_duplicate_opcode_and_name_are_errors(ssd1306):
    command(ssd1306, "DISPLAY_ON")["opcode"] = "0xAE"
    command(ssd1306, "NOP")["name"] = "display off"
    _, report = validate(ssd1306)
    assert any("opcode 0xAE is also used by" in e for e in report.errors)
    assert any("command name is used twice" in e for e in report.errors)


def test_bad_opcode_and_too_many_args(ssd1306):
    command(ssd1306, "NOP")["opcode"] = "0x1E3"
    command(ssd1306, "DISPLAY_ON")["args"] = [{"name": f"a{i}", "description": ""} for i in range(9)]
    _, report = validate(ssd1306)
    assert any("NOP.opcode" in e and "one byte" in e for e in report.errors)
    assert any("DISPLAY_ON.args" in e and "up to 8" in e for e in report.errors)


def test_argument_names_become_safe_c_identifiers(ssd1306):
    cmd = command(ssd1306, "SET_COLUMN_ADDRESS")
    cmd["args"] = [{"name": "int", "description": ""}, {"name": "int", "description": ""},
                   {"name": "A[7:0]", "description": ""}, {"name": "", "description": ""},
                   {"name": "2nd value", "description": ""}]
    reg_map, report = validate(ssd1306)
    assert report.errors == []
    assert [a.ident for a in next(c for c in reg_map.commands if c.name == "SET_COLUMN_ADDRESS").args] == [
        "int_", "int__", "a_7_0", "arg4", "a_2nd_value"]


def test_control_bytes_default_with_a_warning(ssd1306):
    ssd1306["device"]["control_byte_command"] = "unknown"
    del ssd1306["device"]["control_byte_data"]
    reg_map, report = validate(ssd1306)
    assert report.errors == []
    assert (reg_map.device.control_command, reg_map.device.control_data) == (0x00, 0x40)
    assert sum("assuming" in w for w in report.warnings) == 2


def test_mixing_registers_and_commands_is_an_error(ssd1306, ads1115):
    ssd1306["registers"] = ads1115["registers"]
    _, report = validate(ssd1306)
    assert any("both registers and commands" in e for e in report.errors)


def test_empty_map_is_unusable(ssd1306):
    ssd1306["commands"] = []
    reg_map, report = validate(ssd1306)
    assert reg_map is None
    assert any("no registers and no commands" in e for e in report.errors)


def test_spi_command_device_gets_header_only(ssd1306):
    ssd1306["device"]["bus"] = "spi"
    assert sorted(_render(ssd1306)) == ["ssd1306_cmds.h"]


def test_pipeline_report_lists_commands(ssd1306):
    result = build(ssd1306, source="regmap.json")
    assert result.status == "generated"
    assert "## Commands" in result.files["report.md"]
    assert "| 0x21 | SET_COLUMN_ADDRESS | start, end |" in result.files["report.md"]
    assert "## Registers" not in result.files["report.md"]


def test_compare_scores_commands(ssd1306):
    import copy

    actual = copy.deepcopy(ssd1306)
    actual["commands"] = [c for c in actual["commands"] if c["name"] != "NOP"]
    command(actual, "SET_PAGE_ADDRESS")["args"].pop()
    actual["commands"].append({"name": "SCROLL", "opcode": "0x2E", "args": [], "description": "", "source_page": 0})
    text = format_comparison(compare(validate(ssd1306)[0], validate(actual)[0]))
    assert "Commands   found 21/22 (95% recall), 1 extra" in text
    assert "missing command NOP (0xE3)" in text
    assert "extra command SCROLL (0x2E)" in text
    assert "SET_PAGE_ADDRESS argument count: expected 2, got 1" in text


def _write(files, tmp_path):
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")


@pytest.mark.skipif(GCC is None, reason="gcc not installed")
@pytest.mark.parametrize("flags", [[], ["-DSSD1306_MAX_CHUNK=7u"], ["-DSSD1306_MAX_CHUNK=1u"]])
def test_driver_talks_ssd1306_protocol(ssd1306, tmp_path, flags):
    """An emulator of the chip's I2C protocol checks framing, argument counts and chunking."""
    _write(_render(ssd1306), tmp_path)
    exe = tmp_path / "h.exe"
    subprocess.run([GCC, *C_FLAGS, *flags, "-I", str(tmp_path), str(ROOT / "tests" / "c" / "test_ssd1306.c"),
                    str(tmp_path / "ssd1306.c"), "-o", str(exe)], check=True, capture_output=True, text=True)
    run = subprocess.run([str(exe)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.strip() == "ok"


@pytest.mark.skipif(GCC is None, reason="gcc not installed")
def test_emulator_catches_a_wrong_argument_count(ssd1306, tmp_path):
    """If the map says SET_CONTRAST takes no argument, the emulator must flag the traffic."""
    command(ssd1306, "SET_CONTRAST")["args"] = []
    _write(_render(ssd1306), tmp_path)
    source = (ROOT / "tests" / "c" / "test_ssd1306.c").read_text(encoding="utf-8")
    source = source.replace("ssd1306_cmd_set_contrast(&dev, 0xCF)", "ssd1306_cmd_set_contrast(&dev)")
    (tmp_path / "harness.c").write_text(source, encoding="utf-8")
    exe = tmp_path / "h.exe"
    subprocess.run([GCC, "-std=c99", "-I", str(tmp_path), str(tmp_path / "harness.c"),
                    str(tmp_path / "ssd1306.c"), "-o", str(exe)], check=True, capture_output=True, text=True)
    run = subprocess.run([str(exe)], capture_output=True, text=True)
    assert run.returncode != 0


@pytest.mark.skipif(GXX is None, reason="g++ not installed")
def test_command_headers_compile_as_cpp(ssd1306, tmp_path):
    _write(_render(ssd1306), tmp_path)
    (tmp_path / "use.cpp").write_text(
        '#include "ssd1306.h"\n'
        "static int w(void *, uint8_t, const uint8_t *, size_t) { return 0; }\n"
        "int main() { ssd1306_dev_t d = { SSD1306_I2C_ADDR_0, w, nullptr };\n"
        "  return ssd1306_cmd_set_contrast(&d, 0x7F); }\n", encoding="utf-8")
    subprocess.run([GXX, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", str(tmp_path / "use.cpp")],
                   check=True, capture_output=True, text=True)


def test_committed_example_output_is_current(ssd1306):
    reg_map, _ = validate(ssd1306)
    generated = ROOT / "examples" / "ssd1306" / "generated"
    for name, text in render_all(reg_map, source="regmap.json").items():
        assert (generated / name).read_text(encoding="utf-8") == text, f"regenerate {name}"
