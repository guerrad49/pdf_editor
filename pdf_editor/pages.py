"""Page specification parsing and validation helpers."""

from __future__ import annotations

from typing import Sequence

from pdf_editor.exceptions import PdfEditorError


def _require_total(total_pages: int | None, token: str) -> int:
    """Ensure ``total_pages`` is available for document-dependent tokens.

    Args:
        total_pages: Total number of pages in the PDF, if known.
        token: The page-specification token requiring the page count.

    Returns:
        Validated positive ``total_pages`` integer.

    Raises:
        PdfEditorError: If ``total_pages`` is None or non-positive.
    """
    if total_pages is None:
        raise PdfEditorError(
            f"Page specification {token!r} requires total page count."
        )
    if total_pages <= 0:
        raise PdfEditorError("Source PDF contains no pages.")
    return total_pages


def _parse_endpoint(
    raw: str,
    total_pages: int | None,
    token: str,
) -> int:
    """Parse a 1-indexed page endpoint supporting ``last``.

    Args:
        raw: Endpoint token string (integer or ``"last"``).
        total_pages: Optional total page count for resolving ``"last"``.
        token: Original token string for error context.

    Returns:
        1-indexed page number.

    Raises:
        PdfEditorError: If the endpoint is not a positive integer or
            ``"last"``.
    """
    cleaned = raw.strip().lower()
    if cleaned == "last":
        return _require_total(total_pages, token)

    try:
        page_num = int(cleaned)
    except ValueError as exc:
        raise PdfEditorError(f"Invalid page number: {token!r}") from exc

    if page_num < 1:
        raise PdfEditorError(
            f"Page numbers must be >= 1, got {page_num}."
        )
    return page_num


def parse_page_spec(
    spec: str,
    *,
    allow_ranges: bool = True,
    total_pages: int | None = None,
) -> list[int]:
    """Parse a 1-indexed page specification string into 0-indexed numbers.

    Supports single pages (``"1,3,5"``), inclusive ranges (``"3-5"``),
    open-ended ranges to the end (``"5-"`` or ``"5-last"``), and keywords
    (``"last"``, ``"odd"``, ``"even"``, ``"reverse"``).

    Args:
        spec: Comma-separated 1-indexed page numbers, ranges, or keywords.
        allow_ranges: Whether hyphenated ranges such as ``"3-5"`` and
            ``"5-"`` are accepted.
        total_pages: Optional total number of pages in the PDF, required
            when using ``"last"``, ``"odd"``, ``"even"``, ``"reverse"``,
            or open-ended ranges like ``"5-"``.

    Returns:
        List of 0-indexed page numbers in the order specified.

    Raises:
        PdfEditorError: If the specification is empty, malformed, contains
            non-positive numbers, has an invalid range, or uses a keyword
            without ``total_pages``.
    """
    cleaned = spec.strip()
    if not cleaned:
        raise PdfEditorError("Page specification cannot be empty.")

    pages: list[int] = []
    for raw_token in cleaned.split(","):
        token = raw_token.strip()
        if not token:
            raise PdfEditorError(
                f"Invalid page specification: {spec!r}"
            )

        lowered = token.lower()
        if lowered == "odd":
            count = _require_total(total_pages, token)
            pages.extend(range(0, count, 2))
            continue
        if lowered == "even":
            count = _require_total(total_pages, token)
            if count < 2:
                raise PdfEditorError("Source PDF has no even pages.")
            pages.extend(range(1, count, 2))
            continue
        if lowered == "reverse":
            count = _require_total(total_pages, token)
            pages.extend(range(count - 1, -1, -1))
            continue
        if lowered == "last":
            count = _require_total(total_pages, token)
            pages.append(count - 1)
            continue

        if allow_ranges and "-" in token:
            parts = token.split("-")
            if len(parts) != 2 or not parts[0].strip():
                raise PdfEditorError(f"Invalid page range: {token!r}")

            start = _parse_endpoint(parts[0], total_pages, token)
            raw_end = parts[1].strip()
            if not raw_end:
                end = _require_total(total_pages, token)
                if start > end:
                    raise PdfEditorError(
                        f"Page {start} is out of range (1-{end})."
                    )
            else:
                end = _parse_endpoint(raw_end, total_pages, token)
                if start > end:
                    raise PdfEditorError(
                        f"Invalid page range {token!r}: start exceeds end."
                    )
            pages.extend(range(start - 1, end))
        else:
            page_num = _parse_endpoint(token, total_pages, token)
            pages.append(page_num - 1)

    return pages


def validate_pages(
    pages: Sequence[int],
    total_pages: int,
    *,
    unique: bool = False,
) -> None:
    """Validate 0-indexed page numbers against a PDF's page count.

    Args:
        pages: Sequence of 0-indexed page indices to check.
        total_pages: Total number of pages in the source PDF.
        unique: If True, reject duplicate page numbers.

    Raises:
        PdfEditorError: If the PDF has no pages, any index is out of range,
            or duplicates are present when ``unique`` is True.
    """
    if total_pages <= 0:
        raise PdfEditorError("Source PDF contains no pages.")

    seen: set[int] = set()
    for index in pages:
        if index < 0 or index >= total_pages:
            raise PdfEditorError(
                f"Page {index + 1} is out of range (1-{total_pages})."
            )
        if unique and index in seen:
            raise PdfEditorError(f"Duplicate page number: {index + 1}.")
        seen.add(index)
