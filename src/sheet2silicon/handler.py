"""Lambda entry point: S3 upload of a datasheet PDF -> generated driver in S3.

Upload to   incoming/<name>.pdf   (optional metadata: pages=27-29, device=ADS1115)
Results in  generated/<name>/      regmap.json, C files, report.md, status.json

Every outcome writes report.md and status.json. Bad input and unusable model
answers end there. AWS errors (for example AccessDeniedException) and bugs are
raised after the report is written, so they show in the Lambda error metrics.
Async retries are disabled in template.yaml, so one upload costs at most one
model call.
"""

import json
import logging
import os
import re
import urllib.parse
from pathlib import PurePosixPath

from .bedrock import DEFAULT_MAX_TOKENS, DEFAULT_MODEL_ID, ExtractionError, extract, make_client
from .pdfpages import PdfError, describe_pages, select_pages
from .pipeline import FAILED, build, failure_report

LOG = logging.getLogger()
LOG.setLevel(logging.INFO)

INPUT_PREFIX = "incoming/"
OUTPUT_PREFIX = "generated/"

_clients: dict = {}


class InputError(ValueError):
    """The uploaded object cannot be processed."""


def _client(name: str):
    if name not in _clients:
        if name == "bedrock":
            _clients[name] = make_client()
        else:
            import boto3

            _clients[name] = boto3.client(name)
    return _clients[name]


def output_prefix(key: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", PurePosixPath(key).stem).strip("-.") or "datasheet"
    return f"{OUTPUT_PREFIX}{stem[:100]}/"


def _content_type(name: str) -> str:
    if name.endswith(".json"):
        return "application/json"
    if name.endswith(".md"):
        return "text/markdown; charset=utf-8"
    return "text/plain; charset=utf-8"


def process_object(bucket: str, key: str, *, s3, bedrock, model_id: str, max_tokens: int,
                   max_pdf_bytes: int) -> dict:
    if not key.startswith(INPUT_PREFIX) or not key.lower().endswith(".pdf"):
        LOG.info("skipping %s", key)
        return {"key": key, "status": "skipped"}

    prefix = output_prefix(key)
    source = PurePosixPath(key).name
    pages = ""
    files: dict[str, str]
    unexpected: Exception | None = None

    try:
        head = s3.head_object(Bucket=bucket, Key=key)
        if head["ContentLength"] > max_pdf_bytes:
            raise InputError(f"the PDF is {head['ContentLength']} bytes; the limit is {max_pdf_bytes}")
        metadata = head.get("Metadata", {})
        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()

        pdf, selected = select_pages(body, metadata.get("pages"))
        pages = describe_pages(selected)
        LOG.info("extracting %s pages %s (%d bytes) with %s", key, pages, len(pdf), model_id)
        extraction = extract(bedrock, pdf, model_id=model_id, device_hint=metadata.get("device"),
                             max_tokens=max_tokens)

        result = build(extraction.register_map, source=source, pages=pages, extraction=extraction)
        files = dict(result.files)
        files["raw_extraction.json"] = json.dumps(extraction.register_map, indent=2) + "\n"
        status = result.status
        LOG.info("%s: %s, %d errors, %d warnings, usage %s", key, status,
                 len(result.report.errors), len(result.report.warnings), extraction.usage)
    except (InputError, PdfError, ExtractionError) as exc:
        LOG.warning("%s failed: %s", key, exc)
        files = {"report.md": failure_report(source, str(exc), pages=pages)}
        status = FAILED
    except Exception as exc:  # AWS errors such as AccessDeniedException, or a bug
        LOG.exception("%s failed", key)
        files = {"report.md": failure_report(source, f"{type(exc).__name__}: {exc}", pages=pages)}
        status = FAILED
        unexpected = exc

    for name, text in files.items():
        s3.put_object(Bucket=bucket, Key=prefix + name, Body=text.encode("utf-8"),
                      ContentType=_content_type(name))
    summary = {"key": key, "status": status, "output_prefix": prefix, "files": sorted(files)}
    s3.put_object(Bucket=bucket, Key=prefix + "status.json",
                  Body=(json.dumps(summary, indent=2) + "\n").encode("utf-8"),
                  ContentType="application/json")

    if unexpected is not None:
        # Surface it in the Lambda error metrics after the report is written.
        raise unexpected
    return summary


def lambda_handler(event, context):
    model_id = os.environ.get("MODEL_ID", DEFAULT_MODEL_ID)
    max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", DEFAULT_MAX_TOKENS))
    max_pdf_bytes = int(os.environ.get("MAX_PDF_BYTES", 30_000_000))

    results = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        results.append(process_object(
            bucket, key, s3=_client("s3"), bedrock=_client("bedrock"),
            model_id=model_id, max_tokens=max_tokens, max_pdf_bytes=max_pdf_bytes,
        ))
    return {"results": results}
