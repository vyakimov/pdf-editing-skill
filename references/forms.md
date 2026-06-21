# PDF Form Filling Playbook

Follow this in order. Most bad PDF fills come from skipping step 1 or mixing coordinate systems.

## 1. Branch: fillable vs flat

Run:

```bash
python scripts/check_fillable_fields.py form.pdf --json
```

If `has_fillable_fields` is true, use the AcroForm path. If false, use the flat/fixed-layout path. Do not hand-place flat-form coordinates on top of a fillable form as a substitute for setting field values; the AcroForm fill script may still add a visibility overlay after updating the real fields.

## 2A. AcroForm path

Extract fields:

```bash
python scripts/extract_form_field_info.py form.pdf field_info.json
python scripts/convert_pdf_to_images.py form.pdf pages/
```

Read `field_info.json` and the rendered page images together. Field IDs are often unhelpful (`Text1`, `topmostSubform[0]...`), so use the page images and field rectangles to map IDs to human labels.

Create `field_values.json` as either a mapping:

```json
{
  "last_name": "Durand",
  "consent_checkbox": "/Yes"
}
```

or a list with descriptions:

```json
[
  {"field_id": "last_name", "description": "Applicant last name", "value": "Durand"},
  {"field_id": "consent_checkbox", "description": "Consent checkbox", "value": "/Yes"}
]
```

For checkboxes/radio buttons, only use values from `checked_value`, `unchecked_value`, or `radio_options[].value`. Common-looking guesses like `/On`, `/Yes`, and `Yes` are wrong surprisingly often.

Fill and verify:

```bash
python scripts/fill_fillable_fields.py form.pdf field_values.json filled.pdf
python scripts/convert_pdf_to_images.py filled.pdf verify_pages/
```

Default behavior is deliberately print-stable: the script updates the AcroForm values, draws a visible overlay for the filled values, and removes the filled widget annotations. This avoids the classic failure where `/V` is set correctly but PDFium/preview rendering still shows an empty field because the appearance stream is stale. If the user needs the result to remain interactive, use:

```bash
python scripts/fill_fillable_fields.py form.pdf field_values.json filled_interactive.pdf --appearance preserve
```

Then verify in a form-aware viewer as well as by rendering. `--appearance overlay` keeps widgets and also draws page-content overlays, which can be useful for debugging but may duplicate text in some viewers.

## 2B. Flat/fixed-layout path

First extract structure:

```bash
python scripts/extract_form_structure.py form.pdf form_structure.json
python scripts/convert_pdf_to_images.py form.pdf pages/
```

`form_structure.json` uses top-origin PDF points from `pdfplumber`: `x0`, `top`, `x1`, `bottom`. It includes words/labels, line art, rectangles, likely checkboxes, and row boundaries.

Use structure when possible:

- Entry fields usually start a few points after the label's `x1`.
- Writing baselines often sit between horizontal row lines.
- Checkboxes can usually use the detected rectangle directly.
- Labels with similar `top` values are in the same row.

Create `fields.json` with a single coordinate system:

```json
{
  "pages": [
    {"page_number": 1, "pdf_width": 612, "pdf_height": 792}
  ],
  "form_fields": [
    {
      "page_number": 1,
      "description": "Applicant name",
      "field_label": "Name",
      "label_bounding_box": [42, 85, 78, 98],
      "entry_bounding_box": [85, 82, 300, 101],
      "entry_text": {"text": "Emma Durand", "font_size": 10, "font_color": "0000cc"}
    },
    {
      "page_number": 1,
      "description": "Yes checkbox",
      "field_label": "Yes",
      "label_bounding_box": [110, 202, 130, 214],
      "entry_bounding_box": [96, 201, 106, 211],
      "entry_text": {"text": "X", "font_size": 9, "align": "center"}
    }
  ]
}
```

Validate before filling:

```bash
python scripts/check_bounding_boxes.py fields.json
python scripts/create_validation_image.py 1 fields.json pages/page_001.png validation_page_001.png
```

Inspect validation images before drawing final text. Red boxes are entry boxes; blue boxes are labels.

Fill and verify:

```bash
python scripts/fill_pdf_form_with_annotations.py form.pdf fields.json filled.pdf
python scripts/convert_pdf_to_images.py filled.pdf verify_pages/
```

The fill script defaults to a ReportLab overlay, which burns text into the PDF. Use `--mode free-text` only if the output needs actual FreeText annotations.

## 3. Visual fallback and zoom loop

Use this when the structure output is empty, `(cid:123)` garbage, or misses a field.

1. Render page PNGs.
2. Estimate the field in image pixels.
3. Crop around the field and inspect the crop:
   ```bash
   python - <<'PY'
   from PIL import Image
   img = Image.open('pages/page_001.png')
   img.crop((50, 120, 360, 210)).save('crop_name.png')
   PY
   ```
4. Refine the pixel box.
5. Either keep all `fields.json` coordinates in image pixels with `image_width`/`image_height`, or convert every visual box to PDF top-origin points:
   - `pdf_x = image_x * pdf_width / image_width`
   - `pdf_y = image_y * pdf_height / image_height`

Hybrid forms are common. If you combine structure-derived and visually-estimated boxes, convert the visual boxes into PDF coordinates and keep the whole file as `pdf_width`/`pdf_height`.

## 4. Legal/official forms

For official forms, witness statements, immigration forms, tax forms, medical consent forms, and anything signature-adjacent:

- Separate known facts from inferred facts.
- Ask for missing legally sensitive facts rather than guessing.
- Do not type into signature boxes unless explicitly requested.
- Do not type text that the form explicitly says must be handwritten.
- Preserve restraint in translated witness statements; avoid upgrading impressions into claims.
- In the final response, list intentionally blank fields.

## 5. Quality bar

A fill is not done until you rendered the output and looked at it. Text extraction can prove values were embedded, but it cannot prove they landed in the right blank. For flat PDFs, the rendered page is the truth.
