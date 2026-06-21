#!/usr/bin/env python3
"""OCR a scanned PDF by rendering pages then passing images to Tesseract."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from PIL import Image

from convert_pdf_to_images import parse_pages


def render_page(pdf, page_number: int, dpi: int) -> Image.Image:
    scale = dpi / 72.0
    bitmap = pdf[page_number - 1].render(scale=scale)
    return bitmap.to_pil().convert("RGB")


def ocr_pdf(pdf_path: str, pages_spec: str | None, dpi: int, lang: str, output: str | None) -> str:
    if not shutil.which("tesseract"):
        raise SystemExit("The pytesseract Python package is installed, but the `tesseract` binary is not on PATH. Install tesseract-ocr or use visual/LLM extraction for small snippets.")
    import pypdfium2 as pdfium
    import pytesseract

    pdf = pdfium.PdfDocument(pdf_path)
    pages = parse_pages(pages_spec, len(pdf))
    chunks = []
    for page_number in pages:
        image = render_page(pdf, page_number, dpi)
        text = pytesseract.image_to_string(image, lang=lang)
        chunks.append(f"--- Page {page_number} ---\n{text.rstrip()}\n")
        print(f"OCRed page {page_number}", file=sys.stderr)
    result = "\n".join(chunks)
    if output:
        Path(output).write_text(result, encoding="utf-8")
        print(f"Wrote {output}", file=sys.stderr)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("--pages")
    parser.add_argument("--dpi", type=int, default=250)
    parser.add_argument("--lang", default="eng")
    parser.add_argument("--output")
    args = parser.parse_args()
    print(ocr_pdf(args.input_pdf, args.pages, args.dpi, args.lang, args.output))


if __name__ == "__main__":
    main()
