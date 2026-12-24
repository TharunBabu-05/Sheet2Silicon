from conftest import field, register

from sheet2silicon.validate import bit_ranges, c_ident, to_json, validate


def test_hand_checked_ads1115_map_is_clean(ads1115):
    reg_map, report = validate(ads1115)
    assert report.errors == []
    assert report.warnings == []
    assert [r.name for r in reg_map.registers] == ["CONVERSION", "CONFIG", "LO_THRESH", "HI_THRESH"]
    config = reg_map.registers[1]
    assert config.reset == 0x8583
    assert [f.name for f in config.fields][:3] == ["OS", "MUX", "PGA"]


def test_round_trip_keeps_the_map(ads1115):
    reg_map, _ = validate(ads1115)
    assert to_json(reg_map) == ads1115


def test_overlapping_fields_are_an_error(ads1115):
    field(ads1115, "CONFIG", "MUX")["lsb"] = 11  # now 14:11, overlaps PGA 11:9
    _, report = validate(ads1115)
    assert any("overlap" in e and "PGA" in e for e in report.errors)


def test_field_outside_register_is_an_error(ads1115):
    field(ads1115, "CONFIG", "OS")["msb"] = 16
    field(ads1115, "CONFIG", "OS")["lsb"] = 16
    _, report = validate(ads1115)
    assert any("outside a 16-bit register" in e for e in report.errors)


def test_reset_contradiction_is_an_error(ads1115):
    field(ads1115, "CONFIG", "DR")["reset_value"] = "0x5"
    _, report = validate(ads1115)
    assert any("CONFIG.DR" in e and "disagrees" in e for e in report.errors)


def test_value_wider_than_field_is_an_error(ads1115):
    field(ads1115, "CONFIG", "MODE")["values"].append({"name": "BAD", "value": "0x2", "description": ""})
    _, report = validate(ads1115)
    assert any("does not fit in the 1-bit field" in e for e in report.errors)


def test_duplicate_address_and_name_are_errors(ads1115):
    register(ads1115, "HI_THRESH")["address"] = "0x02"
    register(ads1115, "HI_THRESH")["name"] = "lo thresh"
    _, report = validate(ads1115)
    assert any("also used by LO_THRESH" in e for e in report.errors)
    assert any("used twice" in e for e in report.errors)


def test_address_must_fit_address_width(ads1115):
    register(ads1115, "HI_THRESH")["address"] = "0x103"
    _, report = validate(ads1115)
    assert any("does not fit in 8-bit register addresses" in e for e in report.errors)


def test_bad_types_are_reported_not_raised(ads1115):
    register(ads1115, "CONFIG")["width_bits"] = "16"
    register(ads1115, "CONVERSION")["address"] = "zero"
    reg_map, report = validate(ads1115)
    assert reg_map is not None
    assert any("CONFIG.width_bits" in e for e in report.errors)
    assert any("CONVERSION.address" in e for e in report.errors)


def test_unusable_structure_returns_no_map():
    reg_map, report = validate({"device": {}, "registers": []})
    assert reg_map is None
    assert report.errors


def test_uncovered_bits_are_a_warning(ads1115):
    config = register(ads1115, "CONFIG")
    config["fields"] = [f for f in config["fields"] if f["name"] not in ("COMP_LAT", "COMP_QUE")]
    _, report = validate(ads1115)
    assert report.errors == []
    assert any("bits 2:0 are not described" in w for w in report.warnings)


def test_reset_is_composed_from_fields_when_missing(ads1115):
    register(ads1115, "CONFIG")["reset_value"] = "unknown"
    reg_map, report = validate(ads1115)
    assert report.errors == []
    assert reg_map.registers[1].reset == 0x8583
    assert any("composed 0x8583" in w for w in report.warnings)


def test_repeated_value_names_are_renamed(ads1115):
    pga = field(ads1115, "CONFIG", "PGA")
    for value in pga["values"]:
        if value["value"] in ("0x6", "0x7"):
            value["name"] = "FSR 0.256V"
    reg_map, report = validate(ads1115)
    assert report.errors == []
    idents = [v.ident for v in reg_map.registers[1].fields[2].values]
    assert idents[-3:] == ["FSR_0_256V", "FSR_0_256V_6", "FSR_0_256V_7"]
    assert sum("name repeats" in w for w in report.warnings) == 2


def test_value_named_like_a_macro_suffix_is_renamed(ads1115):
    field(ads1115, "CONFIG", "MODE")["values"][0]["name"] = "SET"
    reg_map, report = validate(ads1115)
    assert reg_map.registers[1].fields[3].values[0].ident == "SET_V"
    assert any("renamed to SET_V" in w for w in report.warnings)


def test_unknown_byte_order_defaults_to_big_with_warning(ads1115):
    ads1115["device"]["byte_order"] = "unknown"
    reg_map, report = validate(ads1115)
    assert reg_map.device.byte_order == "big"
    assert any("assuming big-endian" in w for w in report.warnings)


def test_null_reset_means_unknown(ads1115):
    register(ads1115, "CONVERSION")["reset_value"] = None
    field(ads1115, "CONVERSION", "D")["reset_value"] = None
    field(ads1115, "CONFIG", "OS")["reset_value"] = None
    reg_map, report = validate(ads1115)
    assert report.errors == []
    assert reg_map.registers[0].reset is None
    assert reg_map.registers[1].fields[0].reset is None


def test_malformed_model_output_reports_errors_without_raising():
    junk = {"device": {"name": "X", "bus": "i2c", "register_address_bits": "8", "byte_order": 7},
            "registers": [None, "CONFIG", {"name": 5, "fields": "none"}], "uncertainties": "n/a"}
    reg_map, report = validate(junk)
    assert reg_map is None
    assert report.errors


def test_reserved_fields_may_repeat(little_endian):
    cmd = register(little_endian, "CMD")
    cmd["fields"][1]["msb"] = 3
    cmd["fields"][1]["lsb"] = 2
    cmd["fields"].append(dict(cmd["fields"][1], msb=1, lsb=0))
    _, report = validate(little_endian)
    assert report.errors == []


def test_helpers():
    assert c_ident("Lo_thresh") == "LO_THRESH"
    assert c_ident("±0.256 V") == "0_256_V"
    assert bit_ranges(0b11110010) == "7:4, 1"
    assert bit_ranges(0) == ""
