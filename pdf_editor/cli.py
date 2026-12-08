"""Command-line argument parsing and dispatch for pdf_editor."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from pdf_editor.exceptions import PdfEditorError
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


def build_parser() -> argparse.ArgumentParser:
    """Create and configure the command-line argument parser.

    Returns:
        Configured ``ArgumentParser`` instance.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Split, merge, reorder, remove, extract, rotate, or inspect "
            "PDF pages."
        ),
    )

    parser.add_argument(
        "file",
        type=Path,
        help="Main PDF file to work on.",
    )

    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument(
        "-s",
        "--split",
        action="store_true",
        help="Save each page as an individual PDF.",
    )
    actions.add_argument(
        "-m",
        "--merge",
        nargs="+",
        type=Path,
        metavar="PDF",
        help="Merge one or more additional PDFs onto the main PDF.",
    )
    actions.add_argument(
        "-o",
        "--reorder",
        metavar="PAGES",
        help="Reorder pages in-place (e.g. 6,2,4 or reverse or last,1).",
    )
    actions.add_argument(
        "-r",
        "--remove",
        metavar="PAGES",
        help="Remove pages/ranges/keywords (e.g. 2,4-6,8-, odd, even).",
    )
    actions.add_argument(
        "-e",
        "--extract",
        metavar="PAGES",
        help="Extract pages/ranges/keywords (e.g. 1-3,7-, odd, reverse).",
    )
    actions.add_argument(
        "--rotate",
        type=int,
        choices=VALID_ROTATIONS,
        metavar="DEGREES",
        help="Rotate pages clockwise by 90, 180, or 270 degrees.",
    )
    actions.add_argument(
        "-i",
        "--info",
        action="store_true",
        help="Display PDF page count, encryption status, and metadata.",
    )

    parser.add_argument(
        "-O",
        "--output",
        type=Path,
        help="Custom output file path (or output directory for --split).",
    )
    parser.add_argument(
        "--pages",
        metavar="PAGES",
        help="Optional pages/ranges for --rotate (default: all pages).",
    )
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Overwrite existing output file(s).",
    )
    parser.add_argument(
        "-p",
        "--password",
        help="Password for encrypted PDF input(s).",
    )
    parser.add_argument(
        "--compress",
        action="store_true",
        help="Compress content streams in the output PDF(s).",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the PDF editor CLI.

    Args:
        argv: Optional sequence of CLI arguments. Defaults to ``sys.argv``.

    Returns:
        Process exit code (``0`` on success, ``1`` on operational error).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.pages is not None and args.rotate is None:
        parser.error("--pages can only be used with --rotate.")

    try:
        if args.split:
            written = split_pdf(
                args.file,
                output_dir=args.output,
                password=args.password,
                force=args.force,
                compress=args.compress,
            )
            print(
                f"Split {args.file} into {len(written)} files "
                f"in {written[0].parent}"
            )
        elif args.merge:
            out_path = merge_pdfs(
                [args.file, *args.merge],
                output_path=args.output,
                password=args.password,
                force=args.force,
                compress=args.compress,
            )
            print(f"Merged {1 + len(args.merge)} files into {out_path}")
        elif args.reorder is not None:
            out_path = reorder_pdf(
                args.file,
                args.reorder,
                output_path=args.output,
                password=args.password,
                force=args.force,
                compress=args.compress,
            )
            print(f"Wrote reordered PDF to {out_path}")
        elif args.remove is not None:
            out_path = remove_pages(
                args.file,
                args.remove,
                output_path=args.output,
                password=args.password,
                force=args.force,
                compress=args.compress,
            )
            print(f"Wrote updated PDF to {out_path}")
        elif args.extract is not None:
            out_path = extract_pages(
                args.file,
                args.extract,
                output_path=args.output,
                password=args.password,
                force=args.force,
                compress=args.compress,
            )
            print(f"Wrote extracted PDF to {out_path}")
        elif args.rotate is not None:
            out_path = rotate_pdf(
                args.file,
                args.rotate,
                pages=args.pages,
                output_path=args.output,
                password=args.password,
                force=args.force,
                compress=args.compress,
            )
            print(f"Wrote rotated PDF to {out_path}")
        elif args.info:
            print(format_pdf_info(args.file, password=args.password))
    except PdfEditorError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0
