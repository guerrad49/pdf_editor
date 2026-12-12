"""Web interface subpackage for pdf_editor."""

from pdf_editor.web.app import create_app, run_server

__all__ = ["create_app", "run_server"]
