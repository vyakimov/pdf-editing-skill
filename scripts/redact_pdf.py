#!/usr/bin/env python3
"""Apply true PDF redactions from top-origin PDF-point rectangles."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_redactions(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, list):
        return data
    return data.get("redactions", [])


def redact_pdf(input_pdf: str, redactions_json: str, output_pdf: str) -> int:
    try:
        import fitz
    except Exception as exc:
        raise SystemExit("PyMuPDF is required for true redaction. Install it with `python -m pip install PyMuPDF`.") from exc

    redactions = load_redactions(redactions_json)
    doc = fitz.open(input_pdf)
    count = 0
    for item in redactions:
        page_number = int(item["page"])
        rect = item["rect"]
        page = doc[page_number - 1]
        annot = page.add_redact_annot(
            fitz.Rect(float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])),
            text=str(item.get("text", "")),
            fill=(0, 0, 0),
            text_color=(1, 1, 1),
        )
        annot.update()
        count += 1
    for page in doc:
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
    output = Path(output_pdf)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output, garbage=4, deflate=True, clean=True)
    doc.close()
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("redactions_json", help='JSON list or {"redactions": [{"page": 1, "rect": [x0, top, x1, bottom]}]}')
    parser.add_argument("output_pdf")
    args = parser.parse_args()
    count = redact_pdf(args.input_pdf, args.redactions_json, args.output_pdf)
    print(f"Applied {count} redaction(s) and wrote {args.output_pdf}")


if __name__ == "__main__":
    main()
