"""Core PDF editing and inspection operations."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from pypdf import PdfReader, PdfWriter

from pdf_editor.exceptions import PdfEditorError
from pdf_editor.io import copy_metadata, load_pdf, write_pdf
from pdf_editor.pages import parse_page_spec, validate_pages

VALID_ROTATIONS = (90, 180, 270)


def split_pdf(
    file_path: Path,
    *,
    output_dir: Path | None = None,
    password: str | None = None,
    force: bool = False,
    compress: bool = False,
) -> list[Path]:
    """Split every page of a PDF into an individual PDF file.

    Output filenames are dynamically zero-padded to preserve lexical sort
    order for documents with 100 or more pages.

    Args:
        file_path: Path to the source PDF.
        output_dir: Optional directory for split files. Defaults to the
            source file's directory.
        password: Optional decryption password.
        force: Whether to overwrite existing output files.
        compress: Whether to compress page content streams.

    Returns:
        List of paths created, one per page.

    Raises:
        PdfEditorError: If the PDF has no pages, ``output_dir`` is a file,
            or any target file exists when ``force`` is False.
    """
    target_dir = output_dir if output_dir is not None else file_path.parent
    if target_dir.exists() and not target_dir.is_dir():
        raise PdfEditorError(
            f"Output path for --split must be a directory: {target_dir}"
        )

    reader = load_pdf(file_path, password=password)
    total_pages = len(reader.pages)
    if total_pages == 0:
        raise PdfEditorError("Source PDF contains no pages.")

    width = max(2, len(str(total_pages)))
    targets = [
        target_dir / f"{file_path.stem}_page{idx + 1:0{width}d}.pdf"
        for idx in range(total_pages)
    ]

    if not force:
        existing = [path for path in targets if path.exists()]
        if existing:
            raise PdfEditorError(
                f"Output file already exists: {existing[0]} "
                "(use --force to overwrite)."
            )

    written: list[Path] = []
    for idx, out_path in enumerate(targets):
        writer = PdfWriter()
        writer.append(reader, pages=[idx])
        copy_metadata(reader, writer)
        written.append(
            write_pdf(
                writer,
                out_path,
                force=force,
                compress=compress,
            )
        )

    return written


def merge_pdfs(
    file_paths: Sequence[Path],
    *,
    output_path: Path | None = None,
    password: str | None = None,
    force: bool = False,
    compress: bool = False,
) -> Path:
    """Merge multiple PDF files into a single PDF document.

    Args:
        file_paths: Ordered sequence of at least two PDF paths to combine.
        output_path: Optional destination file path. Defaults to
            ``merged_file.pdf`` in the first file's directory.
        password: Optional decryption password applied to encrypted inputs.
        force: Whether to overwrite an existing destination file.
        compress: Whether to compress page content streams.

    Returns:
        Path to the merged PDF file.

    Raises:
        PdfEditorError: If fewer than two files are provided or any input
            cannot be read.
    """
    if len(file_paths) < 2:
        raise PdfEditorError("At least two PDF files are required to merge.")

    target = (
        output_path
        if output_path is not None
        else file_paths[0].parent / "merged_file.pdf"
    )

    writer = PdfWriter()
    first_reader: PdfReader | None = None
    for path in file_paths:
        reader = load_pdf(path, password=password)
        if first_reader is None:
            first_reader = reader
        writer.append(reader)

    if first_reader is not None:
        copy_metadata(first_reader, writer)

    return write_pdf(writer, target, force=force, compress=compress)


def reorder_pdf(
    file_path: Path,
    order: Sequence[int] | str,
    *,
    output_path: Path | None = None,
    password: str | None = None,
    force: bool = False,
    compress: bool = False,
) -> Path:
    """Reorder a subset of pages in-place among their existing positions.

    For example, passing ``[5, 1, 3]`` (1-indexed ``"6,2,4"``) moves page 6
    into position 2, page 2 into position 4, and page 4 into position 6
    while leaving all other pages untouched.

    Args:
        file_path: Path to the source PDF.
        order: Sequence of unique 0-indexed page numbers or a 1-indexed
            page specification string (e.g. ``"6,2,4"``, ``"reverse"``,
            ``"last,1"``).
        output_path: Optional destination file path. Defaults to
            ``<stem>_reordered.pdf`` in the source file's directory.
        password: Optional decryption password.
        force: Whether to overwrite an existing destination file.
        compress: Whether to compress page content streams.

    Returns:
        Path to the reordered PDF file.

    Raises:
        PdfEditorError: If ``order`` is empty, contains duplicates, or
            references out-of-range pages.
    """
    reader = load_pdf(file_path, password=password)
    total_pages = len(reader.pages)
    indices = (
        parse_page_spec(order, allow_ranges=False, total_pages=total_pages)
        if isinstance(order, str)
        else list(order)
    )
    if not indices:
        raise PdfEditorError("Reorder page list cannot be empty.")

    validate_pages(indices, total_pages, unique=True)

    order_set = set(indices)
    reordered = [p for p in range(total_pages) if p not in order_set]
    for slot, page_idx in zip(sorted(indices), indices):
        reordered.insert(slot, page_idx)

    target = (
        output_path
        if output_path is not None
        else file_path.parent / f"{file_path.stem}_reordered.pdf"
    )

    writer = PdfWriter()
    writer.append(reader, pages=reordered)
    copy_metadata(reader, writer)
    return write_pdf(writer, target, force=force, compress=compress)


def remove_pages(
    file_path: Path,
    pages_to_remove: Sequence[int] | str,
    *,
    output_path: Path | None = None,
    password: str | None = None,
    force: bool = False,
    compress: bool = False,
) -> Path:
    """Remove specified pages from a PDF and write the remaining pages.

    Args:
        file_path: Path to the source PDF.
        pages_to_remove: Sequence of 0-indexed page numbers or a 1-indexed
            page specification string (e.g. ``"2,4-6,8-"``, ``"even"``).
        output_path: Optional destination file path. Defaults to
            ``<stem>_fixed.pdf`` in the source file's directory.
        password: Optional decryption password.
        force: Whether to overwrite an existing destination file.
        compress: Whether to compress page content streams.

    Returns:
        Path to the resulting PDF file.

    Raises:
        PdfEditorError: If ``pages_to_remove`` is empty, contains
            out-of-range pages, or would remove every page in the document.
    """
    reader = load_pdf(file_path, password=password)
    total_pages = len(reader.pages)
    indices = (
        parse_page_spec(
            pages_to_remove,
            allow_ranges=True,
            total_pages=total_pages,
        )
        if isinstance(pages_to_remove, str)
        else list(pages_to_remove)
    )
    if not indices:
        raise PdfEditorError("Remove page list cannot be empty.")

    validate_pages(indices, total_pages)

    remove_set = set(indices)
    pages_to_keep = [p for p in range(total_pages) if p not in remove_set]
    if not pages_to_keep:
        raise PdfEditorError("Cannot remove all pages from the PDF.")

    target = (
        output_path
        if output_path is not None
        else file_path.parent / f"{file_path.stem}_fixed.pdf"
    )

    writer = PdfWriter()
    writer.append(reader, pages=pages_to_keep)
    copy_metadata(reader, writer)
    return write_pdf(writer, target, force=force, compress=compress)


def extract_pages(
    file_path: Path,
    pages: Sequence[int] | str,
    *,
    output_path: Path | None = None,
    password: str | None = None,
    force: bool = False,
    compress: bool = False,
) -> Path:
    """Extract selected pages from a PDF into a new PDF file.

    Args:
        file_path: Path to the source PDF.
        pages: Sequence of 0-indexed page numbers or a 1-indexed page
            specification string (e.g. ``"1-3,7-"``, ``"odd"``).
        output_path: Optional destination file path. Defaults to
            ``<stem>_extracted.pdf`` in the source file's directory.
        password: Optional decryption password.
        force: Whether to overwrite an existing destination file.
        compress: Whether to compress page content streams.

    Returns:
        Path to the extracted PDF file.

    Raises:
        PdfEditorError: If ``pages`` is empty or contains out-of-range
            indices.
    """
    reader = load_pdf(file_path, password=password)
    total_pages = len(reader.pages)
    indices = (
        parse_page_spec(pages, allow_ranges=True, total_pages=total_pages)
        if isinstance(pages, str)
        else list(pages)
    )
    if not indices:
        raise PdfEditorError("Extract page list cannot be empty.")

    validate_pages(indices, total_pages)

    target = (
        output_path
        if output_path is not None
        else file_path.parent / f"{file_path.stem}_extracted.pdf"
    )

    writer = PdfWriter()
    writer.append(reader, pages=indices)
    copy_metadata(reader, writer)
    return write_pdf(writer, target, force=force, compress=compress)


def rotate_pdf(
    file_path: Path,
    angle: int,
    *,
    pages: Sequence[int] | str | None = None,
    output_path: Path | None = None,
    password: str | None = None,
    force: bool = False,
    compress: bool = False,
) -> Path:
    """Rotate all or selected pages of a PDF clockwise.

    Args:
        file_path: Path to the source PDF.
        angle: Clockwise rotation angle in degrees (90, 180, or 270).
        pages: Optional sequence of 0-indexed pages or 1-indexed page
            specification string to rotate. If None, every page is rotated.
        output_path: Optional destination file path. Defaults to
            ``<stem>_rotated.pdf`` in the source file's directory.
        password: Optional decryption password.
        force: Whether to overwrite an existing destination file.
        compress: Whether to compress page content streams.

    Returns:
        Path to the rotated PDF file.

    Raises:
        PdfEditorError: If ``angle`` is not one of 90, 180, or 270, or if
            any selected page is out of range.
    """
    if angle not in VALID_ROTATIONS:
        raise PdfEditorError(
            f"Rotation angle must be one of {VALID_ROTATIONS}, got {angle}."
        )

    reader = load_pdf(file_path, password=password)
    total_pages = len(reader.pages)
    if total_pages == 0:
        raise PdfEditorError("Source PDF contains no pages.")

    if pages is None:
        target_pages = set(range(total_pages))
    else:
        indices = (
            parse_page_spec(
                pages,
                allow_ranges=True,
                total_pages=total_pages,
            )
            if isinstance(pages, str)
            else list(pages)
        )
        if not indices:
            raise PdfEditorError("Page list for rotation cannot be empty.")
        validate_pages(indices, total_pages)
        target_pages = set(indices)

    target = (
        output_path
        if output_path is not None
        else file_path.parent / f"{file_path.stem}_rotated.pdf"
    )

    writer = PdfWriter()
    writer.append(reader)
    for idx in sorted(target_pages):
        writer.pages[idx].rotate(angle)
    copy_metadata(reader, writer)
    return write_pdf(writer, target, force=force, compress=compress)


def format_pdf_info(
    file_path: Path,
    *,
    password: str | None = None,
) -> str:
    """Build a human-readable summary of a PDF file's properties.

    Args:
        file_path: Path to the PDF file to inspect.
        password: Optional decryption password.

    Returns:
        Multi-line summary string containing file path, page count,
        encryption status, and metadata entries.
    """
    reader = load_pdf(file_path, password=password)
    lines = [
        f"File: {file_path}",
        f"Pages: {len(reader.pages)}",
        f"Encrypted: {reader.is_encrypted}",
    ]

    if reader.metadata:
        lines.append("Metadata:")
        for key in sorted(reader.metadata):
            value = reader.metadata[key]
            if value is not None:
                clean_key = key.lstrip("/") if isinstance(key, str) else key
                lines.append(f"  {clean_key}: {value}")
    else:
        lines.append("Metadata: (none)")

    return "\n".join(lines)
