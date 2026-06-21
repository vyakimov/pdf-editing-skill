#!/usr/bin/env python3
"""Extract AcroForm field IDs, types, pages, rectangles, and legal values."""

from __future__ import annotations

import argparse
import json
from typing import Any, Iterable

from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject


def obj(value: Any) -> Any:
    return value.get_object() if isinstance(value, IndirectObject) else value


def pdf_name(value: Any) -> str | None:
    value = obj(value)
    if value is None:
        return None
    return str(value)


def inherited(widget: Any, key: str) -> Any:
    node = obj(widget)
    while node:
        if key in node:
            return obj(node[key])
        parent = node.get("/Parent")
        node = obj(parent) if parent else None
    return None


def full_field_id(widget: Any) -> str | None:
    node = obj(widget)
    parts: list[str] = []
    while node:
        name = node.get("/T")
        if name is not None:
            parts.append(str(obj(name)))
        parent = node.get("/Parent")
        node = obj(parent) if parent else None
    return ".".join(reversed(parts)) if parts else None


def rect_list(widget: Any) -> list[float] | None:
    rect = obj(widget).get("/Rect")
    if not rect:
        return None
    return [float(x) for x in rect]


def appearance_on_values(widget: Any) -> list[str]:
    widget = obj(widget)
    ap = obj(widget.get("/AP"))
    if not isinstance(ap, DictionaryObject):
        return []
    normal = obj(ap.get("/N"))
    if not isinstance(normal, DictionaryObject):
        return []
    values = []
    for key in normal.keys():
        name = str(key)
        if name != "/Off":
            values.append(name)
    return values


def parse_options(raw: Any) -> list[dict[str, str]]:
    raw = obj(raw)
    if not raw:
        return []
    options = []
    for item in raw:
        item = obj(item)
        if isinstance(item, (ArrayObject, list, tuple)) and len(item) >= 2:
            options.append({"value": str(obj(item[0])), "text": str(obj(item[1]))})
        else:
            options.append({"value": str(item), "text": str(item)})
    return options


def button_kind(widgets: list[dict[str, Any]], flags: int) -> str:
    # PDF /Ff bit 16 (1 << 15) marks radio buttons; bit 17 marks pushbuttons.
    if flags & (1 << 16):
        return "button"
    if flags & (1 << 15):
        return "radio_group"
    if len(widgets) > 1:
        # Multiple widgets sharing one field name are normally radio options.
        return "radio_group"
    return "checkbox"


def iter_widgets(reader: PdfReader) -> Iterable[dict[str, Any]]:
    for page_index, page in enumerate(reader.pages, 1):
        for annot_ref in page.get("/Annots", []) or []:
            annot = obj(annot_ref)
            if not isinstance(annot, DictionaryObject):
                continue
            if str(annot.get("/Subtype")) != "/Widget":
                continue
            field_id = full_field_id(annot)
            if not field_id:
                continue
            yield {
                "field_id": field_id,
                "page": page_index,
                "annotation": annot,
                "rect": rect_list(annot),
                "ft": pdf_name(inherited(annot, "/FT")),
                "flags": int(inherited(annot, "/Ff") or 0),
                "value": pdf_name(inherited(annot, "/V")),
                "default_value": pdf_name(inherited(annot, "/DV")),
                "options": parse_options(inherited(annot, "/Opt")),
                "on_values": appearance_on_values(annot),
            }


def get_field_info(reader: PdfReader) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for widget in iter_widgets(reader):
        grouped.setdefault(widget["field_id"], []).append(widget)

    fields: list[dict[str, Any]] = []
    for field_id, widgets in grouped.items():
        first = widgets[0]
        ft = first["ft"]
        base: dict[str, Any] = {
            "field_id": field_id,
            "page": first["page"],
            "rect": first["rect"],
            "current_value": first["value"],
            "default_value": first["default_value"],
            "flags": first["flags"],
        }

        if ft == "/Tx":
            base["type"] = "text"
        elif ft == "/Ch":
            base["type"] = "choice"
            base["choice_options"] = first["options"]
        elif ft == "/Btn":
            kind = button_kind(widgets, first["flags"])
            base["type"] = kind
            if kind == "checkbox":
                on_values = first["on_values"]
                base["checked_value"] = on_values[0] if on_values else "/Yes"
                base["unchecked_value"] = "/Off"
            elif kind == "radio_group":
                base.pop("rect", None)
                base["radio_options"] = []
                for widget in widgets:
                    for value in widget["on_values"] or []:
                        base["radio_options"].append(
                            {"value": value, "page": widget["page"], "rect": widget["rect"]}
                        )
        else:
            base["type"] = f"unknown:{ft}"

        fields.append(base)

    def sort_key(field: dict[str, Any]) -> tuple:
        rect = field.get("rect")
        if rect is None and field.get("radio_options"):
            rect = field["radio_options"][0].get("rect")
        rect = rect or [0, 0, 0, 0]
        return (field.get("page", 0), -float(rect[3]), float(rect[0]), field.get("field_id", ""))

    fields.sort(key=sort_key)
    return fields


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("output_json")
    parser.add_argument("--password")
    args = parser.parse_args()

    reader = PdfReader(args.input_pdf, strict=False)
    if reader.is_encrypted and args.password:
        reader.decrypt(args.password)
    fields = get_field_info(reader)
    with open(args.output_json, "w", encoding="utf-8") as handle:
        json.dump(fields, handle, indent=2, ensure_ascii=False)
    print(f"Wrote {len(fields)} field(s) to {args.output_json}")


if __name__ == "__main__":
    main()
