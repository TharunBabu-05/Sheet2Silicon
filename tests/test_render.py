import re
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import ROOT, field, register

from sheet2silicon.render import RenderError, comment_text, render_all
from sheet2silicon.validate import validate

GCC = shutil.which("gcc")
GXX = shutil.which("g++")
C_FLAGS = ["-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror"]


def _render(raw: dict) -> dict[str, str]:
    reg_map, report = validate(raw)
    assert report.errors == []
    return render_all(reg_map, source="test.json")


def test_header_has_expected_macros(ads1115):
    header = _render(ads1115)["ads1115_regs.h"]
    for name, value in [
        ("ADS1115_REG_CONFIG_RESET", "0x8583u"),
        ("ADS1115_CONFIG_PGA_MSK", "0x0E00u"),
        ("ADS1115_CONFIG_DR_SPS_860", "0x7u"),
        ("ADS1115_I2C_ADDR_3", "0x4Bu"),
    ]:
        assert re.search(rf"^#define {name} +{value}\b", header, re.MULTILINE), name


def test_comments_cannot_break_out(little_endian):
    header = _render(little_endian)["testdev_regs.h"]
    body = header.split("*/", 1)[1]  # skip the file banner
    assert "with * / and ? ? that" in body
    assert "+/-10 uA" in header
    assert "RESERVED [3:0]: reserved" in header
    assert "TESTDEV_CMD_RESERVED" not in header


def test_comment_text_is_ascii():
    assert comment_text("a */ b /* c ??= d\n e ±") == "a * / b / * c ? ?= d e +/-"


def test_clashing_macro_names_are_rejected(ads1115):
    # Field "MUX_AIN0" with a value named "GND" would reuse ADS1115_CONFIG_MUX_AIN0_GND.
    config = register(ads1115, "CONFIG")
    config["fields"].append({
        "name": "MUX_AIN0", "msb": 4, "lsb": 4, "access": "RW", "reset_value": "unknown",
        "description": "", "values": [{"name": "GND", "value": "0x0", "description": ""}],
    })
    config["fields"] = [f for f in config["fields"] if f["name"] != "COMP_MODE"]
    reg_map, report = validate(ads1115)
    assert report.errors == []
    with pytest.raises(RenderError, match="ADS1115_CONFIG_MUX_AIN0_GND"):
        render_all(reg_map, source="test.json")


def test_spi_device_gets_header_only(ads1115):
    ads1115["device"]["bus"] = "spi"
    assert sorted(_render(ads1115)) == ["ads1115_regs.h"]


def test_device_name_starting_with_digit(ads1115):
    ads1115["device"]["name"] = "24LC256"
    files = _render(ads1115)
    assert "dev_24lc256.c" in files
    assert "#define DEV_24LC256_REG_CONFIG" in files["dev_24lc256_regs.h"]


def _build_and_run(files: dict[str, str], harness: str, tmp_path: Path, *flags: str) -> None:
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    c_files = [str(tmp_path / n) for n in files if n.endswith(".c")]
    exe = tmp_path / "harness.exe"
    subprocess.run(
        [GCC, *C_FLAGS, *flags, "-I", str(tmp_path), str(ROOT / "tests" / "c" / harness), *c_files, "-o", str(exe)],
        check=True, capture_output=True, text=True,
    )
    run = subprocess.run([str(exe)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.strip() == "ok"


@pytest.mark.skipif(GCC is None, reason="gcc not installed")
def test_ads1115_driver_compiles_and_behaves(ads1115, tmp_path):
    _build_and_run(_render(ads1115), "test_ads1115.c", tmp_path)


@pytest.mark.skipif(GCC is None, reason="gcc not installed")
def test_little_endian_16bit_address_driver(little_endian, tmp_path):
    _build_and_run(_render(little_endian), "test_little_endian.c", tmp_path)


@pytest.mark.skipif(GCC is None, reason="gcc not installed")
def test_8bit_device_compiles(ads1115, tmp_path):
    for reg in ads1115["registers"]:
        reg["width_bits"] = 8
        reg["reset_value"] = "unknown"
        reg["fields"] = []
    files = _render(ads1115)
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    subprocess.run([GCC, *C_FLAGS, "-c", str(tmp_path / "ads1115.c"), "-o", str(tmp_path / "a.o")],
                   check=True, capture_output=True, text=True)
    assert "typedef uint8_t ads1115_reg_t;" in files["ads1115.h"]


@pytest.mark.skipif(GXX is None, reason="g++ not installed")
def test_headers_compile_as_cpp(ads1115, tmp_path):
    for name, text in _render(ads1115).items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    (tmp_path / "use.cpp").write_text(
        '#include "ads1115.h"\n'
        "static int w(void *, uint8_t, const uint8_t *, size_t) { return 0; }\n"
        "static int wr(void *, uint8_t, const uint8_t *, size_t, uint8_t *, size_t) { return 0; }\n"
        "int main() { ads1115_dev_t d = { ADS1115_I2C_ADDR_0, w, wr, nullptr };\n"
        "  uint16_t cfg = ADS1115_CONFIG_MUX_SET(ADS1115_CONFIG_MUX_AIN0_GND);\n"
        "  return ads1115_write_reg(&d, ADS1115_REG_CONFIG, cfg); }\n",
        encoding="utf-8",
    )
    subprocess.run([GXX, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", str(tmp_path / "use.cpp")],
                   check=True, capture_output=True, text=True)


def test_committed_example_output_is_current(ads1115):
    """examples/ads1115/generated must match what the current code produces."""
    reg_map, _ = validate(ads1115)
    generated = ROOT / "examples" / "ads1115" / "generated"
    for name, text in render_all(reg_map, source="regmap.json").items():
        assert (generated / name).read_text(encoding="utf-8") == text, f"regenerate {name}"
