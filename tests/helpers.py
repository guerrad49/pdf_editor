"""Shared PDF fixture builders and inspection helpers for tests."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader, PdfWriter

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PDF = REPO_ROOT / "sample.pdf"


def page_numbers(pdf_path: Path) -> list[str]:
    """Extract the trailing page number token from each page of a test PDF.

    Args:
        pdf_path: Path to a PDF derived from ``sample.pdf``.

    Returns:
        List of page number strings as extracted from each page.
    """
    reader = PdfReader(str(pdf_path))
    return [
        (page.extract_text() or "").strip().split()[-1]
        for page in reader.pages
    ]


def make_blank_pdf(path: Path, num_pages: int) -> Path:
    """Create a PDF with ``num_pages`` blank letter-sized pages.

    Args:
        path: Destination file path.
        num_pages: Number of blank pages to add.

    Returns:
        The created file path.
    """
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=612, height=792)
    with path.open("wb") as handle:
        writer.write(handle)
    writer.close()
    return path


def make_encrypted_pdf(
    src_pdf: Path,
    dest_pdf: Path,
    *,
    user_password: str,
    owner_password: str | None = None,
) -> Path:
    """Create an RC4-128 encrypted copy of a PDF for testing.

    Args:
        src_pdf: Source PDF to copy.
        dest_pdf: Destination encrypted PDF path.
        user_password: Password required to open the PDF (may be ``""``).
        owner_password: Optional owner password.

    Returns:
        The created encrypted PDF path.
    """
    reader = PdfReader(str(src_pdf))
    writer = PdfWriter()
    writer.append(reader)
    writer.encrypt(
        user_password=user_password,
        owner_password=owner_password,
        algorithm="RC4-128",
    )
    with dest_pdf.open("wb") as handle:
        writer.write(handle)
    writer.close()
    return dest_pdf
