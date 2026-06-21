# PDF Tooling Notes

PDF work is a bundle of specialized tools. Reaching for one library for everything is the losing move.

## Libraries and tools

- `pypdf`: page-level operations, metadata, encryption, AcroForm dictionaries. Weak for layout extraction.
- `pdfplumber`: layout-aware text/word/table extraction with exact top-origin PDF coordinates. First choice for flat form structure.
- `reportlab`: create PDFs and draw durable overlays. Use `Paragraph` markup for sub/superscripts; built-in fonts often render Unicode sub/superscript glyphs as black boxes.
- `pypdfium2`: fast rendering to PIL images without poppler system binaries. First choice when available.
- `pdf2image`: fine render wrapper, but it requires poppler binaries (`pdftoppm`, `pdfinfo`) on PATH.
- `pytesseract`: Python wrapper only. It requires the `tesseract` binary on PATH.
- PyMuPDF (`fitz`): strong general fallback for text, images, page rendering, rewriting damaged PDFs, and true redaction.
- `qpdf`: best CLI for repair, linearization, splitting/merging, and encryption when installed.
- poppler-utils (`pdftotext`, `pdfimages`, `pdftoppm`): excellent CLI extraction/rendering when installed.

## Dependency check

Run this at the start of a serious PDF job:

```bash
python - <<'PY'
import importlib.util, shutil
for m in ['pypdf','pdfplumber','reportlab','pypdfium2','pdf2image','pytesseract','fitz']:
    print(f'{m}:', 'yes' if importlib.util.find_spec(m) else 'no')
for c in ['qpdf','pdftotext','pdfimages','pdfinfo','pdftoppm','tesseract','magick']:
    print(f'{c}:', shutil.which(c) or 'no')
PY
```

If Python packages are missing, install them with:

```bash
python -m pip install --user pypdf pdfplumber reportlab pypdfium2 pdf2image pytesseract PyMuPDF
```

If system binaries are missing and you do not have root, prefer Python fallbacks:

- no `pdftoppm`/`pdfinfo`: use `pypdfium2` rendering, not `pdf2image`.
- no `pdftotext`: use `pdfplumber`.
- no `pdfimages`: use PyMuPDF image extraction.
- no `qpdf`: use `pypdf` for normal PDFs; try PyMuPDF rewrite for damaged PDFs.
- no `tesseract`: OCR is blocked; use visual inspection/vision for small snippets and say the limitation plainly.
- no `fitz`: true redaction is blocked; do not simulate redaction by drawing black boxes because the underlying text may remain extractable.

## Coordinate systems

Use top-origin coordinates in files you author for this skill:

- `pdfplumber`: `x0`, `top`, `x1`, `bottom`, in PDF points, y increases downward.
- rendered images: pixels, top-left origin, y increases downward.
- ReportLab and raw PDF rectangles: PDF points, bottom-left origin, y increases upward.

The scripts convert explicitly. The human rule is simpler: `fields.json` should contain one coordinate system only, announced by each page object:

```json
{"page_number": 1, "pdf_width": 612, "pdf_height": 792}
```

or:

```json
{"page_number": 1, "image_width": 1700, "image_height": 2200}
```

When converting image pixels to top-origin PDF points:

```text
pdf_x = image_x * pdf_width / image_width
pdf_y = image_y * pdf_height / image_height
```

When drawing in ReportLab from top-origin PDF points:

```text
reportlab_y = pdf_height - top - font_size
```

## Repair and fallback snippets

Repair-ish rewrite with PyMuPDF when `qpdf` is absent:

```python
import fitz
src = fitz.open('damaged.pdf')
src.save('rewritten.pdf', garbage=4, deflate=True, clean=True)
```

True redaction with PyMuPDF:

```python
import fitz
doc = fitz.open('input.pdf')
page = doc[0]
page.add_redact_annot(fitz.Rect(72, 120, 240, 136), fill=(0, 0, 0))
page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
doc.save('redacted.pdf', garbage=4, deflate=True, clean=True)
```

Extract embedded images with PyMuPDF when `pdfimages` is absent:

```python
import fitz, pathlib
out = pathlib.Path('images'); out.mkdir(exist_ok=True)
doc = fitz.open('input.pdf')
for page_i, page in enumerate(doc, 1):
    for img_i, info in enumerate(page.get_images(full=True), 1):
        xref = info[0]
        data = doc.extract_image(xref)
        ext = data.get('ext', 'bin')
        (out / f'page_{page_i:03d}_img_{img_i:02d}.{ext}').write_bytes(data['image'])
```

Split/merge with `pypdf`:

```python
from pypdf import PdfReader, PdfWriter
writer = PdfWriter()
reader = PdfReader('input.pdf', strict=False)
for i in range(0, 5):
    writer.add_page(reader.pages[i])
with open('first_five.pdf', 'wb') as f:
    writer.write(f)
```

## Common failure modes

- Filling a flat form as if it had fields: output changes nothing.
- Overlaying text on a real AcroForm: duplicate text or broken form state.
- Guessing checkbox values: the box remains unchecked because the appearance state is not `/Yes`.
- Mixing image pixels and PDF points: values land in a different county. Charming, rarely useful.
- Skipping render QA: misalignment ships silently.
- Relying on text extraction to verify flat forms: extraction order can be nonsense even when the page looks right, and vice versa.
