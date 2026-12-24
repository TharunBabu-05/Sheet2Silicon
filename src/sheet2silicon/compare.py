"""Score an extracted register map against a hand-checked one.

Registers are matched by address and fields by bit range, so a field the model
named differently still counts as found, and the name difference is reported.
Field values (enumerations) are scored by raw value.
"""

from dataclasses import dataclass, field

from .validate import RegisterMap


@dataclass
class Comparison:
    registers_expected: int = 0
    registers_found: int = 0
    registers_matched: int = 0
    fields_expected: int = 0
    fields_found: int = 0
    fields_matched: int = 0
    values_expected: int = 0
    values_matched: int = 0
    commands_expected: int = 0
    commands_found: int = 0
    commands_matched: int = 0
    attributes_checked: int = 0
    attributes_correct: int = 0
    differences: list[str] = field(default_factory=list)


def _ratio(part: int, whole: int) -> str:
    return "n/a" if whole == 0 else f"{100 * part / whole:.0f}%"


def _bits(msb: int, lsb: int) -> str:
    return f"[{msb}]" if msb == lsb else f"[{msb}:{lsb}]"


def compare(expected: RegisterMap, actual: RegisterMap) -> Comparison:
    result = Comparison()
    exp_regs = {r.address: r for r in expected.registers}
    act_regs = {r.address: r for r in actual.registers}
    result.registers_expected = len(exp_regs)
    result.registers_found = len(act_regs)
    result.fields_expected = sum(1 for r in expected.registers for f in r.fields if not f.reserved)
    result.fields_found = sum(1 for r in actual.registers for f in r.fields if not f.reserved)
    result.values_expected = sum(len(f.values) for r in expected.registers for f in r.fields)

    def check(label: str, want, got) -> None:
        result.attributes_checked += 1
        if want == got:
            result.attributes_correct += 1
        else:
            result.differences.append(f"{label}: expected {want}, got {got}")

    def hexed(value: int | None) -> str:
        return "unknown" if value is None else f"0x{value:X}"

    for address in sorted(exp_regs.keys() - act_regs.keys()):
        result.differences.append(f"missing register {exp_regs[address].name} at 0x{address:02X}")
    for address in sorted(act_regs.keys() - exp_regs.keys()):
        result.differences.append(f"extra register {act_regs[address].name} at 0x{address:02X}")

    for address in sorted(exp_regs.keys() & act_regs.keys()):
        want, got = exp_regs[address], act_regs[address]
        result.registers_matched += 1
        label = want.name
        check(f"{label} name", want.ident, got.ident)
        check(f"{label} width", want.width_bits, got.width_bits)
        check(f"{label} access", want.access, got.access)
        check(f"{label} reset", hexed(want.reset), hexed(got.reset))

        exp_fields = {(f.msb, f.lsb): f for f in want.fields if not f.reserved}
        act_fields = {(f.msb, f.lsb): f for f in got.fields if not f.reserved}
        for bits in sorted(exp_fields.keys() - act_fields.keys(), reverse=True):
            result.differences.append(f"{label}: missing field {exp_fields[bits].name} {_bits(*bits)}")
        for bits in sorted(act_fields.keys() - exp_fields.keys(), reverse=True):
            result.differences.append(f"{label}: extra field {act_fields[bits].name} {_bits(*bits)}")

        for bits in sorted(exp_fields.keys() & act_fields.keys(), reverse=True):
            fw, fg = exp_fields[bits], act_fields[bits]
            result.fields_matched += 1
            flabel = f"{label}.{fw.name}"
            check(f"{flabel} name", fw.ident, fg.ident)
            check(f"{flabel} access", fw.access, fg.access)
            check(f"{flabel} reset", hexed(fw.reset), hexed(fg.reset))

            got_values = {v.value for v in fg.values}
            for value in fw.values:
                if value.value in got_values:
                    result.values_matched += 1
                else:
                    result.differences.append(f"{flabel}: missing value {value.name} (0x{value.value:X})")
            for value in sorted(got_values - {v.value for v in fw.values}):
                result.differences.append(f"{flabel}: extra value 0x{value:X}")

    exp_cmds = {c.opcode: c for c in expected.commands}
    act_cmds = {c.opcode: c for c in actual.commands}
    result.commands_expected = len(exp_cmds)
    result.commands_found = len(act_cmds)
    for opcode in sorted(exp_cmds.keys() - act_cmds.keys()):
        result.differences.append(f"missing command {exp_cmds[opcode].name} (0x{opcode:02X})")
    for opcode in sorted(act_cmds.keys() - exp_cmds.keys()):
        result.differences.append(f"extra command {act_cmds[opcode].name} (0x{opcode:02X})")
    for opcode in sorted(exp_cmds.keys() & act_cmds.keys()):
        want, got = exp_cmds[opcode], act_cmds[opcode]
        result.commands_matched += 1
        check(f"{want.name} name", want.ident, got.ident)
        check(f"{want.name} argument count", len(want.args), len(got.args))

    return result


def format_comparison(c: Comparison) -> str:
    lines = [
        f"Registers  found {c.registers_matched}/{c.registers_expected} ({_ratio(c.registers_matched, c.registers_expected)} recall), "
        f"{c.registers_found - c.registers_matched} extra",
        f"Fields     found {c.fields_matched}/{c.fields_expected} ({_ratio(c.fields_matched, c.fields_expected)} recall), "
        f"precision {_ratio(c.fields_matched, c.fields_found)}",
        f"Values     found {c.values_matched}/{c.values_expected} ({_ratio(c.values_matched, c.values_expected)})",
        *([f"Commands   found {c.commands_matched}/{c.commands_expected} "
           f"({_ratio(c.commands_matched, c.commands_expected)} recall), {c.commands_found - c.commands_matched} extra"]
          if c.commands_expected or c.commands_found else []),
        f"Attributes correct {c.attributes_correct}/{c.attributes_checked} "
        f"({_ratio(c.attributes_correct, c.attributes_checked)}) for matched registers and fields",
    ]
    if c.differences:
        lines.append("")
        lines.append("Differences:")
        lines += [f"  - {d}" for d in c.differences]
    else:
        lines.append("")
        lines.append("No differences.")
    return "\n".join(lines)
