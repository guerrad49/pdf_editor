"""Unit tests for ``pdf_editor.pages``."""

from __future__ import annotations

import pytest

from pdf_editor.exceptions import PdfEditorError
from pdf_editor.pages import parse_page_spec, validate_pages


class TestParsePageSpec:
    """Tests for ``parse_page_spec``."""

    def test_single_and_comma_list(self) -> None:
        """Parses comma-separated 1-indexed pages with whitespace."""
        assert parse_page_spec("1, 3, 5") == [0, 2, 4]

    def test_ranges_and_mixed(self) -> None:
        """Expands inclusive page ranges alongside individual pages."""
        assert parse_page_spec("1,3-5,8") == [0, 2, 3, 4, 7]

    def test_disallowed_ranges(self) -> None:
        """Rejects hyphenated ranges when ``allow_ranges=False``."""
        with pytest.raises(PdfEditorError, match="Invalid page number"):
            parse_page_spec("1-3", allow_ranges=False)

    @pytest.mark.parametrize(
        "spec",
        ["", "   ", "1,", ",2", "1,,2", "abc", "0", "-1", "5-2", "1-2-3"],
    )
    def test_invalid_specs(self, spec: str) -> None:
        """Rejects empty, malformed, non-positive, and reversed specs."""
        with pytest.raises(PdfEditorError):
            parse_page_spec(spec)

    def test_open_ended_and_keywords(self) -> None:
        """Supports ``N-``, ``last``, ``odd``, ``even``, and ``reverse``."""
        assert parse_page_spec("8-", total_pages=10) == [7, 8, 9]
        assert parse_page_spec("8-last", total_pages=10) == [7, 8, 9]
        assert parse_page_spec("last, 1", total_pages=10) == [9, 0]
        assert parse_page_spec("odd", total_pages=6) == [0, 2, 4]
        assert parse_page_spec("EVEN", total_pages=6) == [1, 3, 5]
        assert parse_page_spec("reverse", total_pages=4) == [3, 2, 1, 0]

    def test_keyword_errors(self) -> None:
        """Rejects document-dependent tokens without count or invalid."""
        with pytest.raises(PdfEditorError, match="requires total page count"):
            parse_page_spec("5-")
        with pytest.raises(PdfEditorError, match="requires total page count"):
            parse_page_spec("odd")
        with pytest.raises(PdfEditorError, match="no even pages"):
            parse_page_spec("even", total_pages=1)
        with pytest.raises(PdfEditorError, match="out of range"):
            parse_page_spec("12-", total_pages=10)


class TestValidatePages:
    """Tests for ``validate_pages``."""

    def test_valid_pages(self) -> None:
        """Accepts valid 0-indexed pages within bounds."""
        validate_pages([0, 4, 9], total_pages=10, unique=True)

    def test_empty_pdf(self) -> None:
        """Rejects zero-page documents."""
        with pytest.raises(PdfEditorError, match="no pages"):
            validate_pages([0], total_pages=0)

    def test_out_of_range(self) -> None:
        """Rejects indices outside ``[0, total_pages)``."""
        with pytest.raises(PdfEditorError, match="out of range"):
            validate_pages([0, 10], total_pages=10)
        with pytest.raises(PdfEditorError, match="out of range"):
            validate_pages([-1], total_pages=10)

    def test_duplicate_check(self) -> None:
        """Rejects duplicates only when ``unique=True``."""
        validate_pages([1, 1], total_pages=5, unique=False)
        with pytest.raises(PdfEditorError, match="Duplicate page"):
            validate_pages([1, 1], total_pages=5, unique=True)
