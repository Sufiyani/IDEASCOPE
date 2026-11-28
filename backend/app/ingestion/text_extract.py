"""
IdeaScope – Text extraction from PDF, DOCX, TXT.
Owner: Member 3 (Sarmad Arshad)

Extracts text content from uploaded documents.
Handles empty/corrupt/scanned files with clear errors.
"""

from __future__ import annotations

from pathlib import Path

import docx
import pymupdf  # PyMuPDF (fitz)


class TextExtractionError(Exception):
    """Raised when text extraction fails."""

    pass


def extract_text_from_file(file_path: str | Path) -> str:
    """
    Extract text from PDF, DOCX, or TXT file.

    Args:
        file_path: Path to the document file.

    Returns:
        Extracted text content (stripped).

    Raises:
        TextExtractionError: If extraction fails or file is unsupported.
    """
    path = Path(file_path)
    if not path.exists():
        raise TextExtractionError(f"File not found: {path}")

    ext = path.suffix.lower()

    try:
        if ext == ".pdf":
            text = _extract_pdf(path)
        elif ext == ".docx":
            text = _extract_docx(path)
        elif ext == ".txt":
            text = _extract_txt(path)
        else:
            raise TextExtractionError(f"Unsupported file type: {ext}")

        # Clean up whitespace
        text = text.strip()

        # Check if empty
        if not text:
            raise TextExtractionError("No text content found (file may be empty or scanned)")

        return text

    except TextExtractionError:
        raise
    except Exception as e:
        raise TextExtractionError(f"Extraction failed: {e!s}") from e


def _extract_pdf(path: Path) -> str:
    """Extract text from PDF using PyMuPDF."""
    try:
        doc = pymupdf.open(path)
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        doc.close()
        return "\n".join(text_parts)
    except Exception as e:
        raise TextExtractionError(f"PDF extraction failed: {e!s}") from e


def _extract_docx(path: Path) -> str:
    """Extract text from DOCX using python-docx."""
    try:
        doc = docx.Document(path)
        paragraphs = [p.text for p in doc.paragraphs]
        return "\n".join(paragraphs)
    except Exception as e:
        raise TextExtractionError(f"DOCX extraction failed: {e!s}") from e


def _extract_txt(path: Path) -> str:
    """Extract text from plain TXT file."""
    try:
        # Try UTF-8 first, fall back to latin-1
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return path.read_text(encoding="latin-1")
    except Exception as e:
        raise TextExtractionError(f"TXT extraction failed: {e!s}") from e
