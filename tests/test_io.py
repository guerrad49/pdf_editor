"""Unit tests for ``pdf_editor.io``."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from pdf_editor.exceptions import PdfEditorError
from pdf_editor.io import copy_metadata, load_pdf, write_pdf
from tests.helpers import make_encrypted_pdf, page_numbers


class TestLoadPdf:
    """Tests for ``load_pdf``."""

    def test_owner_encrypted_empty_password(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Automatically opens owner-restricted PDFs with empty password."""
        enc = make_encrypted_pdf(
            sample_pdf,
            tmp_path / "owner_enc.pdf",
            user_password="",
            owner_password="admin",
        )
        reader = load_pdf(enc)
        assert len(reader.pages) == 10

    def test_user_password_encryption(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Requires correct password for user-encrypted PDFs."""
        enc = make_encrypted_pdf(
            sample_pdf,
            tmp_path / "user_enc.pdf",
            user_password="secret",
        )
        with pytest.raises(PdfEditorError, match="provide --password"):
            load_pdf(enc)
        with pytest.raises(PdfEditorError, match="Incorrect password"):
            load_pdf(enc, password="wrong")

        reader = load_pdf(enc, password="secret")
        assert len(reader.pages) == 10

    def test_missing_directory_and_corrupt_files(
        self,
        tmp_path: Path,
    ) -> None:
        """Produces clean errors for missing, directory, and corrupt inputs."""
        with pytest.raises(PdfEditorError, match="File not found"):
            load_pdf(tmp_path / "missing.pdf")
        with pytest.raises(PdfEditorError, match="is a directory"):
            load_pdf(tmp_path)

        corrupt = tmp_path / "corrupt.pdf"
        corrupt.write_bytes(b"not a valid pdf")
        with pytest.raises(PdfEditorError, match="Failed to read"):
            load_pdf(corrupt)


class TestWritePdfAndMetadata:
    """Tests for ``copy_metadata`` and ``write_pdf``."""

    def test_copy_metadata_and_compress(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Preserves metadata and writes valid compressed PDFs."""
        reader = load_pdf(sample_pdf)
        writer = PdfWriter()
        writer.append(reader, pages=[0, 1, 2])
        copy_metadata(reader, writer)

        out = write_pdf(
            writer,
            tmp_path / "compressed.pdf",
            compress=True,
        )
        assert page_numbers(out) == ["1", "2", "3"]
        written = PdfReader(str(out))
        assert written.metadata is not None
        assert written.metadata.get("/Creator") == "TeX"

    def test_write_pdf_rejects_directory_and_existing_without_force(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Refuses writing to a directory or existing file without force."""
        reader = load_pdf(sample_pdf)
        writer = PdfWriter()
        writer.append(reader, pages=[0])
        with pytest.raises(PdfEditorError, match="is a directory"):
            write_pdf(writer, tmp_path)

        writer = PdfWriter()
        writer.append(reader, pages=[0])
        with pytest.raises(PdfEditorError, match="already exists"):
            write_pdf(writer, sample_pdf, force=False)
