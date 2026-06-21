#!/usr/bin/env python3
"""Fill AcroForm fields using field IDs and exact checkbox/radio values.

Default output is visually stable: it updates the AcroForm dictionaries, draws a
visible overlay for filled values, and removes the filled widget annotations so
PDF renderers cannot hide the overlay behind empty appearance streams. Use
--appearance preserve for a purely interactive AcroForm update.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, BooleanObject, DictionaryObject, IndirectObject, NameObject, TextStringObject

from extract_form_field_info import appearance_on_values, full_field_id, get_field_info, inherited, obj


def load_values(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    if isinstance(raw, dict):
        return raw
    values: dict[str, Any] = {}
    for item in raw:
        if "field_id" not in item:
            raise SystemExit(f"Missing field_id in value row: {item}")
        if "value" in item:
            values[item["field_id"]] = item["value"]
    return values


def normalize_name(value: Any) -> str:
    text = str(value)
    return text if text.startswith("/") else f"/{text}"


def validate_values(field_info: list[dict[str, Any]], values: dict[str, Any]) -> list[str]:
    by_id = {field["field_id"]: field for field in field_info}
    errors: list[str] = []
    for field_id, value in values.items():
        field = by_id.get(field_id)
        if not field:
            errors.append(f"ERROR: {field_id!r} is not a valid field ID")
            continue
        typ = field.get("type")
        if typ == "checkbox":
            allowed = {field.get("checked_value"), field.get("unchecked_value")}
            if normalize_name(value) not in allowed and str(value) not in allowed:
                errors.append(f"ERROR: invalid value {value!r} for checkbox {field_id!r}; use one of {sorted(allowed)}")
        elif typ == "radio_group":
            allowed = {opt["value"] for opt in field.get("radio_options", [])}
            if normalize_name(value) not in allowed and str(value) not in allowed:
                errors.append(f"ERROR: invalid value {value!r} for radio group {field_id!r}; use one of {sorted(allowed)}")
        elif typ == "choice":
            allowed = {opt["value"] for opt in field.get("choice_options", [])}
            if allowed and str(value) not in allowed:
                errors.append(f"ERROR: invalid value {value!r} for choice field {field_id!r}; use one of {sorted(allowed)}")
    return errors


def top_field(widget: Any) -> DictionaryObject:
    node = obj(widget)
    while node.get("/Parent"):
        node = obj(node["/Parent"])
    return node


def set_button_value(widget: DictionaryObject, raw_value: Any) -> None:
    value = normalize_name(raw_value)
    on_values = set(appearance_on_values(widget))
    field = top_field(widget)
    field[NameObject("/V")] = NameObject(value)
    if value == "/Off":
        widget[NameObject("/AS")] = NameObject("/Off")
    elif value in on_values:
        widget[NameObject("/AS")] = NameObject(value)
    else:
        # Radio groups share the same field value; non-selected widgets must be Off.
        widget[NameObject("/AS")] = NameObject("/Off")


def set_non_button_value(widget: DictionaryObject, raw_value: Any) -> None:
    value = TextStringObject(str(raw_value))
    widget[NameObject("/V")] = value
    field = top_field(widget)
    field[NameObject("/V")] = value


def manually_sync_widgets(writer: PdfWriter, values: dict[str, Any]) -> None:
    for page in writer.pages:
        for annot_ref in page.get("/Annots", []) or []:
            annot = obj(annot_ref)
            if not isinstance(annot, DictionaryObject):
                continue
            if str(annot.get("/Subtype")) != "/Widget":
                continue
            field_id = full_field_id(annot)
            if field_id not in values:
                continue
            ft = str(inherited(annot, "/FT"))
            if ft == "/Btn":
                set_button_value(annot, values[field_id])
            else:
                set_non_button_value(annot, values[field_id])


def hex_to_rgb(value: str) -> tuple[float, float, float]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        value = "0000cc"
    return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def draw_checkmark(can, rect: list[float]) -> None:
    x0, y0, x1, y1 = [float(x) for x in rect]
    pad = max(1.0, min(x1 - x0, y1 - y0) * 0.18)
    can.setLineWidth(1.2)
    can.line(x0 + pad, y0 + pad, x1 - pad, y1 - pad)
    can.line(x0 + pad, y1 - pad, x1 - pad, y0 + pad)


def overlay_entries(field_info: list[dict[str, Any]], values: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    entries: dict[int, list[dict[str, Any]]] = {}
    for field in field_info:
        field_id = field["field_id"]
        if field_id not in values:
            continue
        typ = field.get("type")
        value = values[field_id]
        if typ in {"text", "choice"}:
            if str(value) == "":
                continue
            entries.setdefault(int(field.get("page", 1)), []).append({"kind": "text", "rect": field.get("rect"), "text": str(value)})
        elif typ == "checkbox":
            if normalize_name(value) != field.get("unchecked_value", "/Off"):
                entries.setdefault(int(field.get("page", 1)), []).append({"kind": "check", "rect": field.get("rect")})
        elif typ == "radio_group":
            selected = normalize_name(value)
            for opt in field.get("radio_options", []):
                if opt.get("value") == selected:
                    entries.setdefault(int(opt.get("page", field.get("page", 1))), []).append({"kind": "check", "rect": opt.get("rect")})
    return entries


def add_visible_overlay(writer: PdfWriter, field_info: list[dict[str, Any]], values: dict[str, Any], color: str = "0000cc") -> None:
    from reportlab.pdfgen import canvas

    by_page = overlay_entries(field_info, values)
    rgb = hex_to_rgb(color)
    for page_number, entries in by_page.items():
        page = writer.pages[page_number - 1]
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        packet = io.BytesIO()
        can = canvas.Canvas(packet, pagesize=(width, height))
        can.setFillColorRGB(*rgb)
        can.setStrokeColorRGB(*rgb)
        for entry in entries:
            rect = entry.get("rect")
            if not rect:
                continue
            x0, y0, x1, y1 = [float(x) for x in rect]
            if entry["kind"] == "check":
                draw_checkmark(can, [x0, y0, x1, y1])
            else:
                font_size = min(11.0, max(7.0, (y1 - y0) * 0.62))
                can.setFont("Helvetica", font_size)
                baseline = y0 + max(1.0, (y1 - y0 - font_size) / 2)
                can.drawString(x0 + 2, baseline, entry["text"])
        can.save()
        overlay_page = PdfReader(io.BytesIO(packet.getvalue())).pages[0]
        page.merge_page(overlay_page)


def remove_filled_widgets(writer: PdfWriter, values: dict[str, Any]) -> None:
    for page in writer.pages:
        annots = page.get("/Annots")
        if not annots:
            continue
        kept = ArrayObject()
        for annot_ref in annots:
            annot = obj(annot_ref)
            is_filled_widget = (
                isinstance(annot, DictionaryObject)
                and str(annot.get("/Subtype")) == "/Widget"
                and full_field_id(annot) in values
            )
            if not is_filled_widget:
                kept.append(annot_ref)
        if kept:
            page[NameObject("/Annots")] = kept
        else:
            try:
                del page[NameObject("/Annots")]
            except KeyError:
                pass


def set_need_appearances(writer: PdfWriter, enabled: bool) -> None:
    try:
        writer.set_need_appearances_writer(enabled)
    except Exception:
        root = writer._root_object
        acroform = root.setdefault(NameObject("/AcroForm"), DictionaryObject())
        acroform[NameObject("/NeedAppearances")] = BooleanObject(enabled)


def fill(input_pdf: str, values_json: str, output_pdf: str, password: str | None = None, appearance: str = "flatten", color: str = "0000cc") -> None:
    values = load_values(values_json)
    reader = PdfReader(input_pdf, strict=False)
    if reader.is_encrypted and password:
        reader.decrypt(password)

    field_info = get_field_info(reader)
    errors = validate_values(field_info, values)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        raise SystemExit(1)

    values_by_page: dict[int, dict[str, Any]] = {}
    page_by_field = {field["field_id"]: field.get("page", 1) for field in field_info}
    for field_id, value in values.items():
        values_by_page.setdefault(int(page_by_field.get(field_id, 1)), {})[field_id] = value

    writer = PdfWriter(clone_from=reader)
    for page_number, page_values in values_by_page.items():
        writer.update_page_form_field_values(
            writer.pages[page_number - 1], page_values, auto_regenerate=False
        )
    manually_sync_widgets(writer, values)

    if appearance in {"overlay", "flatten"}:
        add_visible_overlay(writer, field_info, values, color=color)
        set_need_appearances(writer, False)
    else:
        set_need_appearances(writer, True)

    if appearance == "flatten":
        remove_filled_widgets(writer, values)

    with open(output_pdf, "wb") as handle:
        writer.write(handle)
    print(f"Filled {len(values)} field(s) and wrote {output_pdf} (appearance={appearance})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf")
    parser.add_argument("field_values_json", help="Either {'field': 'value'} or a list of {'field_id','value'} objects")
    parser.add_argument("output_pdf")
    parser.add_argument("--password")
    parser.add_argument("--appearance", choices=["flatten", "overlay", "preserve"], default="flatten", help="flatten=visible stable PDF; overlay=visible plus widgets; preserve=only update interactive fields")
    parser.add_argument("--overlay-color", default="0000cc")
    args = parser.parse_args()
    fill(args.input_pdf, args.field_values_json, args.output_pdf, args.password, args.appearance, args.overlay_color)


if __name__ == "__main__":
    main()
