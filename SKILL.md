---
name: pdf-editing
description: "Inspect, edit, fill, render, OCR, split, merge, rotate, redact, and verify PDFs with local scripts."
license: MIT
metadata:
  tags: [pdf, editing, forms, acroform, extraction, tables, ocr, redaction, pypdf, pdfplumber, reportlab, pypdfium2]
---

# PDF Editing

Use this skill when the user gives you a PDF or asks to create, inspect, extract from, fill, redact, split, merge, rotate, render, OCR, or otherwise edit one.

PDFs are not one format in practice. Branch early: text PDF, scanned PDF, real AcroForm, and flat fixed-layout form all need different workflows.

## Defaults

1. Leave the source PDF unchanged.
2. Work in a scratch directory near the input unless the user asked for a specific path.
3. Inspect first:
   ```bash
   python scripts/check_pdf_environment.py
   python scripts/pdf_info.py input.pdf
   ```
4. If a PDF is encrypted and no password was provided, ask for the password before editing.
5. For any form fill, branch fillable vs flat first:
   ```bash
   python scripts/check_fillable_fields.py input.pdf --json
   ```
6. Render and inspect changed pages before saying the job is done:
   ```bash
   python scripts/convert_pdf_to_images.py output.pdf verify_pages/ --pages 1-3
   ```

## Common Workflows

Read/extract:

```bash
python scripts/extract_text_tables.py input.pdf --format text --layout > extracted.txt
python scripts/extract_text_tables.py input.pdf --format json > extracted.json
```

Page edits:

```bash
python scripts/pdf_page_ops.py merge merged.pdf a.pdf b.pdf
python scripts/pdf_page_ops.py extract input.pdf pages_1_to_5.pdf --pages 1-5
python scripts/pdf_page_ops.py rotate input.pdf rotated.pdf --pages 1 --degrees 90
```

OCR scanned pages:

```bash
python scripts/ocr_pdf.py scanned.pdf --pages 1-3 --output ocr.txt
```

Fill AcroForms:

```bash
python scripts/extract_form_field_info.py form.pdf field_info.json
python scripts/convert_pdf_to_images.py form.pdf pages/
# create field_values.json from field_info.json plus rendered pages
python scripts/fill_fillable_fields.py form.pdf field_values.json filled.pdf
python scripts/convert_pdf_to_images.py filled.pdf verify_pages/
```

Fill flat/fixed-layout forms:

```bash
python scripts/extract_form_structure.py form.pdf form_structure.json
python scripts/convert_pdf_to_images.py form.pdf pages/
# derive fields.json from structure first, crops second
python scripts/check_bounding_boxes.py fields.json
python scripts/create_validation_image.py 1 fields.json pages/page_001.png validation_page_001.png
python scripts/fill_pdf_form_with_annotations.py form.pdf fields.json filled.pdf
python scripts/convert_pdf_to_images.py filled.pdf verify_pages/
```

Redact visible page regions:

```bash
python scripts/redact_pdf.py input.pdf redactions.json redacted.pdf
python scripts/convert_pdf_to_images.py redacted.pdf verify_pages/
```

`redactions.json` uses top-origin PDF points:

```json
{
  "redactions": [
    {"page": 1, "rect": [72, 120, 240, 136], "text": ""}
  ]
}
```

## Form Rules

- Use `scripts/check_fillable_fields.py` before choosing a fill method.
- For AcroForms, use exact checkbox/radio values from `scripts/extract_form_field_info.py`; do not guess `/Yes` or `/On`.
- For flat forms, keep one coordinate system per `fields.json`: either top-origin PDF points with `pdf_width`/`pdf_height`, or top-origin image pixels with `image_width`/`image_height`.
- For official, legal, medical, immigration, tax, witness, or signature-adjacent forms, ask for missing facts instead of inferring them. Do not type into signature boxes or "must be handwritten" fields unless explicitly asked.

## Verification Checklist

- `python scripts/pdf_info.py output.pdf` reports the expected page count and no unexpected encryption.
- Changed pages were rendered and visually inspected.
- Filled form values are visible and aligned; checkboxes/radio selections are visibly correct.
- For redactions, rendered pages show the redacted regions and extracted text no longer exposes the removed content when applicable.
- The final response gives the actual output path and mentions any intentionally blank or skipped fields.

See `references/forms.md` for the detailed form-fill playbook and `references/tooling.md` for dependency behavior and coordinate notes.
