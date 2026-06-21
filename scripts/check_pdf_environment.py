#!/usr/bin/env python3
"""Report local PDF Python packages and system binaries."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
from typing import Any


PYTHON_MODULES = ["pypdf", "pdfplumber", "reportlab", "pypdfium2", "pdf2image", "pytesseract", "fitz", "PIL"]
SYSTEM_BINARIES = ["qpdf", "pdftotext", "pdfimages", "pdfinfo", "pdftoppm", "tesseract", "magick"]
CORE_MODULES = ["pypdf", "pdfplumber", "reportlab", "pypdfium2", "PIL"]


def check_environment() -> dict[str, Any]:
    modules = {name: bool(importlib.util.find_spec(name)) for name in PYTHON_MODULES}
    binaries = {name: shutil.which(name) for name in SYSTEM_BINARIES}
    return {
        "python_modules": modules,
        "system_binaries": binaries,
        "core_ready": all(modules.get(name, False) for name in CORE_MODULES),
        "ocr_ready": bool(modules.get("pytesseract") and binaries.get("tesseract")),
        "redaction_ready": bool(modules.get("fitz")),
        "poppler_ready": bool(binaries.get("pdftotext") and binaries.get("pdfinfo") and binaries.get("pdftoppm")),
        "qpdf_ready": bool(binaries.get("qpdf")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()
    result = check_environment()
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    print("Python modules:")
    for name, ok in result["python_modules"].items():
        print(f"  {name}: {'yes' if ok else 'no'}")
    print("System binaries:")
    for name, path in result["system_binaries"].items():
        print(f"  {name}: {path or 'no'}")
    print("Readiness:")
    for key in ["core_ready", "ocr_ready", "redaction_ready", "poppler_ready", "qpdf_ready"]:
        print(f"  {key}: {'yes' if result[key] else 'no'}")


if __name__ == "__main__":
    main()
