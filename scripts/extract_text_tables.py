#!/usr/bin/env python3
"""Extract text and tables from PDFs with pdfplumber."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import pdfplumber


def parse_pages(spec: str | None, page_count: int) -> list[int]:
    if not spec:
        return list(range(1, page_count + 1))
    out: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            left, right = part.split("-", 1)
            start = int(left) if left else 1
            end = page_count if right in {"", "end"} else int(right)
            out.update(range(start, end + 1))
        else:
            out.add(int(part))
    return [p for p in sorted(out) if 1 <= p <= page_count]


def extract(path: str, pages_spec: str | None, layout: bool) -> dict[str, Any]:
    result: dict[str, Any] = {"path": str(Path(path).resolve()), "pages": []}
    with pdfplumber.open(path) as pdf:
        for page_number in parse_pages(pages_spec, len(pdf.pages)):
            page = pdf.pages[page_number - 1]
            text = page.extract_text(layout=layout) or ""
            tables = page.extract_tables() or []
            result["pages"].append(
                {
                    "page_number": page_number,
                    "width": float(page.width),
                    "height": float(page.height),
                    "text": text,
                    "tables": tables,
                    "word_count": len(page.extract_words() or []),
                    "table_count": len(tables),
                }
            )
    return result


def write_csv_tables(data: dict[str, Any], output_dir: str) -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    table_count = 0
    for page in data["pages"]:
        for idx, table in enumerate(page["tables"], 1):
            table_count += 1
            path = out / f"page_{page['page_number']:03d}_table_{idx:02d}.csv"
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerows(table)
            print(path)
    print(f"Wrote {table_count} table CSV file(s)", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("--pages", help="1-based page spec, e.g. 1,3-5")
    parser.add_argument("--layout", action="store_true", help="Ask pdfplumber to preserve text layout")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--tables-csv-dir", help="Write extracted tables to one CSV per table")
    args = parser.parse_args()

    data = extract(args.input_pdf, args.pages, args.layout)
    if args.tables_csv_dir:
        write_csv_tables(data, args.tables_csv_dir)
    if args.format == "json":
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        for page in data["pages"]:
            print(f"\n--- Page {page['page_number']} ---\n")
            print(page["text"])
            if page["tables"]:
                print(f"\n[Detected {len(page['tables'])} table(s); use --format json or --tables-csv-dir to inspect them.]", file=sys.stderr)


if __name__ == "__main__":
    main()
