"""Shared pytest fixtures for the pdf_editor test suite."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tests.helpers import SAMPLE_PDF


@pytest.fixture()
def sample_pdf(tmp_path: Path) -> Path:
    """Provide an isolated copy of ``sample.pdf`` inside a temporary directory.

    Args:
        tmp_path: Pytest temporary directory fixture.

    Returns:
        Path to the copied 10-page sample PDF.
    """
    dest = tmp_path / "sample.pdf"
    shutil.copy2(SAMPLE_PDF, dest)
    return dest
