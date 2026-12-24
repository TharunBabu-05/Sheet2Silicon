"""Cut the register-map pages out of a datasheet PDF.

Sending only the pages that hold the register tables keeps the request under
the Converse document limit and cuts input tokens, which is most of the cost.
"""

from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError

# Converse accepts documents up to 4.5 MB each.
MAX_DOCUMENT_BYTES = 4_500_000


class PdfError(ValueError):
    """The PDF could not be read or the page selection is invalid."""


def parse_page_spec(spec: str | None, page_count: int) -> list[int]:
    """Convert a 1-based spec such as "27-29,31" into zero-based page indexes.

    An empty spec selects every page. Pages keep the order given and repeats
    are dropped.
    """
    if spec is None or not spec.strip():
        return list(range(page_count))

    pages: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        start_text, sep, end_text = part.partition("-")
        try:
            start = int(start_text)
            end = int(end_text) if sep else start
        except ValueError:
            raise PdfError(f"page range {part!r} is not a number or a range like 27-29") from None
        if start < 1 or end < start or end > page_count:
            raise PdfError(f"page range {part!r} is outside the document (pages 1-{page_count})")
        for page in range(start - 1, end):
            if page not in pages:
                pages.append(page)

    if not pages:
        raise PdfError("the page selection is empty")
    return pages


def select_pages(pdf_bytes: bytes, spec: str | None) -> tuple[bytes, list[int]]:
    """Return a PDF that holds only the selected pages, plus their indexes."""
    try:
        reader = PdfReader(BytesIO(pdf_bytes))
        unlocked = not reader.is_encrypted or bool(reader.decrypt(""))
        page_count = len(reader.pages) if unlocked else 0
    except (PyPdfError, ValueError) as exc:
        raise PdfError(f"could not read the PDF: {exc}") from exc
    if not unlocked:
        raise PdfError("the PDF is password protected")

    pages = parse_page_spec(spec, page_count)
    if pages == list(range(page_count)):
        return pdf_bytes, pages

    writer = PdfWriter()
    for index in pages:
        writer.add_page(reader.pages[index])
    out = BytesIO()
    writer.write(out)
    return out.getvalue(), pages


def describe_pages(pages: list[int]) -> str:
    """Format zero-based indexes as a compact 1-based spec, e.g. "27-29,31"."""
    parts: list[str] = []
    numbers = [p + 1 for p in pages]
    i = 0
    while i < len(numbers):
        j = i
        while j + 1 < len(numbers) and numbers[j + 1] == numbers[j] + 1:
            j += 1
        parts.append(str(numbers[i]) if i == j else f"{numbers[i]}-{numbers[j]}")
        i = j + 1
    return ",".join(parts)
