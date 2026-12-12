"""Flask web application for the pdf_editor package."""

from __future__ import annotations

import argparse
import io
import os
import tempfile
import threading
import webbrowser
import zipfile
from pathlib import Path
from typing import Sequence

from flask import Flask, Response, jsonify, render_template, request, send_file
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from pdf_editor.exceptions import PdfEditorError
from pdf_editor.io import load_pdf
from pdf_editor.operations import (
    extract_pages,
    merge_pdfs,
    remove_pages,
    reorder_pdf,
    rotate_pdf,
    split_pdf,
)

MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def _save_upload(
    upload: FileStorage,
    directory: Path,
    *,
    index: int = 0,
) -> Path:
    """Save an uploaded file safely into a temporary directory.

    Args:
        upload: Uploaded ``FileStorage`` object from Flask.
        directory: Temporary directory where the file will be stored.
        index: Fallback/disambiguation index for duplicate names.

    Returns:
        Path to the saved file on disk.

    Raises:
        PdfEditorError: If no file was provided in the upload.
    """
    raw_name = (upload.filename or "").strip()
    if not raw_name:
        raise PdfEditorError("Please choose a PDF file to upload.")

    safe_name = secure_filename(raw_name) or f"document_{index}.pdf"
    dest = directory / safe_name
    if dest.exists():
        dest = directory / f"{index:02d}_{safe_name}"

    upload.save(dest)
    return dest


def _get_single_upload(directory: Path) -> Path:
    """Validate and save the required ``file`` upload field.

    Args:
        directory: Temporary directory for storing the upload.

    Returns:
        Path to the saved PDF file.

    Raises:
        PdfEditorError: If the ``file`` form field is missing or empty.
    """
    upload = request.files.get("file")
    if upload is None:
        raise PdfEditorError("Please choose a PDF file to upload.")
    return _save_upload(upload, directory)


def _get_password() -> str | None:
    """Read the optional decryption password from the current request.

    Returns:
        Non-empty password string, or None when omitted.
    """
    raw = request.form.get("password", "")
    return raw if raw else None


def _get_compress() -> bool:
    """Read the optional content-stream compression flag from the request.

    Returns:
        True if compression was requested, False otherwise.
    """
    raw = (request.form.get("compress") or "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _send_pdf(path: Path, download_name: str) -> Response:
    """Return a PDF file as an in-memory download response.

    Args:
        path: Path to the generated PDF on disk.
        download_name: Filename suggested to the browser.

    Returns:
        Flask ``Response`` streaming the PDF bytes.
    """
    buffer = io.BytesIO(path.read_bytes())
    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )


def _schedule_browser_open(
    host: str,
    port: int,
    *,
    debug: bool = False,
) -> threading.Timer | None:
    """Schedule opening the web app URL in the user's default browser.

    Avoids opening duplicate tabs when Flask's debug reloader spawns a
    child process.

    Args:
        host: Host interface the Flask server is binding to.
        port: Port number the Flask server is listening on.
        debug: Whether Flask debug reloader is enabled.

    Returns:
        Started daemon ``Timer`` instance, or None if skipped.
    """
    if debug and os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        return None

    browse_host = "127.0.0.1" if host in {"0.0.0.0", "::"} else host
    url = f"http://{browse_host}:{port}"
    timer = threading.Timer(0.6, webbrowser.open, args=[url])
    timer.daemon = True
    timer.start()
    return timer


def create_app() -> Flask:
    """Create and configure the Flask web application.

    Returns:
        Configured ``Flask`` application instance.
    """
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

    @app.errorhandler(PdfEditorError)
    def handle_editor_error(exc: PdfEditorError) -> tuple[Response, int]:
        """Return a structured JSON error for ``PdfEditorError``."""
        return jsonify({"error": str(exc)}), 400

    @app.errorhandler(413)
    def handle_too_large(_exc: Exception) -> tuple[Response, int]:
        """Return a structured JSON error when uploads exceed the limit."""
        return (
            jsonify({"error": "Upload exceeds the 50 MB size limit."}),
            413,
        )

    @app.get("/")
    def index() -> str:
        """Render the single-page PDF editor web interface."""
        return render_template("index.html")

    @app.post("/api/info")
    def api_info() -> Response:
        """Inspect an uploaded PDF and return its properties as JSON."""
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _get_single_upload(Path(tmp))
            reader = load_pdf(pdf_path, password=_get_password())
            metadata: dict[str, str] = {}
            if reader.metadata:
                for key in sorted(reader.metadata):
                    val = reader.metadata[key]
                    if val is not None:
                        clean = (
                            key.lstrip("/") if isinstance(key, str) else key
                        )
                        metadata[str(clean)] = str(val)
            return jsonify(
                {
                    "filename": pdf_path.name,
                    "pages": len(reader.pages),
                    "encrypted": reader.is_encrypted,
                    "metadata": metadata,
                }
            )

    @app.post("/api/split")
    def api_split() -> Response:
        """Split an uploaded PDF and return all pages as a ZIP archive."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            pdf_path = _get_single_upload(tmp_dir)
            written = split_pdf(
                pdf_path,
                output_dir=tmp_dir / "pages",
                password=_get_password(),
                force=True,
                compress=_get_compress(),
            )
            archive = io.BytesIO()
            with zipfile.ZipFile(
                archive,
                mode="w",
                compression=zipfile.ZIP_DEFLATED,
            ) as zf:
                for page_path in written:
                    zf.write(page_path, arcname=page_path.name)
            archive.seek(0)
            return send_file(
                archive,
                mimetype="application/zip",
                as_attachment=True,
                download_name=f"{pdf_path.stem}_pages.zip",
            )

    @app.post("/api/merge")
    def api_merge() -> Response:
        """Merge two or more uploaded PDFs in upload order."""
        uploads = request.files.getlist("files")
        if len(uploads) < 2:
            raise PdfEditorError(
                "Please upload at least two PDF files to merge."
            )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            paths = [
                _save_upload(upload, tmp_dir, index=idx)
                for idx, upload in enumerate(uploads)
            ]
            out_path = merge_pdfs(
                paths,
                output_path=tmp_dir / "merged_file.pdf",
                password=_get_password(),
                force=True,
                compress=_get_compress(),
            )
            return _send_pdf(out_path, "merged_file.pdf")

    @app.post("/api/reorder")
    def api_reorder() -> Response:
        """Reorder a subset of pages in-place and return the updated PDF."""
        spec = request.form.get("pages", "")
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _get_single_upload(Path(tmp))
            out_path = reorder_pdf(
                pdf_path,
                spec,
                password=_get_password(),
                force=True,
                compress=_get_compress(),
            )
            return _send_pdf(out_path, out_path.name)

    @app.post("/api/remove")
    def api_remove() -> Response:
        """Remove specified pages/ranges and return the updated PDF."""
        spec = request.form.get("pages", "")
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _get_single_upload(Path(tmp))
            out_path = remove_pages(
                pdf_path,
                spec,
                password=_get_password(),
                force=True,
                compress=_get_compress(),
            )
            return _send_pdf(out_path, out_path.name)

    @app.post("/api/extract")
    def api_extract() -> Response:
        """Extract specified pages/ranges and return a new PDF."""
        spec = request.form.get("pages", "")
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _get_single_upload(Path(tmp))
            out_path = extract_pages(
                pdf_path,
                spec,
                password=_get_password(),
                force=True,
                compress=_get_compress(),
            )
            return _send_pdf(out_path, out_path.name)

    @app.post("/api/rotate")
    def api_rotate() -> Response:
        """Rotate all or selected pages clockwise and return the PDF."""
        raw_angle = request.form.get("angle", "").strip()
        try:
            angle = int(raw_angle)
        except ValueError as exc:
            raise PdfEditorError(
                f"Invalid rotation angle: {raw_angle!r}"
            ) from exc

        raw_pages = request.form.get("pages", "").strip()
        pages_arg: str | None = raw_pages if raw_pages else None
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _get_single_upload(Path(tmp))
            out_path = rotate_pdf(
                pdf_path,
                angle,
                pages=pages_arg,
                password=_get_password(),
                force=True,
                compress=_get_compress(),
            )
            return _send_pdf(out_path, out_path.name)

    return app


def run_server(argv: Sequence[str] | None = None) -> int:
    """Launch the Flask development server for the PDF editor web app.

    Args:
        argv: Optional sequence of CLI arguments. Defaults to ``sys.argv``.

    Returns:
        Exit code ``0`` when the server exits cleanly.
    """
    parser = argparse.ArgumentParser(
        description="Run the PDF Editor web application.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Port number to listen on (default: 5000).",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable Flask debug mode and auto-reload.",
    )
    parser.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="Open the web app in the default browser on startup.",
    )
    args = parser.parse_args(argv)

    if args.open_browser:
        _schedule_browser_open(args.host, args.port, debug=args.debug)

    app = create_app()
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0
