"""PDF editing library and CLI package."""

from pdf_editor.cli import build_parser, main
from pdf_editor.exceptions import PdfEditorError
from pdf_editor.io import copy_metadata, load_pdf, write_pdf
from pdf_editor.operations import (
    VALID_ROTATIONS,
    extract_pages,
    format_pdf_info,
    merge_pdfs,
    remove_pages,
    reorder_pdf,
    rotate_pdf,
    split_pdf,
)
from pdf_editor.pages import parse_page_spec, validate_pages

__all__ = [
    "PdfEditorError",
    "VALID_ROTATIONS",
    "build_parser",
    "copy_metadata",
    "extract_pages",
    "format_pdf_info",
    "load_pdf",
    "main",
    "merge_pdfs",
    "parse_page_spec",
    "remove_pages",
    "reorder_pdf",
    "rotate_pdf",
    "split_pdf",
    "validate_pages",
    "write_pdf",
]
