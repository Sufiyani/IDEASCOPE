"""DOCX -> PDF with LibreOffice (headless), so the student can download both formats."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

TIMEOUT_SECONDS = 180


class PdfError(RuntimeError):
    pass


def soffice() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def docx_to_pdf(docx: Path) -> Path:
    """Write <name>.pdf next to the .docx and return its path, or raise PdfError."""
    binary = soffice()
    if binary is None:
        raise PdfError("LibreOffice is not installed")
    # a private profile folder: two conversions at the same time must not share one
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            binary,
            f"-env:UserInstallation=file://{profile}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(docx.parent),
            str(docx),
        ]
        try:
            result = subprocess.run(cmd, check=False, capture_output=True, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as exc:
            raise PdfError("LibreOffice timed out") from exc
    pdf = docx.with_suffix(".pdf")
    if result.returncode != 0 or not pdf.is_file():
        raise PdfError(result.stderr.decode("utf-8", "replace").strip()[:300] or "no PDF made")
    return pdf
