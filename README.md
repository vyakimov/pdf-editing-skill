# PDF Editing Skill

OpenClaw/Codex skill for practical PDF work: inspection, extraction, rendering, OCR routing, page operations, AcroForm filling, flat/fixed-layout form filling, and redaction.

The core loop is simple: inspect first, route by PDF type, use structure coordinates before visual guessing, render the output, then verify what changed.

## Included

- `SKILL.md` - the main skill playbook.
- `references/forms.md` - detailed PDF form-filling workflow.
- `references/tooling.md` - dependency, fallback, and coordinate-system notes.
- `scripts/` - helper scripts for inspecting, extracting, rendering, editing, filling, redacting, and validating PDFs.

## Quick Start

```bash
python -m pip install -r requirements.txt
python scripts/check_pdf_environment.py
python scripts/pdf_info.py input.pdf
```

For page operations:

```bash
python scripts/pdf_page_ops.py merge merged.pdf a.pdf b.pdf
python scripts/pdf_page_ops.py extract input.pdf first_five.pdf --pages 1-5
python scripts/pdf_page_ops.py rotate input.pdf rotated.pdf --pages 1 --degrees 90
```

For fillable AcroForms:

```bash
python scripts/extract_form_field_info.py form.pdf field_info.json
python scripts/convert_pdf_to_images.py form.pdf pages/
python scripts/fill_fillable_fields.py form.pdf field_values.json filled.pdf
python scripts/convert_pdf_to_images.py filled.pdf verify_pages/
```

For flat/fixed-layout forms:

```bash
python scripts/extract_form_structure.py form.pdf form_structure.json
python scripts/convert_pdf_to_images.py form.pdf pages/
python scripts/check_bounding_boxes.py fields.json
python scripts/create_validation_image.py 1 fields.json pages/page_001.png validation_page_001.png
python scripts/fill_pdf_form_with_annotations.py form.pdf fields.json filled.pdf
python scripts/convert_pdf_to_images.py filled.pdf verify_pages/
```

For redaction:

```bash
python scripts/redact_pdf.py input.pdf redactions.json redacted.pdf
python scripts/convert_pdf_to_images.py redacted.pdf verify_pages/
```

## Notes

`pypdfium2` is used for rendering by default because it avoids requiring poppler system binaries. OCR through `pytesseract` still requires the `tesseract` binary to be installed. Redaction uses PyMuPDF (`fitz`) when available.

The AcroForm fill script defaults to visually stable output: it updates form values, draws a visible overlay, and flattens filled widgets. Use `--appearance preserve` only when the resulting PDF must remain interactive.

## License

MIT. Based on `vyakimov/hermes-pdf-skill`, adapted for a portable OpenClaw/Codex skill.
