import io
import json

import pytest
from pypdf import PdfWriter

from sheet2silicon import handler
from sheet2silicon.bedrock import ExtractionError


def _pdf(pages: int = 3) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


class FakeS3:
    def __init__(self):
        self.objects: dict[str, dict] = {}

    def add(self, key: str, body: bytes, metadata: dict | None = None):
        self.objects[key] = {"Body": body, "Metadata": metadata or {}}

    def head_object(self, Bucket, Key):
        obj = self.objects[Key]
        return {"ContentLength": len(obj["Body"]), "Metadata": obj["Metadata"]}

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.objects[Key]["Body"])}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[Key] = {"Body": Body, "ContentType": ContentType, "Metadata": {}}

    def text(self, key: str) -> str:
        return self.objects[key]["Body"].decode("utf-8")


class FakeBedrock:
    def __init__(self, answer=None, error: Exception | None = None):
        self.answer = answer
        self.error = error
        self.calls = 0

    def converse(self, **request):
        self.calls += 1
        if self.error:
            raise self.error
        return {
            "output": {"message": {"content": [{"text": json.dumps(self.answer)}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 10, "outputTokens": 20, "totalTokens": 30},
            "metrics": {"latencyMs": 1000},
        }


def _run(s3, bedrock, key):
    return handler.process_object("bucket", key, s3=s3, bedrock=bedrock, model_id="m",
                                  max_tokens=1000, max_pdf_bytes=1_000_000)


def test_upload_produces_driver(ads1115):
    s3 = FakeS3()
    s3.add("incoming/ADS1115 datasheet.pdf", _pdf(), {"pages": "2-3", "device": "ADS1115"})
    bedrock = FakeBedrock(ads1115)

    result = _run(s3, bedrock, "incoming/ADS1115 datasheet.pdf")

    assert result["status"] == "generated"
    prefix = "generated/ADS1115-datasheet/"
    assert result["output_prefix"] == prefix
    for name in ("ads1115.c", "ads1115.h", "ads1115_regs.h", "regmap.json", "report.md",
                 "raw_extraction.json", "status.json"):
        assert prefix + name in s3.objects, name
    assert "pages 2-3" in s3.text(prefix + "report.md")
    assert json.loads(s3.text(prefix + "status.json"))["status"] == "generated"
    assert bedrock.calls == 1


def test_validation_errors_block_code(ads1115):
    ads1115["registers"][1]["fields"][1]["lsb"] = 11  # overlap
    s3 = FakeS3()
    s3.add("incoming/a.pdf", _pdf())
    result = _run(s3, FakeBedrock(ads1115), "incoming/a.pdf")
    assert result["status"] == "blocked"
    assert "generated/a/ads1115.c" not in s3.objects
    assert "overlap" in s3.text("generated/a/report.md")


def test_bad_page_spec_fails_without_model_call():
    s3 = FakeS3()
    s3.add("incoming/a.pdf", _pdf(3), {"pages": "9"})
    bedrock = FakeBedrock({})
    result = _run(s3, bedrock, "incoming/a.pdf")
    assert result["status"] == "failed"
    assert bedrock.calls == 0
    assert "outside the document" in s3.text("generated/a/report.md")


def test_model_failure_is_reported():
    s3 = FakeS3()
    s3.add("incoming/a.pdf", _pdf())
    result = _run(s3, FakeBedrock(error=ExtractionError("the model reached the output token limit")),
                  "incoming/a.pdf")
    assert result["status"] == "failed"
    assert "output token limit" in s3.text("generated/a/report.md")


def test_aws_error_is_reported_then_raised():
    s3 = FakeS3()
    s3.add("incoming/a.pdf", _pdf())
    with pytest.raises(PermissionError):
        _run(s3, FakeBedrock(error=PermissionError("AccessDeniedException")), "incoming/a.pdf")
    assert "AccessDeniedException" in s3.text("generated/a/report.md")
    assert json.loads(s3.text("generated/a/status.json"))["status"] == "failed"


def test_other_keys_are_skipped():
    s3 = FakeS3()
    assert _run(s3, FakeBedrock({}), "generated/a/report.md")["status"] == "skipped"
    assert _run(s3, FakeBedrock({}), "incoming/notes.txt")["status"] == "skipped"
    assert s3.objects == {}


def test_lambda_handler_decodes_keys(monkeypatch, ads1115):
    s3 = FakeS3()
    s3.add("incoming/my sheet.pdf", _pdf())
    monkeypatch.setattr(handler, "_clients", {"s3": s3, "bedrock": FakeBedrock(ads1115)})
    event = {"Records": [{"s3": {"bucket": {"name": "b"}, "object": {"key": "incoming/my+sheet.pdf"}}}]}
    out = handler.lambda_handler(event, None)
    assert out["results"][0]["status"] == "generated"
    assert "generated/my-sheet/ads1115.c" in s3.objects
