"""Unit tests for ``pdf_editor.operations``."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pypdf import PdfReader

from pdf_editor.exceptions import PdfEditorError
from pdf_editor.operations import (
    extract_pages,
    format_pdf_info,
    merge_pdfs,
    remove_pages,
    reorder_pdf,
    rotate_pdf,
    split_pdf,
)
from tests.helpers import (
    SAMPLE_PDF,
    make_blank_pdf,
    make_encrypted_pdf,
    page_numbers,
)


class TestSplitPdf:
    """Tests for ``split_pdf``."""

    def test_split_basic_and_metadata(self, sample_pdf: Path) -> None:
        """Splits all 10 pages with 2-digit padding and preserves metadata."""
        written = split_pdf(sample_pdf)
        assert len(written) == 10
        assert written[0].name == "sample_page01.pdf"
        assert written[-1].name == "sample_page10.pdf"
        assert page_numbers(written[0]) == ["1"]
        assert page_numbers(written[9]) == ["10"]

        reader = PdfReader(str(written[0]))
        assert reader.metadata is not None
        assert reader.metadata.get("/Creator") == "TeX"

    def test_split_relative_subdir_and_no_extension(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Handles relative subdirectory paths and extensionless filenames."""
        sub = tmp_path / "sub"
        sub.mkdir()
        shutil.copy2(SAMPLE_PDF, sub / "sample.pdf")
        shutil.copy2(SAMPLE_PDF, tmp_path / "noext")
        monkeypatch.chdir(tmp_path)

        sub_out = split_pdf(Path("sub/sample.pdf"))
        assert len(sub_out) == 10
        assert sub_out[0] == Path("sub/sample_page01.pdf")
        assert sub_out[0].exists()

        noext_out = split_pdf(Path("noext"))
        assert noext_out[0].name == "noext_page01.pdf"

    def test_split_custom_output_dir_and_overwrite_guard(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Writes into custom directory and refuses overwrite unless forced."""
        out_dir = tmp_path / "pages"
        written = split_pdf(sample_pdf, output_dir=out_dir)
        assert all(path.parent == out_dir for path in written)

        with pytest.raises(PdfEditorError, match="already exists"):
            split_pdf(sample_pdf, output_dir=out_dir, force=False)

        overwritten = split_pdf(sample_pdf, output_dir=out_dir, force=True)
        assert len(overwritten) == 10

    def test_split_output_dir_cannot_be_file(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Raises an error when ``output_dir`` points to an existing file."""
        not_a_dir = tmp_path / "file.txt"
        not_a_dir.write_text("hello", encoding="utf-8")
        with pytest.raises(PdfEditorError, match="must be a directory"):
            split_pdf(sample_pdf, output_dir=not_a_dir)

    def test_split_three_digit_padding(self, tmp_path: Path) -> None:
        """Uses 3-digit zero padding for 100+ page documents."""
        big_pdf = make_blank_pdf(tmp_path / "big.pdf", 105)
        written = split_pdf(big_pdf, output_dir=tmp_path / "out")
        assert len(written) == 105
        assert written[0].name == "big_page001.pdf"
        assert written[99].name == "big_page100.pdf"
        assert written[104].name == "big_page105.pdf"


class TestMergePdfs:
    """Tests for ``merge_pdfs``."""

    def test_merge_basic(self, sample_pdf: Path, tmp_path: Path) -> None:
        """Merges multiple PDFs in order and writes ``merged_file.pdf``."""
        pages = split_pdf(sample_pdf, output_dir=tmp_path / "split")
        merged = merge_pdfs([pages[0], pages[4], pages[9]])
        assert merged == tmp_path / "split" / "merged_file.pdf"
        assert page_numbers(merged) == ["1", "5", "10"]

    def test_merge_in_place_atomic(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Safely overwrites an input file when ``force=True``."""
        pages = split_pdf(sample_pdf, output_dir=tmp_path / "split")
        target = pages[0]
        merged = merge_pdfs([target, pages[1]], output_path=target, force=True)
        assert merged == target
        assert page_numbers(target) == ["1", "2"]

    def test_merge_requires_two_files(self, sample_pdf: Path) -> None:
        """Rejects merging fewer than two PDFs."""
        with pytest.raises(PdfEditorError, match="At least two"):
            merge_pdfs([sample_pdf])


class TestReorderPdf:
    """Tests for ``reorder_pdf``."""

    def test_reorder_subset_and_metadata(self, sample_pdf: Path) -> None:
        """Permutes selected positions in-place and preserves metadata."""
        out = reorder_pdf(sample_pdf, [5, 1, 3])
        assert out.name == "sample_reordered.pdf"
        assert page_numbers(out) == [
            "1",
            "6",
            "3",
            "2",
            "5",
            "4",
            "7",
            "8",
            "9",
            "10",
        ]
        reader = PdfReader(str(out))
        assert reader.metadata is not None
        assert reader.metadata.get("/Creator") == "TeX"

    def test_reorder_rejects_duplicates_and_out_of_range(
        self,
        sample_pdf: Path,
    ) -> None:
        """Rejects duplicate, negative, and out-of-bounds page indices."""
        with pytest.raises(PdfEditorError, match="Duplicate"):
            reorder_pdf(sample_pdf, [1, 1])
        with pytest.raises(PdfEditorError, match="out of range"):
            reorder_pdf(sample_pdf, [-1, 1])
        with pytest.raises(PdfEditorError, match="out of range"):
            reorder_pdf(sample_pdf, [1, 98])
        with pytest.raises(PdfEditorError, match="cannot be empty"):
            reorder_pdf(sample_pdf, [])


class TestRemoveExtractRotateInfo:
    """Tests for remove, extract, rotate, and info operations."""

    def test_remove_pages(self, sample_pdf: Path) -> None:
        """Removes specified pages and preserves the rest."""
        out = remove_pages(sample_pdf, [1, 3, 4, 5, 7])
        assert out.name == "sample_fixed.pdf"
        assert page_numbers(out) == ["1", "3", "7", "9", "10"]

    def test_remove_all_pages_rejected(self, sample_pdf: Path) -> None:
        """Refuses to remove every page in the PDF."""
        with pytest.raises(PdfEditorError, match="Cannot remove all pages"):
            remove_pages(sample_pdf, list(range(10)))

    def test_remove_out_of_range_rejected(self, sample_pdf: Path) -> None:
        """Rejects out-of-range page numbers instead of silently ignoring."""
        with pytest.raises(PdfEditorError, match="out of range"):
            remove_pages(sample_pdf, [98])

    def test_extract_pages(self, sample_pdf: Path) -> None:
        """Extracts requested pages in specified order."""
        out = extract_pages(sample_pdf, [0, 1, 2, 6])
        assert out.name == "sample_extracted.pdf"
        assert page_numbers(out) == ["1", "2", "3", "7"]

    def test_extract_encrypted_with_password(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Extracts pages from a password-protected PDF."""
        enc = make_encrypted_pdf(
            sample_pdf,
            tmp_path / "locked.pdf",
            user_password="secret",
        )
        out = extract_pages(enc, [0, 9], password="secret")
        assert page_numbers(out) == ["1", "10"]

    def test_rotate_all_and_subset(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Rotates all pages by default or only selected pages."""
        all_rot = rotate_pdf(
            sample_pdf,
            90,
            output_path=tmp_path / "all_rot.pdf",
        )
        reader_all = PdfReader(str(all_rot))
        assert all(page.rotation == 90 for page in reader_all.pages)

        sub_rot = rotate_pdf(
            sample_pdf,
            180,
            pages=[0, 2],
            output_path=tmp_path / "sub_rot.pdf",
        )
        reader_sub = PdfReader(str(sub_rot))
        rotations = [page.rotation for page in reader_sub.pages]
        assert rotations[0] == 180
        assert rotations[1] == 0
        assert rotations[2] == 180
        assert rotations[3] == 0

    def test_rotate_invalid_angle(self, sample_pdf: Path) -> None:
        """Rejects unsupported rotation angles."""
        with pytest.raises(PdfEditorError, match="Rotation angle"):
            rotate_pdf(sample_pdf, 45)

    def test_format_pdf_info(self, sample_pdf: Path) -> None:
        """Includes file path, page count, encryption, and metadata."""
        info = format_pdf_info(sample_pdf)
        assert "Pages: 10" in info
        assert "Encrypted: False" in info
        assert "Creator: TeX" in info
