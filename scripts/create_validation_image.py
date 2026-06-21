#!/usr/bin/env python3
"""Draw label/entry boxes from fields.json on a rendered page image."""

from __future__ import annotations

import argparse
import json
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def page_info(data: dict[str, Any], page_number: int) -> dict[str, Any]:
    for page in data.get("pages", []):
        if int(page["page_number"]) == page_number:
            return page
    raise SystemExit(f"No page metadata for page {page_number}")


def to_image_box(box: list[float], page: dict[str, Any], image_size: tuple[int, int]) -> list[float]:
    image_w, image_h = image_size
    if "image_width" in page:
        sx = image_w / float(page["image_width"])
        sy = image_h / float(page["image_height"])
    else:
        sx = image_w / float(page["pdf_width"])
        sy = image_h / float(page["pdf_height"])
    return [box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy]


def draw_validation(page_number: int, fields_json: str, input_image: str, output_image: str) -> None:
    with open(fields_json, encoding="utf-8") as handle:
        data = json.load(handle)
    image = Image.open(input_image).convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    info = page_info(data, page_number)
    count = 0
    for field in data.get("form_fields", []):
        if int(field["page_number"]) != page_number:
            continue
        desc = field.get("description") or field.get("field_label") or "field"
        label_box = field.get("label_bounding_box")
        entry_box = field.get("entry_bounding_box")
        if label_box:
            box = to_image_box(label_box, info, image.size)
            draw.rectangle(box, outline="royalblue", width=2)
            count += 1
        if entry_box:
            box = to_image_box(entry_box, info, image.size)
            draw.rectangle(box, outline="red", width=2)
            draw.text((box[0], max(0, box[1] - 12)), desc[:80], fill="red", font=font)
            count += 1
    image.save(output_image)
    print(f"Created {output_image} with {count} box(es)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page_number", type=int)
    parser.add_argument("fields_json")
    parser.add_argument("input_image")
    parser.add_argument("output_image")
    args = parser.parse_args()
    draw_validation(args.page_number, args.fields_json, args.input_image, args.output_image)


if __name__ == "__main__":
    main()
