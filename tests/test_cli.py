import json
import shutil

from conftest import ADS1115_JSON

from sheet2silicon.cli import main


def test_render_writes_files(tmp_path, capsys):
    assert main(["render", str(ADS1115_JSON), "--out", str(tmp_path)]) == 0
    assert (tmp_path / "ads1115.c").exists()
    assert "generated: 0 errors" in capsys.readouterr().out


def test_render_in_place_does_not_rewrite_input(tmp_path, ads1115):
    ads1115["registers"][0]["address"] = "0x0"  # valid, but not in normalized form
    path = tmp_path / "regmap.json"
    text = json.dumps(ads1115)
    path.write_text(text, encoding="utf-8")
    assert main(["render", str(path)]) == 0
    assert path.read_text(encoding="utf-8") == text
    assert (tmp_path / "ads1115_regs.h").exists()


def test_render_blocked_exit_code(tmp_path, ads1115):
    ads1115["registers"][1]["fields"][1]["lsb"] = 11
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(ads1115), encoding="utf-8")
    assert main(["render", str(path), "--out", str(tmp_path / "out")]) == 2
    assert not (tmp_path / "out" / "ads1115.c").exists()


def test_flawed_example_is_blocked(tmp_path, capsys):
    """examples/ads1115/flawed_regmap.json has three planted mistakes; the README shows this output."""
    flawed = ADS1115_JSON.parent / "flawed_regmap.json"
    assert main(["render", str(flawed), "--out", str(tmp_path)]) == 2
    out = capsys.readouterr().out
    assert "blocked: 2 errors, 1 warning" in out
    assert "CONFIG.PGA: bits 11:9 overlap MUX (14:11)" in out
    assert "CONFIG.DR: field reset 0x5 disagrees with register reset 0x8583" in out
    assert "CONFIG: bit 2 is not described by any field" in out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["regmap.json", "report.md"]


def test_compare(tmp_path, capsys):
    copy = tmp_path / "copy.json"
    shutil.copy(ADS1115_JSON, copy)
    assert main(["compare", str(ADS1115_JSON), str(copy)]) == 0
    assert "Registers  found 4/4 (100% recall)" in capsys.readouterr().out
