#!/usr/bin/env python3
"""Render PDF pages to PNG images for visual QA, using pypdfium2 first."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image


def parse_pages(spec: str | None, page_count: int) -> list[int]:
    if not spec:
        return list(range(1, page_count + 1))
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            left, right = part.split("-", 1)
            start = int(left) if left else 1
            end = page_count if right in {"", "end"} else int(right)
            pages.update(range(start, end + 1))
        else:
            pages.add(int(part))
    return [p for p in sorted(pages) if 1 <= p <= page_count]


def maybe_resize(image: Image.Image, max_dim: int | None) -> Image.Image:
    if not max_dim:
        return image
    width, height = image.size
    if width <= max_dim and height <= max_dim:
        return image
    scale = min(max_dim / width, max_dim / height)
    return image.resize((int(width * scale), int(height * scale)), Image.Resampling.LANCZOS)


def render_with_pdfium(pdf_path: str, output_dir: str, dpi: int, max_dim: int | None, pages_spec: str | None) -> None:
    import pypdfium2 as pdfium

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pdf = pdfium.PdfDocument(pdf_path)
    pages = parse_pages(pages_spec, len(pdf))
    scale = dpi / 72.0
    for page_number in pages:
        page = pdf[page_number - 1]
        bitmap = page.render(scale=scale)
        image = bitmap.to_pil()
        image = maybe_resize(image, max_dim)
        output = out / f"page_{page_number:03d}.png"
        image.save(output)
        print(f"Saved page {page_number} as {output} (size: {image.size[0]}x{image.size[1]})")
    print(f"Rendered {len(pages)} page(s)")


def render_with_pdf2image(pdf_path: str, output_dir: str, dpi: int, max_dim: int | None, pages_spec: str | None) -> None:
    from pdf2image import convert_from_path
    from pypdf import PdfReader

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    page_count = len(PdfReader(pdf_path, strict=False).pages)
    pages = parse_pages(pages_spec, page_count)
    for page_number in pages:
        images = convert_from_path(pdf_path, dpi=dpi, first_page=page_number, last_page=page_number)
        image = maybe_resize(images[0], max_dim)
        output = out / f"page_{page_number:03d}.png"
        image.save(output)
        print(f"Saved page {page_number} as {output} (size: {image.size[0]}x{image.size[1]})")
    print(f"Rendered {len(pages)} page(s)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("output_dir")
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--max-dim", type=int, default=1600, help="Resize output so longest side is at most this many pixels; 0 disables")
    parser.add_argument("--pages", help="1-based page spec, e.g. 1,3-5,8-end")
    parser.add_argument("--backend", choices=["pdfium", "pdf2image"], default="pdfium")
    args = parser.parse_args()
    max_dim = args.max_dim or None
    if args.backend == "pdfium":
        render_with_pdfium(args.input_pdf, args.output_dir, args.dpi, max_dim, args.pages)
    else:
        render_with_pdf2image(args.input_pdf, args.output_dir, args.dpi, max_dim, args.pages)


if __name__ == "__main__":
    main()
