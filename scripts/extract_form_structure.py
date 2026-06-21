#!/usr/bin/env python3
"""Extract labels, lines, rectangles, and likely checkboxes from a flat PDF."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from typing import Any

import pdfplumber


def rounded_rect(x0: float, top: float, x1: float, bottom: float) -> dict[str, float]:
    return {
        "x0": round(float(x0), 1),
        "top": round(float(top), 1),
        "x1": round(float(x1), 1),
        "bottom": round(float(bottom), 1),
    }


def extract_form_structure(pdf_path: str) -> dict[str, Any]:
    structure: dict[str, Any] = {
        "coordinate_system": "top_origin_pdf_points",
        "pages": [],
        "labels": [],
        "lines": [],
        "rectangles": [],
        "checkboxes": [],
        "row_boundaries": [],
    }

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            structure["pages"].append(
                {"page_number": page_num, "pdf_width": float(page.width), "pdf_height": float(page.height)}
            )

            for word in page.extract_words(use_text_flow=True, keep_blank_chars=False) or []:
                structure["labels"].append(
                    {
                        "page": page_num,
                        "text": word.get("text", ""),
                        **rounded_rect(word["x0"], word["top"], word["x1"], word["bottom"]),
                    }
                )

            # Horizontal and vertical line art often defines form cells and writing baselines.
            for line in page.lines:
                x0, x1 = float(line["x0"]), float(line["x1"])
                top, bottom = float(line["top"]), float(line["bottom"])
                width = abs(x1 - x0)
                height = abs(bottom - top)
                orientation = "horizontal" if width >= height else "vertical"
                if width < 3 and height < 3:
                    continue
                structure["lines"].append(
                    {
                        "page": page_num,
                        "orientation": orientation,
                        **rounded_rect(x0, top, x1, bottom),
                    }
                )

            for rect in page.rects:
                x0, x1 = float(rect["x0"]), float(rect["x1"])
                top, bottom = float(rect["top"]), float(rect["bottom"])
                width = abs(x1 - x0)
                height = abs(bottom - top)
                entry = {"page": page_num, **rounded_rect(x0, top, x1, bottom)}
                structure["rectangles"].append(entry)
                if 4 <= width <= 22 and 4 <= height <= 22 and abs(width - height) <= 4:
                    structure["checkboxes"].append(
                        {
                            **entry,
                            "center_x": round((x0 + x1) / 2, 1),
                            "center_y": round((top + bottom) / 2, 1),
                        }
                    )

    horizontal_by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for line in structure["lines"]:
        if line["orientation"] == "horizontal" and abs(line["x1"] - line["x0"]) >= 40:
            horizontal_by_page[int(line["page"])].append(line)

    for page_num, lines in horizontal_by_page.items():
        ys = sorted({round((line["top"] + line["bottom"]) / 2, 1) for line in lines})
        for y0, y1 in zip(ys, ys[1:]):
            if y1 - y0 >= 4:
                structure["row_boundaries"].append(
                    {"page": page_num, "row_top": y0, "row_bottom": y1, "row_height": round(y1 - y0, 1)}
                )
    return structure


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("output_json")
    args = parser.parse_args()
    structure = extract_form_structure(args.input_pdf)
    with open(args.output_json, "w", encoding="utf-8") as handle:
        json.dump(structure, handle, indent=2, ensure_ascii=False)
    print(f"Found {len(structure['labels'])} labels, {len(structure['lines'])} lines, {len(structure['checkboxes'])} likely checkboxes")
    print(f"Wrote {args.output_json}")


if __name__ == "__main__":
    main()
