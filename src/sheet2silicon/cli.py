"""Command-line tool.

  s2s extract ads1115.pdf --pages 27-29 --device ADS1115   (calls Amazon Bedrock)
  s2s render regmap.json                                     (no AWS needed)
  s2s compare expected.json actual.json                      (score an extraction)

Exit codes: 0 code generated, 2 blocked by validation errors, 1 other failure.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from .bedrock import DEFAULT_MAX_TOKENS, DEFAULT_MODEL_ID, ExtractionError, extract, make_client
from .compare import compare, format_comparison
from .pdfpages import PdfError, describe_pages, select_pages
from .pipeline import GENERATED, BuildResult, build
from .validate import validate


def _write(out_dir: Path, files: dict[str, str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out_dir / name).write_text(text, encoding="utf-8", newline="\n")


def _count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _summary(result: BuildResult, out_dir: Path) -> int:
    print(f"{result.status}: {_count(len(result.report.errors), 'error')}, "
          f"{_count(len(result.report.warnings), 'warning')}")
    for line in result.report.errors:
        print(f"  error: {line}")
    for line in result.report.warnings:
        print(f"  warning: {line}")
    print(f"files written to {out_dir}: {', '.join(sorted(result.files))}")
    return 0 if result.status == GENERATED else 2


def _load_json(path: str):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"cannot read {path}: {exc}")


def cmd_extract(args) -> int:
    pdf_path = Path(args.pdf)
    try:
        pdf, selected = select_pages(pdf_path.read_bytes(), args.pages)
    except (OSError, PdfError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    pages = describe_pages(selected)
    print(f"sending pages {pages} of {pdf_path.name} ({len(pdf) / 1e6:.2f} MB) to {args.model_id} ...")

    from botocore.exceptions import BotoCoreError, ClientError

    try:
        extraction = extract(
            make_client(args.region), pdf,
            model_id=args.model_id, device_hint=args.device, max_tokens=args.max_tokens,
        )
    except (ExtractionError, BotoCoreError, ClientError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    usage = extraction.usage
    print(f"model answered in {extraction.latency_ms / 1000:.1f} s "
          f"({usage.get('inputTokens', '?')} input, {usage.get('outputTokens', '?')} output tokens)")
    if not extraction.structured:
        print("note: this model has no structured outputs; the JSON shape was requested in the prompt, not enforced")
    result = build(extraction.register_map, source=pdf_path.name, pages=pages, extraction=extraction)
    files = dict(result.files)
    files["raw_extraction.json"] = json.dumps(extraction.register_map, indent=2) + "\n"
    out_dir = Path(args.out or Path("out") / pdf_path.stem)
    _write(out_dir, files)
    return _summary(result, out_dir)


def cmd_render(args) -> int:
    raw = _load_json(args.regmap)
    path = Path(args.regmap)
    result = build(raw, source=path.name)
    out_dir = Path(args.out) if args.out else path.parent
    files = dict(result.files)
    if out_dir.resolve() == path.parent.resolve() and path.name == "regmap.json":
        # Do not overwrite the input with its normalized form; edits stay as typed.
        files.pop("regmap.json", None)
    _write(out_dir, files)
    result.files = files
    return _summary(result, out_dir)


def cmd_compare(args) -> int:
    maps = []
    for path in (args.expected, args.actual):
        reg_map, report = validate(_load_json(path))
        if reg_map is None:
            print(f"error: {path} is not a usable register map:", file=sys.stderr)
            for line in report.errors:
                print(f"  {line}", file=sys.stderr)
            return 1
        if report.errors:
            print(f"note: {path} has {_count(len(report.errors), 'validation error')}; scoring it anyway")
        maps.append(reg_map)
    print(format_comparison(compare(*maps)))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="s2s", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("extract", help="read a datasheet PDF with Amazon Bedrock and generate code")
    p.add_argument("pdf")
    p.add_argument("--pages", help="1-based pages with the register map, e.g. 27-29,31")
    p.add_argument("--device", help="part number hint, e.g. ADS1115")
    p.add_argument("--model-id", default=os.environ.get("S2S_MODEL_ID", DEFAULT_MODEL_ID))
    p.add_argument("--region", default=os.environ.get("AWS_REGION"), help="Bedrock Region, e.g. ap-south-1")
    p.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    p.add_argument("--out", help="output directory (default out/<pdf name>)")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("render", help="validate a regmap.json and generate code, no AWS needed")
    p.add_argument("regmap")
    p.add_argument("--out", help="output directory (default: next to the JSON file)")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("compare", help="score an extracted map against a hand-checked one")
    p.add_argument("expected")
    p.add_argument("actual")
    p.set_defaults(func=cmd_compare)

    args = parser.parse_args(argv)
    return args.func(args)
