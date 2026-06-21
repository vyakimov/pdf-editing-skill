#!/usr/bin/env python3
"""Check whether a PDF has AcroForm fillable fields."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pypdf import PdfReader


def check(path: str, password: str | None = None) -> dict:
    reader = PdfReader(path, strict=False)
    encrypted = bool(reader.is_encrypted)
    if encrypted and not password:
        return {
            "path": str(Path(path).resolve()),
            "encrypted": True,
            "has_acroform": None,
            "has_fillable_fields": None,
            "field_count": None,
            "field_names": [],
            "error": "PDF is encrypted; provide --password to inspect form fields",
        }
    if encrypted and password:
        decrypt_result = reader.decrypt(password)
        if not decrypt_result:
            return {
                "path": str(Path(path).resolve()),
                "encrypted": True,
                "has_acroform": None,
                "has_fillable_fields": None,
                "field_count": None,
                "field_names": [],
                "error": "PDF decryption failed",
            }
    fields = reader.get_fields() or {}
    root = reader.trailer.get("/Root", {})
    acroform = root.get("/AcroForm") if root else None
    return {
        "path": str(Path(path).resolve()),
        "encrypted": encrypted,
        "has_acroform": bool(acroform),
        "has_fillable_fields": bool(fields),
        "field_count": len(fields),
        "field_names": list(fields.keys()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    parser.add_argument("--password")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()

    result = check(args.pdf, args.password)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif result.get("error"):
        raise SystemExit(result["error"])
    elif result["has_fillable_fields"]:
        print(f"This PDF has {result['field_count']} fillable form field(s).")
    else:
        print("This PDF does not expose fillable AcroForm fields; treat it as flat/fixed-layout unless another tool proves otherwise.")


if __name__ == "__main__":
    main()
