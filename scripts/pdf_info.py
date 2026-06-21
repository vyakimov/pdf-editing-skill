#!/usr/bin/env python3
"""Quickly inspect a PDF before choosing a processing route."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from pypdf import PdfReader


def _safe_text(page, limit: int = 2000) -> str:
    try:
        return (page.extract_text() or "")[:limit]
    except Exception as exc:  # pragma: no cover - depends on malformed PDFs
        return f"<extract_text failed: {exc}>"


def _pdfplumber_probe(path: str, max_pages: int, password: str | None = None) -> dict[str, Any]:
    try:
        import pdfplumber
    except Exception as exc:
        return {"available": False, "error": str(exc)}

    out: dict[str, Any] = {"available": True, "pages": []}
    try:
        with pdfplumber.open(path, password=password) as pdf:
            for i, page in enumerate(pdf.pages[:max_pages], 1):
                words = page.extract_words() or []
                tables = page.extract_tables() or []
                out["pages"].append(
                    {
                        "page_number": i,
                        "word_count": len(words),
                        "char_count": len(page.chars),
                        "line_count": len(page.lines),
                        "rect_count": len(page.rects),
                        "table_count": len(tables),
                    }
                )
    except Exception as exc:
        out["error"] = str(exc)
    return out


def inspect_pdf(path: str, password: str | None = None, max_pages: int = 5) -> dict[str, Any]:
    reader = PdfReader(path, strict=False)
    encrypted = bool(reader.is_encrypted)
    decrypt_result = None
    if encrypted and not password:
        return {
            "path": str(Path(path).resolve()),
            "encrypted": True,
            "decrypt_result": None,
            "page_count": None,
            "metadata": {},
            "has_acroform": False,
            "fillable_field_count": None,
            "fillable_field_names": [],
            "pages_sampled": [],
            "pdfplumber_probe": {"available": None, "error": "PDF is encrypted; provide --password to inspect it"},
            "scanned_or_image_heavy_suspect": None,
            "error": "PDF is encrypted; password required",
        }
    if encrypted and password:
        decrypt_result = reader.decrypt(password)
        if not decrypt_result:
            return {
                "path": str(Path(path).resolve()),
                "encrypted": True,
                "decrypt_result": decrypt_result,
                "page_count": None,
                "metadata": {},
                "has_acroform": False,
                "fillable_field_count": None,
                "fillable_field_names": [],
                "pages_sampled": [],
                "pdfplumber_probe": {"available": None, "error": "PDF decryption failed"},
                "scanned_or_image_heavy_suspect": None,
                "error": "PDF decryption failed",
            }

    pages = []
    text_chars = 0
    for i, page in enumerate(reader.pages[:max_pages], 1):
        media = page.mediabox
        text = _safe_text(page)
        text_chars += len(text.strip())
        page_info: dict[str, Any] = {
            "page_number": i,
            "width": float(media.width),
            "height": float(media.height),
            "rotation": int(page.get("/Rotate", 0) or 0),
            "sample_text_chars": len(text.strip()),
            "sample_text": text[:500],
        }
        try:
            page_info["image_count"] = len(getattr(page, "images", []) or [])
        except Exception:
            page_info["image_count"] = None
        pages.append(page_info)

    fields = reader.get_fields() or {}
    root = reader.trailer.get("/Root", {})
    acroform = root.get("/AcroForm") if root else None

    result = {
        "path": str(Path(path).resolve()),
        "encrypted": encrypted,
        "decrypt_result": decrypt_result,
        "page_count": len(reader.pages),
        "metadata": {str(k): str(v) for k, v in (reader.metadata or {}).items()},
        "has_acroform": bool(acroform),
        "fillable_field_count": len(fields),
        "fillable_field_names": list(fields.keys()),
        "pages_sampled": pages,
        "pdfplumber_probe": _pdfplumber_probe(path, max_pages=max_pages, password=password),
    }
    sampled_pages = max(1, min(max_pages, len(reader.pages)))
    result["scanned_or_image_heavy_suspect"] = text_chars < 20 * sampled_pages
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    parser.add_argument("--password")
    parser.add_argument("--max-pages", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(inspect_pdf(args.pdf, args.password, args.max_pages), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
