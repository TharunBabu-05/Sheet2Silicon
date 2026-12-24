from io import BytesIO

import pytest
from pypdf import PdfReader, PdfWriter

from sheet2silicon.pdfpages import PdfError, describe_pages, parse_page_spec, select_pages


def _pdf(pages: int) -> bytes:
    writer = PdfWriter()
    for i in range(pages):
        writer.add_blank_page(width=200 + i, height=200)  # width tags each page
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def test_parse_page_spec():
    assert parse_page_spec("27-29,31", 40) == [26, 27, 28, 30]
    assert parse_page_spec(" 3 , 1-2 ,3", 5) == [2, 0, 1]
    assert parse_page_spec("", 3) == [0, 1, 2]
    assert parse_page_spec(None, 2) == [0, 1]


@pytest.mark.parametrize("spec", ["0", "4", "3-2", "a-b", "1-", ","])
def test_parse_page_spec_rejects(spec):
    with pytest.raises(PdfError):
        parse_page_spec(spec, 3)


def test_select_pages_keeps_only_requested_pages():
    pdf, pages = select_pages(_pdf(6), "2,4-5")
    assert pages == [1, 3, 4]
    widths = [int(p.mediabox.width) for p in PdfReader(BytesIO(pdf)).pages]
    assert widths == [201, 203, 204]


def test_select_all_pages_returns_original_bytes():
    original = _pdf(2)
    pdf, pages = select_pages(original, None)
    assert pdf is original
    assert pages == [0, 1]


def test_not_a_pdf():
    with pytest.raises(PdfError, match="could not read"):
        select_pages(b"hello", None)


def test_describe_pages():
    assert describe_pages([26, 27, 28, 30]) == "27-29,31"
    assert describe_pages([0]) == "1"
