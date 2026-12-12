"""Tests for the Flask web application in ``pdf_editor.web``."""

from __future__ import annotations

import io
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from flask.testing import FlaskClient
from pypdf import PdfReader

from pdf_editor.web import app as web_app_module
from pdf_editor.web import create_app, run_server
from tests.helpers import make_encrypted_pdf


def _page_numbers_from_bytes(payload: bytes) -> list[str]:
    """Extract trailing page number tokens from raw PDF bytes.

    Args:
        payload: Raw bytes of a PDF derived from ``sample.pdf``.

    Returns:
        List of page number strings from each page.
    """
    reader = PdfReader(io.BytesIO(payload))
    return [
        (page.extract_text() or "").strip().split()[-1]
        for page in reader.pages
    ]


@pytest.fixture()
def client() -> FlaskClient:
    """Create a Flask test client for the PDF editor app.

    Returns:
        Configured ``FlaskClient`` with testing mode enabled.
    """
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


class TestWebPages:
    """Tests for HTML rendering and UI markers."""

    def test_index_renders_with_theme_and_workspace_controls(
        self,
        client: FlaskClient,
    ) -> None:
        """Serves the UI with dark/light toggle and stateful workbench."""
        resp = client.get("/")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "PDF Editor" in body
        assert 'id="themeToggle"' in body
        assert "pdf-editor-theme" in body
        for control_id in (
            "workingBar",
            "workingName",
            "historyPopover",
            "pagePicker",
            "pageChips",
            "undoBtn",
            "redoBtn",
            "resetBtn",
            "downloadBtn",
        ):
            assert f'id="{control_id}"' in body
        assert "/static/styles.css" in body
        assert "/static/js/main.js" in body

    @pytest.mark.parametrize(
        "asset_path",
        [
            "/static/styles.css",
            "/static/js/main.js",
            "/static/js/pages.js",
            "/static/js/state.js",
            "/static/js/ui.js",
        ],
    )
    def test_static_assets_served(
        self,
        client: FlaskClient,
        asset_path: str,
    ) -> None:
        """Serves split CSS and ES module JavaScript static assets."""
        with client.get(asset_path) as resp:
            assert resp.status_code == 200
            assert len(resp.data) > 0

    def test_core_package_does_not_import_flask(self) -> None:
        """Importing ``pdf_editor`` does not eagerly import Flask."""
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys, pdf_editor; assert 'flask' not in sys.modules",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr


class TestWebApi:
    """Tests for ``/api/*`` PDF endpoints."""

    def test_api_info(self, client: FlaskClient, sample_pdf: Path) -> None:
        """Returns page count, encryption status, and metadata as JSON."""
        data = {"file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf")}
        resp = client.post("/api/info", data=data)
        assert resp.status_code == 200
        body = resp.get_json()
        assert body["filename"] == "sample.pdf"
        assert body["pages"] == 10
        assert body["encrypted"] is False
        assert body["metadata"]["Creator"] == "TeX"

    def test_api_split_returns_zip(
        self,
        client: FlaskClient,
        sample_pdf: Path,
    ) -> None:
        """Splits all pages and bundles them into a downloadable ZIP."""
        data = {"file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf")}
        resp = client.post("/api/split", data=data)
        assert resp.status_code == 200
        assert resp.mimetype == "application/zip"

        with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
            names = sorted(zf.namelist())
            assert len(names) == 10
            assert names[0] == "sample_page01.pdf"
            assert names[-1] == "sample_page10.pdf"
            assert _page_numbers_from_bytes(zf.read(names[0])) == ["1"]

    def test_api_merge(self, client: FlaskClient, sample_pdf: Path) -> None:
        """Merges multiple uploaded PDFs in upload order."""
        raw = sample_pdf.read_bytes()
        resp = client.post(
            "/api/merge",
            data={
                "files": [
                    (io.BytesIO(raw), "a.pdf"),
                    (io.BytesIO(raw), "b.pdf"),
                ],
                "compress": "true",
            },
        )
        assert resp.status_code == 200
        assert resp.mimetype == "application/pdf"
        reader = PdfReader(io.BytesIO(resp.data))
        assert len(reader.pages) == 20

    def test_api_reorder(self, client: FlaskClient, sample_pdf: Path) -> None:
        """Reorders a subset of pages in-place."""
        resp = client.post(
            "/api/reorder",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "6, 2, 4",
            },
        )
        assert resp.status_code == 200
        assert _page_numbers_from_bytes(resp.data) == [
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

    def test_api_remove(self, client: FlaskClient, sample_pdf: Path) -> None:
        """Removes pages and inclusive ranges."""
        resp = client.post(
            "/api/remove",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "2, 4-6, 8",
            },
        )
        assert resp.status_code == 200
        assert _page_numbers_from_bytes(resp.data) == [
            "1",
            "3",
            "7",
            "9",
            "10",
        ]

    def test_api_extract(self, client: FlaskClient, sample_pdf: Path) -> None:
        """Extracts requested pages and ranges in order."""
        resp = client.post(
            "/api/extract",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "1-3, 9",
            },
        )
        assert resp.status_code == 200
        assert _page_numbers_from_bytes(resp.data) == ["1", "2", "3", "9"]

    def test_api_rotate(self, client: FlaskClient, sample_pdf: Path) -> None:
        """Rotates selected pages clockwise."""
        resp = client.post(
            "/api/rotate",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "angle": "90",
                "pages": "1, 3",
            },
        )
        assert resp.status_code == 200
        reader = PdfReader(io.BytesIO(resp.data))
        assert [p.rotation for p in reader.pages[:4]] == [90, 0, 90, 0]

    def test_api_encrypted_pdf_with_password(
        self,
        client: FlaskClient,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Rejects missing/wrong password and succeeds with right password."""
        enc = make_encrypted_pdf(
            sample_pdf,
            tmp_path / "locked.pdf",
            user_password="secret",
        )
        raw = enc.read_bytes()

        resp_missing = client.post(
            "/api/info",
            data={"file": (io.BytesIO(raw), "locked.pdf")},
        )
        assert resp_missing.status_code == 400
        assert "encrypted" in resp_missing.get_json()["error"].lower()

        resp_ok = client.post(
            "/api/info",
            data={
                "file": (io.BytesIO(raw), "locked.pdf"),
                "password": "secret",
            },
        )
        assert resp_ok.status_code == 200
        assert resp_ok.get_json()["pages"] == 10

    def test_api_validation_errors(
        self,
        client: FlaskClient,
        sample_pdf: Path,
    ) -> None:
        """Returns clean 400 JSON errors for bad inputs."""
        resp = client.post("/api/split", data={})
        assert resp.status_code == 400
        assert "upload" in resp.get_json()["error"].lower()

        resp_dup = client.post(
            "/api/reorder",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "2,2",
            },
        )
        assert resp_dup.status_code == 400
        assert "duplicate" in resp_dup.get_json()["error"].lower()

        resp_angle = client.post(
            "/api/rotate",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "angle": "45",
            },
        )
        assert resp_angle.status_code == 400
        assert "rotation angle" in resp_angle.get_json()["error"].lower()

        resp_merge = client.post(
            "/api/merge",
            data={"files": [(io.BytesIO(sample_pdf.read_bytes()), "a.pdf")]},
        )
        assert resp_merge.status_code == 400
        assert "at least two" in resp_merge.get_json()["error"].lower()

    def test_api_chained_operations(
        self,
        client: FlaskClient,
        sample_pdf: Path,
    ) -> None:
        """Chains remove -> rotate -> info on the evolving PDF bytes."""
        step1 = client.post(
            "/api/remove",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "6-10",
            },
        )
        assert step1.status_code == 200
        assert _page_numbers_from_bytes(step1.data) == [
            "1",
            "2",
            "3",
            "4",
            "5",
        ]

        step2 = client.post(
            "/api/rotate",
            data={
                "file": (io.BytesIO(step1.data), "test_fixed.pdf"),
                "angle": "180",
                "pages": "1, 5",
            },
        )
        assert step2.status_code == 200
        reader = PdfReader(io.BytesIO(step2.data))
        assert [p.rotation for p in reader.pages] == [180, 0, 0, 0, 180]

        step3 = client.post(
            "/api/info",
            data={"file": (io.BytesIO(step2.data), "test_edited.pdf")},
        )
        assert step3.status_code == 200
        assert step3.get_json()["pages"] == 5

    def test_api_smart_page_specs(
        self,
        client: FlaskClient,
        sample_pdf: Path,
    ) -> None:
        """Accepts keywords and open-ended ranges in web API endpoints."""
        resp_odd = client.post(
            "/api/extract",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "odd",
            },
        )
        assert resp_odd.status_code == 200
        assert _page_numbers_from_bytes(resp_odd.data) == [
            "1",
            "3",
            "5",
            "7",
            "9",
        ]

        resp_rev = client.post(
            "/api/reorder",
            data={
                "file": (io.BytesIO(sample_pdf.read_bytes()), "sample.pdf"),
                "pages": "reverse",
            },
        )
        assert resp_rev.status_code == 200
        assert _page_numbers_from_bytes(resp_rev.data) == [
            str(n) for n in range(10, 0, -1)
        ]

    def test_run_server_open_flag(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Schedules browser launch when ``--open`` is passed."""
        scheduled: list[tuple[str, int, bool]] = []
        run_calls: list[tuple[str, int, bool]] = []

        def fake_schedule(
            host: str,
            port: int,
            *,
            debug: bool = False,
        ) -> None:
            """Record browser scheduling arguments."""
            scheduled.append((host, port, debug))

        class DummyApp:
            """Minimal stand-in for Flask app ``run``."""

            def run(
                self,
                *,
                host: str,
                port: int,
                debug: bool,
            ) -> None:
                """Record server run parameters."""
                run_calls.append((host, port, debug))

        monkeypatch.setattr(
            web_app_module,
            "_schedule_browser_open",
            fake_schedule,
        )
        monkeypatch.setattr(web_app_module, "create_app", lambda: DummyApp())

        assert run_server(["--port", "8123", "--open"]) == 0
        assert scheduled == [("127.0.0.1", 8123, False)]
        assert run_calls == [("127.0.0.1", 8123, False)]
