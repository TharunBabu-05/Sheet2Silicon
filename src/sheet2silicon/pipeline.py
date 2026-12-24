"""Validate a register map, generate the C files and write a review report.

Shared by the command-line tool and the Lambda function.
"""

import json
from dataclasses import dataclass

from .bedrock import Extraction
from .render import RenderError, render_all
from .validate import RegisterMap, Report, to_json, validate

GENERATED = "generated"  # C files were written
BLOCKED = "blocked"  # validation errors; fix regmap.json and run `s2s render`
FAILED = "failed"  # no register map (bad input or model call failed)


@dataclass
class BuildResult:
    status: str
    files: dict[str, str]
    report: Report
    register_map: RegisterMap | None


def build(
    raw: dict,
    *,
    source: str,
    pages: str = "",
    extraction: Extraction | None = None,
) -> BuildResult:
    reg_map, report = validate(raw)
    files: dict[str, str] = {}

    if reg_map is not None and report.ok:
        files["regmap.json"] = json.dumps(to_json(reg_map), indent=2) + "\n"
        try:
            files.update(render_all(reg_map, source=source))
        except RenderError as exc:
            report.errors.append(str(exc))
    if not report.ok:
        # Keep the model's output untouched so it can be fixed by hand.
        files = {"regmap.json": json.dumps(raw, indent=2) + "\n"}

    status = GENERATED if report.ok else BLOCKED
    if report.ok and reg_map.device.bus not in ("i2c", "i2c_spi"):
        report.warnings.append(
            f"device.bus: {reg_map.device.bus} devices get the header only; "
            "the driver templates support I2C"
        )
    files["report.md"] = render_report(
        status=status,
        report=report,
        reg_map=reg_map,
        source=source,
        pages=pages,
        extraction=extraction,
        files=sorted(files),
    )
    return BuildResult(status, files, report, reg_map)


def render_report(
    *,
    status: str,
    report: Report,
    reg_map: RegisterMap | None,
    source: str,
    pages: str,
    extraction: Extraction | None,
    files: list[str],
) -> str:
    name = reg_map.device.name if reg_map else "Unknown device"
    lines = [f"# {name}: {status}", ""]
    lines.append(f"- Source: `{source}`" + (f", pages {pages}" if pages else ""))
    if extraction is not None:
        usage = extraction.usage
        lines.append(
            f"- Model: `{extraction.model_id}`, {extraction.latency_ms / 1000:.1f} s, "
            f"{usage.get('inputTokens', '?')} input and {usage.get('outputTokens', '?')} output tokens"
        )
        if not extraction.structured:
            lines.append(
                "- Output format: **prompted JSON**. This model has no structured-output support, "
                "so the shape was not enforced. The checks below matter more here."
            )
    lines.append("")

    if status == BLOCKED:
        lines += [
            "No C code was generated. Fix the errors in `regmap.json`, then run "
            "`s2s render regmap.json`.",
            "",
        ]
    if report.errors:
        lines += ["## Errors", ""] + [f"- {e}" for e in report.errors] + [""]
    if report.warnings:
        lines += ["## Warnings", ""] + [f"- {w}" for w in report.warnings] + [""]
    if reg_map is not None and reg_map.uncertainties:
        lines += ["## Notes from the model", ""] + [f"- {u}" for u in reg_map.uncertainties] + [""]

    if reg_map is not None and reg_map.commands:
        lines += [
            "## Commands",
            "",
            "| Opcode | Name | Arguments | Page |",
            "| --- | --- | --- | --- |",
        ]
        for cmd in reg_map.commands:
            args = ", ".join(a.ident for a in cmd.args) or "-"
            lines.append(f"| 0x{cmd.opcode:02X} | {cmd.name} | {args} | {cmd.source_page or '-'} |")
        lines.append("")

    if reg_map is not None and reg_map.registers:
        digits = reg_map.device.register_address_bits // 4
        lines += [
            "## Registers",
            "",
            "| Address | Name | Bits | Access | Reset | Fields | Page |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for reg in reg_map.registers:
            reset = "unknown" if reg.reset is None else f"0x{reg.reset:0{(reg.width_bits + 3) // 4}X}"
            fields = ", ".join(f.name for f in reg.fields if not f.reserved) or "-"
            lines.append(
                f"| 0x{reg.address:0{digits}X} | {reg.name} | {reg.width_bits} | {reg.access} "
                f"| {reset} | {fields} | {reg.source_page or '-'} |"
            )
        lines.append("")

    lines += ["## Files", ""] + [f"- `{f}`" for f in files if f != "report.md"] + ["- `report.md`", ""]
    return "\n".join(lines)


def failure_report(source: str, message: str, *, pages: str = "") -> str:
    lines = [f"# {source}: {FAILED}", ""]
    lines.append(f"- Source: `{source}`" + (f", pages {pages}" if pages else ""))
    lines += ["", "## Error", "", message, ""]
    return "\n".join(lines)
