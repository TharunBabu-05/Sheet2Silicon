from conftest import field, register

from sheet2silicon.compare import compare, format_comparison
from sheet2silicon.validate import validate


def _map(raw):
    reg_map, _ = validate(raw)
    return reg_map


def test_identical_maps_score_full(ads1115):
    result = compare(_map(ads1115), _map(ads1115))
    assert result.registers_matched == 4
    assert result.fields_matched == result.fields_expected == 12
    assert result.values_matched == result.values_expected
    assert result.attributes_correct == result.attributes_checked
    assert "No differences." in format_comparison(result)


def test_mistakes_are_counted(ads1115):
    import copy

    actual = copy.deepcopy(ads1115)
    actual["registers"] = [r for r in actual["registers"] if r["name"] != "HI_THRESH"]
    register(actual, "CONFIG")["reset_value"] = "0x8483"
    field(actual, "CONFIG", "DR")["values"] = field(actual, "CONFIG", "DR")["values"][:6]
    field(actual, "CONFIG", "MODE")["name"] = "OPERATING_MODE"

    result = compare(_map(ads1115), _map(actual))
    assert result.registers_matched == 3
    assert result.fields_matched == 11
    assert result.values_matched == result.values_expected - 2
    text = format_comparison(result)
    assert "missing register HI_THRESH at 0x03" in text
    assert "CONFIG reset: expected 0x8583, got 0x8483" in text
    assert "CONFIG.MODE name: expected MODE, got OPERATING_MODE" in text
    assert "CONFIG.DR: missing value SPS_475 (0x6)" in text
