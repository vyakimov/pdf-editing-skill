#!/usr/bin/env python3
"""Split, merge, and rotate PDFs with pypdf."""

from __future__ import annotations

import argparse
from pathlib import Path

from pypdf import PdfReader, PdfWriter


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


def write_pdf(writer: PdfWriter, output_pdf: str) -> None:
    output = Path(output_pdf)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "wb") as handle:
        writer.write(handle)


def merge(output_pdf: str, input_pdfs: list[str]) -> None:
    writer = PdfWriter()
    for path in input_pdfs:
        reader = PdfReader(path, strict=False)
        for page in reader.pages:
            writer.add_page(page)
    write_pdf(writer, output_pdf)
    print(f"Merged {len(input_pdfs)} PDF(s) into {output_pdf}")


def extract(input_pdf: str, output_pdf: str, pages_spec: str | None) -> None:
    reader = PdfReader(input_pdf, strict=False)
    pages = parse_pages(pages_spec, len(reader.pages))
    writer = PdfWriter()
    for page_number in pages:
        writer.add_page(reader.pages[page_number - 1])
    write_pdf(writer, output_pdf)
    print(f"Extracted {len(pages)} page(s) from {input_pdf} into {output_pdf}")


def rotate(input_pdf: str, output_pdf: str, pages_spec: str | None, degrees: int) -> None:
    if degrees % 90 != 0:
        raise SystemExit("--degrees must be a multiple of 90")
    reader = PdfReader(input_pdf, strict=False)
    pages = set(parse_pages(pages_spec, len(reader.pages)))
    writer = PdfWriter()
    for page_number, page in enumerate(reader.pages, 1):
        if page_number in pages:
            page.rotate(degrees)
        writer.add_page(page)
    write_pdf(writer, output_pdf)
    print(f"Rotated {len(pages)} page(s) by {degrees} degrees into {output_pdf}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    merge_parser = subparsers.add_parser("merge", help="Merge PDFs in order")
    merge_parser.add_argument("output_pdf")
    merge_parser.add_argument("input_pdfs", nargs="+")

    extract_parser = subparsers.add_parser("extract", help="Extract selected pages")
    extract_parser.add_argument("input_pdf")
    extract_parser.add_argument("output_pdf")
    extract_parser.add_argument("--pages", required=True, help="1-based page spec, e.g. 1,3-5,8-end")

    rotate_parser = subparsers.add_parser("rotate", help="Rotate selected pages")
    rotate_parser.add_argument("input_pdf")
    rotate_parser.add_argument("output_pdf")
    rotate_parser.add_argument("--pages", help="1-based page spec; default is all pages")
    rotate_parser.add_argument("--degrees", type=int, required=True, help="Clockwise rotation, multiple of 90")

    args = parser.parse_args()
    if args.command == "merge":
        merge(args.output_pdf, args.input_pdfs)
    elif args.command == "extract":
        extract(args.input_pdf, args.output_pdf, args.pages)
    elif args.command == "rotate":
        rotate(args.input_pdf, args.output_pdf, args.pages, args.degrees)


if __name__ == "__main__":
    main()
