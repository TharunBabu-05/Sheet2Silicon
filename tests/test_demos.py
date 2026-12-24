"""The demo sketches cannot run on a PC, so check them as far as a PC can:
the shared drawing code is run on the host, and each sketch is compiled against a stub of the Arduino API."""

import shutil
import subprocess

import pytest
from conftest import ROOT

from sheet2silicon.render import render_all
from sheet2silicon.validate import validate

GCC = shutil.which("gcc")
GXX = shutil.which("g++")

ARDUINO_STUB = """\
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
class TwoWire {
public:
  bool begin();
  bool begin(int sda, int scl);
  void setClock(uint32_t hz);
  void beginTransmission(uint8_t address);
  size_t write(const uint8_t *data, size_t len);
  uint8_t endTransmission(bool sendStop);
  size_t requestFrom(uint8_t address, size_t len, bool stopBit);
  int read();
};
extern TwoWire Wire;
struct HardwareSerial {
  void begin(unsigned long baud);
  void println(const char *text);
  int printf(const char *format, ...) __attribute__((format(printf, 2, 3)));
};
extern HardwareSerial Serial;
void delay(unsigned long ms);
"""


@pytest.mark.skipif(GCC is None, reason="gcc not installed")
def test_text_rendering_on_the_host(tmp_path):
    exe = tmp_path / "gfx.exe"
    subprocess.run([GCC, "-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                    str(ROOT / "tests" / "c" / "test_oled_gfx.c"), "-o", str(exe)],
                   check=True, capture_output=True, text=True)
    run = subprocess.run([str(exe)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout
    assert run.stdout.strip().endswith("ok")


def _compile_sketch(example: str, regmap, tmp_path):
    work = tmp_path / example
    work.mkdir()
    reg_map, report = validate(regmap)
    assert report.errors == []
    for name, text in render_all(reg_map, source="regmap.json").items():
        (work / name).write_text(text, encoding="utf-8")
    demo = ROOT / "examples" / example / "esp32_demo"
    for path in demo.iterdir():
        if path.suffix in (".h", ".c"):
            shutil.copy(path, work)
    shutil.copy(demo / "esp32_demo.ino", work / "sketch.cpp")
    (work / "Wire.h").write_text(ARDUINO_STUB, encoding="utf-8")
    subprocess.run([GXX, "-std=gnu++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(work),
                    str(work / "sketch.cpp")], check=True, capture_output=True, text=True)


@pytest.mark.skipif(GXX is None, reason="g++ not installed")
def test_ads1115_sketch_compiles(ads1115, tmp_path):
    _compile_sketch("ads1115", ads1115, tmp_path)


@pytest.mark.skipif(GXX is None, reason="g++ not installed")
def test_ssd1306_sketch_compiles(ssd1306, tmp_path):
    _compile_sketch("ssd1306", ssd1306, tmp_path)
