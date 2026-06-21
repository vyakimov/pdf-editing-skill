#!/usr/bin/env python3
"""Validate flat-form fields.json bounding boxes before drawing text."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Any


@dataclass
class Box:
    page: int
    kind: str
    description: str
    rect: list[float]
    field_index: int


def intersects(a: list[float], b: list[float]) -> bool:
    return not (a[0] >= b[2] or a[2] <= b[0] or a[1] >= b[3] or a[3] <= b[1])


def page_bounds(data: dict[str, Any], page_number: int) -> tuple[float, float] | None:
    for page in data.get("pages", []):
        if int(page["page_number"]) == page_number:
            if "pdf_width" in page:
                return float(page["pdf_width"]), float(page["pdf_height"])
            if "image_width" in page:
                return float(page["image_width"]), float(page["image_height"])
    return None


def validate(data: dict[str, Any]) -> list[str]:
    messages = [f"Read {len(data.get('form_fields', []))} field(s)"]
    boxes: list[Box] = []
    has_error = False

    for field_index, field in enumerate(data.get("form_fields", [])):
        page = int(field["page_number"])
        desc = field.get("description") or field.get("field_label") or f"field on page {page}"
        for kind in ("label_bounding_box", "entry_bounding_box"):
            rect = field.get(kind)
            if not rect:
                continue
            rect = [float(x) for x in rect]
            if rect[2] <= rect[0] or rect[3] <= rect[1]:
                has_error = True
                messages.append(f"FAILURE: {desc}: {kind} has non-positive size: {rect}")
            bounds = page_bounds(data, page)
            if bounds:
                width, height = bounds
                if rect[0] < 0 or rect[1] < 0 or rect[2] > width or rect[3] > height:
                    has_error = True
                    messages.append(f"FAILURE: {desc}: {kind} outside page bounds {width}x{height}: {rect}")
            boxes.append(Box(page, kind.replace("_bounding_box", ""), desc, rect, field_index))

        entry = field.get("entry_bounding_box")
        text = field.get("entry_text", {})
        if entry and text.get("text"):
            font_size = float(text.get("font_size", 10))
            height = float(entry[3]) - float(entry[1])
            width = float(entry[2]) - float(entry[0])
            if height < font_size * 0.8:
                has_error = True
                messages.append(f"FAILURE: {desc}: entry box height {height:.1f} is tight for font size {font_size}")
            if width < font_size and len(str(text.get("text", ""))) > 1:
                has_error = True
                messages.append(f"FAILURE: {desc}: entry box width {width:.1f} is too narrow for text")

    for i, left in enumerate(boxes):
        for right in boxes[i + 1 :]:
            if left.page != right.page:
                continue
            if intersects(left.rect, right.rect):
                same_field = left.field_index == right.field_index
                entry_entry = left.kind == "entry" and right.kind == "entry"
                severity = "FAILURE" if entry_entry and not same_field else "WARNING"
                has_error = has_error or severity == "FAILURE"
                messages.append(
                    f"{severity}: page {left.page}: {left.kind} box for {left.description!r} {left.rect} overlaps "
                    f"{right.kind} box for {right.description!r} {right.rect}"
                )
                if len(messages) >= 40:
                    messages.append("Stopping after 40 messages; fix bounding boxes and rerun.")
                    return messages

    if not has_error:
        messages.append("SUCCESS: all bounding boxes look valid")
    return messages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fields_json")
    args = parser.parse_args()
    with open(args.fields_json, encoding="utf-8") as handle:
        data = json.load(handle)
    messages = validate(data)
    for msg in messages:
        print(msg)
    if any(msg.startswith("FAILURE") for msg in messages):
        sys.exit(1)


if __name__ == "__main__":
    main()
