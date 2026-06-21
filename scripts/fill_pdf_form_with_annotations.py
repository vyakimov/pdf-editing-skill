#!/usr/bin/env python3
"""Fill flat/fixed-layout PDF forms from fields.json.

Despite the historical script name, the default mode burns text into the page via a
ReportLab overlay because that is more portable than viewer-dependent FreeText
annotations. Use --mode free-text if you explicitly want PDF annotation objects.
"""

from __future__ import annotations

import argparse
import io
import json
import textwrap
from typing import Any

from pypdf import PdfReader, PdfWriter


def hex_to_rgb(value: str) -> tuple[float, float, float]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        value = "0000cc"
    return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def page_meta(data: dict[str, Any], page_number: int) -> dict[str, Any]:
    for page in data.get("pages", []):
        if int(page["page_number"]) == page_number:
            return page
    raise ValueError(f"No page metadata for page {page_number}")


def box_to_pdf_top_origin(box: list[float], meta: dict[str, Any], pdf_width: float, pdf_height: float) -> list[float]:
    if "pdf_width" in meta:
        sx = pdf_width / float(meta["pdf_width"])
        sy = pdf_height / float(meta["pdf_height"])
    elif "image_width" in meta:
        sx = pdf_width / float(meta["image_width"])
        sy = pdf_height / float(meta["image_height"])
    else:
        raise ValueError("Page metadata must include pdf_width/pdf_height or image_width/image_height")
    return [box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy]


def wrap_lines(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    from reportlab.pdfbase.pdfmetrics import stringWidth

    lines: list[str] = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if stringWidth(candidate, font_name, font_size) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def draw_overlay_for_page(pdf_width: float, pdf_height: float, fields: list[dict[str, Any]], data: dict[str, Any]) -> bytes:
    from reportlab.pdfgen import canvas

    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=(pdf_width, pdf_height))

    for field in fields:
        entry = field.get("entry_text", {})
        text = entry.get("text")
        if text is None or str(text) == "":
            continue
        meta = page_meta(data, int(field["page_number"]))
        x0, top, x1, bottom = box_to_pdf_top_origin(field["entry_bounding_box"], meta, pdf_width, pdf_height)
        width = max(1.0, x1 - x0)
        height = max(1.0, bottom - top)
        font_name = entry.get("font", "Helvetica")
        font_size = float(entry.get("font_size", 10))
        color = hex_to_rgb(entry.get("font_color", "0000cc"))
        align = entry.get("align", "left")
        can.setFont(font_name, font_size)
        can.setFillColorRGB(*color)

        # Top-origin box -> ReportLab bottom-origin baseline positions.
        available_lines = max(1, int(height // (font_size * 1.15)))
        lines = wrap_lines(str(text), font_name, font_size, width)[:available_lines]
        y = pdf_height - top - font_size
        for line in lines:
            if align == "center":
                can.drawCentredString(x0 + width / 2, y, line)
            elif align == "right":
                can.drawRightString(x1, y, line)
            else:
                can.drawString(x0, y, line)
            y -= font_size * 1.15

    can.save()
    return packet.getvalue()


def fill_overlay(input_pdf: str, fields_json: str, output_pdf: str) -> int:
    with open(fields_json, encoding="utf-8") as handle:
        data = json.load(handle)
    reader = PdfReader(input_pdf, strict=False)
    writer = PdfWriter()
    count = 0

    fields_by_page: dict[int, list[dict[str, Any]]] = {}
    for field in data.get("form_fields", []):
        if field.get("entry_text", {}).get("text") not in (None, ""):
            fields_by_page.setdefault(int(field["page_number"]), []).append(field)
            count += 1

    for page_number, page in enumerate(reader.pages, 1):
        if page_number in fields_by_page:
            pdf_width = float(page.mediabox.width)
            pdf_height = float(page.mediabox.height)
            overlay_bytes = draw_overlay_for_page(pdf_width, pdf_height, fields_by_page[page_number], data)
            overlay_page = PdfReader(io.BytesIO(overlay_bytes)).pages[0]
            page.merge_page(overlay_page)
        writer.add_page(page)

    with open(output_pdf, "wb") as handle:
        writer.write(handle)
    return count


def fill_free_text(input_pdf: str, fields_json: str, output_pdf: str) -> int:
    from pypdf.annotations import FreeText

    with open(fields_json, encoding="utf-8") as handle:
        data = json.load(handle)
    reader = PdfReader(input_pdf, strict=False)
    writer = PdfWriter()
    writer.append(reader)
    count = 0

    for field in data.get("form_fields", []):
        entry = field.get("entry_text", {})
        text = entry.get("text")
        if text is None or str(text) == "":
            continue
        page_number = int(field["page_number"])
        page = reader.pages[page_number - 1]
        pdf_width = float(page.mediabox.width)
        pdf_height = float(page.mediabox.height)
        meta = page_meta(data, page_number)
        x0, top, x1, bottom = box_to_pdf_top_origin(field["entry_bounding_box"], meta, pdf_width, pdf_height)
        rect = (x0, pdf_height - bottom, x1, pdf_height - top)
        font_size = f"{float(entry.get('font_size', 10))}pt"
        annotation = FreeText(
            text=str(text),
            rect=rect,
            font=entry.get("font", "Helvetica"),
            font_size=font_size,
            font_color=entry.get("font_color", "0000cc").lstrip("#"),
            border_color=None,
            background_color=None,
        )
        writer.add_annotation(page_number=page_number - 1, annotation=annotation)
        count += 1

    with open(output_pdf, "wb") as handle:
        writer.write(handle)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("fields_json")
    parser.add_argument("output_pdf")
    parser.add_argument("--mode", choices=["overlay", "free-text"], default="overlay")
    args = parser.parse_args()
    if args.mode == "overlay":
        count = fill_overlay(args.input_pdf, args.fields_json, args.output_pdf)
    else:
        count = fill_free_text(args.input_pdf, args.fields_json, args.output_pdf)
    print(f"Filled {count} field(s) and wrote {args.output_pdf}")


if __name__ == "__main__":
    main()
