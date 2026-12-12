"""End-to-end tests for ``pdf_editor.cli``, ``__main__``, and script."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

from pdf_editor.cli import main
from tests.helpers import SAMPLE_PDF, page_numbers


class TestCli:
    """Tests for CLI argument parsing, exit codes, and entry points."""

    def test_missing_action_flag_fails(self, sample_pdf: Path) -> None:
        """Exits with argparse error when no operation flag is supplied."""
        with pytest.raises(SystemExit) as exc_info:
            main([str(sample_pdf)])
        assert exc_info.value.code == 2

    def test_empty_merge_flag_fails(self, sample_pdf: Path) -> None:
        """Exits with argparse error when ``-m`` has no files."""
        with pytest.raises(SystemExit) as exc_info:
            main([str(sample_pdf), "-m"])
        assert exc_info.value.code == 2

    def test_pages_without_rotate_fails(self, sample_pdf: Path) -> None:
        """Exits with argparse error when ``--pages`` lacks ``--rotate``."""
        with pytest.raises(SystemExit) as exc_info:
            main([str(sample_pdf), "-s", "--pages", "1-2"])
        assert exc_info.value.code == 2

    def test_cli_operations_and_error_exit_code(
        self,
        sample_pdf: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Verifies CLI return codes and stdout/stderr messages."""
        out_extract = tmp_path / "ex.pdf"
        rc = main([str(sample_pdf), "-e", "1-3,8", "-O", str(out_extract)])
        assert rc == 0
        assert page_numbers(out_extract) == ["1", "2", "3", "8"]
        assert "Wrote extracted PDF" in capsys.readouterr().out

        rc = main([str(sample_pdf), "-e", "1-2", "-O", str(out_extract)])
        assert rc == 1
        assert "already exists" in capsys.readouterr().err

        rc = main(
            [
                str(sample_pdf),
                "-e",
                "1-2",
                "-O",
                str(out_extract),
                "--force",
            ]
        )
        assert rc == 0
        assert page_numbers(out_extract) == ["1", "2"]
        capsys.readouterr()

        assert main([str(sample_pdf), "-i"]) == 0
        assert "Pages: 10" in capsys.readouterr().out

        out_rot = tmp_path / "rot.pdf"
        rc = main(
            [
                str(sample_pdf),
                "--rotate",
                "90",
                "--pages",
                "2,4-5",
                "--compress",
                "-O",
                str(out_rot),
            ]
        )
        assert rc == 0
        reader = PdfReader(str(out_rot))
        assert [p.rotation for p in reader.pages[:6]] == [0, 90, 0, 90, 90, 0]

    def test_module_entrypoint_relative_path(self, tmp_path: Path) -> None:
        """Runs ``python -m pdf_editor`` on a relative subdir path."""
        sub = tmp_path / "docs"
        sub.mkdir()
        shutil.copy2(SAMPLE_PDF, sub / "sample.pdf")

        proc = subprocess.run(
            [
                sys.executable,
                "-W",
                "error",
                "-m",
                "pdf_editor",
                "docs/sample.pdf",
                "-r",
                "2,4-6",
            ],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        fixed = sub / "sample_fixed.pdf"
        assert fixed.exists()
        assert page_numbers(fixed) == ["1", "3", "7", "8", "9", "10"]

    def test_console_script_entrypoint(self, sample_pdf: Path) -> None:
        """Runs the installed ``pdf-editor`` console script."""
        script = Path(sys.executable).parent / "pdf-editor"
        proc = subprocess.run(
            [str(script), str(sample_pdf), "-i"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert "Pages: 10" in proc.stdout

    def test_cli_smart_page_specs(
        self,
        sample_pdf: Path,
        tmp_path: Path,
    ) -> None:
        """Supports open-ended ranges and keywords across CLI commands."""
        out_rev = tmp_path / "rev.pdf"
        rc = main([str(sample_pdf), "-o", "reverse", "-O", str(out_rev)])
        assert rc == 0
        assert page_numbers(out_rev) == [str(n) for n in range(10, 0, -1)]

        out_swap = tmp_path / "swap.pdf"
        rc = main([str(sample_pdf), "-o", "last,1", "-O", str(out_swap)])
        assert rc == 0
        assert page_numbers(out_swap) == [
            "10",
            "2",
            "3",
            "4",
            "5",
            "6",
            "7",
            "8",
            "9",
            "1",
        ]

        out_rm = tmp_path / "rm.pdf"
        assert main([str(sample_pdf), "-r", "6-", "-O", str(out_rm)]) == 0
        assert page_numbers(out_rm) == ["1", "2", "3", "4", "5"]

        out_odd = tmp_path / "odd.pdf"
        assert main([str(sample_pdf), "-e", "odd", "-O", str(out_odd)]) == 0
        assert page_numbers(out_odd) == ["1", "3", "5", "7", "9"]

        out_even = tmp_path / "even_rot.pdf"
        rc = main(
            [
                str(sample_pdf),
                "--rotate",
                "90",
                "--pages",
                "even",
                "-O",
                str(out_even),
            ]
        )
        assert rc == 0
        reader = PdfReader(str(out_even))
        assert [p.rotation for p in reader.pages[:6]] == [0, 90, 0, 90, 0, 90]
