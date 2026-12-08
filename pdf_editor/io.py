"""PDF file loading, metadata handling, and atomic writing helpers."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from pdf_editor.exceptions import PdfEditorError


def load_pdf(
    file_path: Path,
    *,
    password: str | None = None,
) -> PdfReader:
    """Open and decrypt a PDF file for reading.

    Owner-restricted PDFs with an empty user password are decrypted
    automatically.

    Args:
        file_path: Path to the input PDF file.
        password: Optional password for decrypting an encrypted PDF.

    Returns:
        An initialized ``PdfReader`` instance.

    Raises:
        PdfEditorError: If the file does not exist, is a directory, cannot
            be parsed, or cannot be decrypted.
    """
    if not file_path.exists():
        raise PdfEditorError(f"File not found: {file_path}")
    if file_path.is_dir():
        raise PdfEditorError(f"Path is a directory: {file_path}")

    try:
        reader = PdfReader(str(file_path))
    except (PdfReadError, OSError) as exc:
        raise PdfEditorError(
            f"Failed to read {file_path}: {exc}"
        ) from exc

    if reader.is_encrypted:
        candidate = "" if password is None else password
        try:
            decrypted = reader.decrypt(candidate)
        except Exception as exc:
            raise PdfEditorError(
                f"Failed to decrypt {file_path}: {exc}"
            ) from exc

        if not decrypted:
            if password is None:
                raise PdfEditorError(
                    f"File {file_path} is encrypted; provide --password."
                )
            raise PdfEditorError(
                f"Incorrect password for encrypted file: {file_path}"
            )

    return reader


def copy_metadata(reader: PdfReader, writer: PdfWriter) -> None:
    """Copy document metadata from a reader to a writer when present.

    Args:
        reader: Source ``PdfReader`` whose metadata should be preserved.
        writer: Destination ``PdfWriter`` receiving the metadata.
    """
    if not reader.metadata:
        return

    metadata = {
        key: value
        for key, value in reader.metadata.items()
        if isinstance(key, str) and value is not None
    }
    if not metadata:
        return

    try:
        writer.add_metadata(metadata)
    except TypeError:
        safe_metadata = {key: str(val) for key, val in metadata.items()}
        writer.add_metadata(safe_metadata)


def write_pdf(
    writer: PdfWriter,
    output_path: Path,
    *,
    force: bool = False,
    compress: bool = False,
) -> Path:
    """Write a ``PdfWriter`` atomically to disk.

    Args:
        writer: Populated ``PdfWriter`` instance.
        output_path: Destination file path.
        force: Whether to overwrite an existing destination file.
        compress: Whether to compress page content streams before writing.

    Returns:
        The path written to disk.

    Raises:
        PdfEditorError: If the output path is a directory, exists when
            ``force`` is False, or cannot be written.
    """
    if output_path.exists() and output_path.is_dir():
        raise PdfEditorError(f"Output path is a directory: {output_path}")
    if output_path.exists() and not force:
        raise PdfEditorError(
            f"Output file already exists: {output_path} "
            "(use --force to overwrite)."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    if compress:
        for page in writer.pages:
            page.compress_content_streams()

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=output_path.parent,
            prefix=".tmp_",
            suffix=".pdf",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            writer.write(tmp_file)
        os.replace(tmp_path, output_path)
    except OSError as exc:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise PdfEditorError(
            f"Failed to write {output_path}: {exc}"
        ) from exc
    finally:
        writer.close()

    return output_path
