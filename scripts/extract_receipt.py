#!/usr/bin/env python3
"""Read receipt photos with the local vision model and store them.

    python3 scripts/extract_receipt.py receipt.jpg
    python3 scripts/extract_receipt.py ~/Pictures/receipts/ --json

Accepts image files, directories of images, or a mix. The photo is saved even
when the model fails, so nothing is lost on a bad run.
"""
import argparse
import json
import mimetypes
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".bmp", ".tif", ".tiff"}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("paths", nargs="+", type=Path, help="image files or directories")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a summary")
    parser.add_argument("--dry-run", action="store_true", help="extract without saving")
    parser.add_argument("--force", action="store_true", help="re-read photos already stored")
    parser.add_argument("--db", type=Path, help="SQLite file (default: from .env)")
    parser.add_argument("--model", help="override LMSTUDIO_MODEL for this run")
    args = parser.parse_args()

    from app import db, extractor, images, parsing
    from app.config import settings

    model = args.model or settings.lmstudio_model
    database_path = args.db or settings.database_path
    if not args.dry_run:
        db.configure(database_path)

    files = _collect(args.paths)
    if not files:
        print("No images found in those paths.", file=sys.stderr)
        return 1

    results = []
    for path in files:
        results.append(
            _process(path, args, model, db, extractor, images, parsing, settings)
        )

    if args.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        _print_summary(results, database_path, args.dry_run)

    return 1 if any(r["error"] for r in results) else 0


def _collect(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files += sorted(
                child
                for child in path.rglob("*")
                if child.is_file() and child.suffix.lower() in IMAGE_SUFFIXES
            )
        elif path.is_file():
            files.append(path)
        else:
            print(f"Skipping {path}: no such file or directory", file=sys.stderr)
    return files


def _process(path, args, model, db, extractor, images, parsing, settings) -> dict:
    result: dict = {"file": str(path), "status": "failed", "receipt_id": None, "error": None}

    try:
        data = path.read_bytes()
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        prepared = images.prepare(data, mime, settings.max_image_edge)
    except (OSError, ValueError) as exc:
        result["error"] = f"Could not read the image: {exc}"
        return result

    if not args.dry_run and not args.force:
        with db.connect() as conn:
            existing = db.find_receipt_by_sha256(conn, prepared.sha256)
        if existing:
            result.update(
                status="skipped",
                receipt_id=existing["id"],
                error=None,
                merchant=existing["merchant"],
                purchased_on=existing["purchased_on"],
                total=existing["total"],
                currency=existing["currency"],
            )
            return result

    raw_response = ""
    extraction_error = None
    parsed: dict = {"fields": {}, "line_items": []}
    try:
        raw_response, _mode = extractor.extract(
            image_data_url=prepared.model_data_url,
            base_url=settings.lmstudio_base_url,
            api_key=settings.lmstudio_api_key,
            model=model,
            timeout=settings.lmstudio_timeout,
        )
        payload = parsing.extract_json_object(raw_response)
        parsed = parsing.normalise_extraction(payload, day_first=settings.date_order == "day")
    except extractor.ExtractionError as exc:
        extraction_error = str(exc)
    except ValueError as exc:
        extraction_error = f"The model replied but not with usable JSON: {exc}"

    result.update(parsed["fields"])
    result["line_items"] = parsed["line_items"]
    result["error"] = extraction_error
    result["status"] = "failed" if extraction_error else "extracted"

    warning = parsing.totals_mismatch(parsed["fields"], parsed["line_items"])
    if warning:
        result["warning"] = warning

    if args.dry_run:
        return result

    with db.connect() as conn:
        image_id = db.store_image(
            conn,
            sha256=prepared.sha256,
            mime_type=prepared.mime_type,
            filename=path.name,
            data=prepared.data,
            thumbnail=prepared.thumbnail,
            width=prepared.width,
            height=prepared.height,
        )
        result["receipt_id"] = db.create_receipt(
            conn,
            image_id=image_id,
            fields=parsed["fields"],
            line_items=parsed["line_items"],
            model=model,
            raw_response=raw_response,
            extraction_error=extraction_error,
        )
    # The photo is stored even on failure, so say "saved", not "lost".
    result["status"] = "saved_unread" if extraction_error else "saved"
    return result


def _print_summary(results: list[dict], database_path, dry_run: bool) -> None:
    for result in results:
        name = Path(result["file"]).name
        if result["status"] == "skipped":
            print(f"- {name}: already stored as receipt {result['receipt_id']}, skipped "
                  f"(--force to read it again)")
            continue
        if result["error"]:
            print(f"- {name}: NOT READ - {result['error']}")
            if result["receipt_id"]:
                print(f"    The photo is saved as receipt {result['receipt_id']}; "
                      "re-read or fill it in later.")
            continue

        amount = "?" if result.get("total") is None else f"{result['total']:.2f}"
        parts = [
            result.get("merchant") or "unknown merchant",
            result.get("purchased_on") or "no date",
            f"{result.get('currency') or ''} {amount}".strip(),
            f"{len(result.get('line_items') or [])} items",
        ]
        prefix = f"receipt {result['receipt_id']}" if result["receipt_id"] else "not saved"
        print(f"- {name}: {prefix} | " + " | ".join(parts))
        if result.get("warning"):
            print(f"    CHECK: {result['warning']}")

    read = sum(1 for r in results if r["status"] in {"saved", "extracted"})
    unread = sum(1 for r in results if r["status"] == "saved_unread")
    skipped = sum(1 for r in results if r["status"] == "skipped")

    print()
    if dry_run:
        print(f"{read} of {len(results)} read, nothing saved (--dry-run).")
        return
    summary = [f"{read} of {len(results)} read and saved to {database_path}"]
    if unread:
        summary.append(
            f"{unread} photo{'' if unread == 1 else 's'} stored but NOT read - "
            "fix the problem above, then re-run with --force"
        )
    if skipped:
        summary.append(f"{skipped} already stored, skipped")
    print("\n".join(summary))


if __name__ == "__main__":
    sys.exit(main())
