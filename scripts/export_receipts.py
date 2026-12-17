#!/usr/bin/env python3
"""Read back what has been captured.

    python3 scripts/export_receipts.py
    python3 scripts/export_receipts.py --format csv --out 2026.csv
    python3 scripts/export_receipts.py --since 2026-01-01 --merchant tesco
    python3 scripts/export_receipts.py --line-items --format json

For anything these flags do not cover, query the SQLite file directly -
references/data-model.md has the schema and example queries.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

RECEIPT_COLUMNS = [
    "id", "purchased_on", "purchased_at", "merchant", "merchant_address",
    "merchant_vat_id", "category", "currency", "subtotal", "tax", "tip",
    "total", "payment_method", "notes", "created_at",
]
ITEM_COLUMNS = [
    "receipt_id", "purchased_on", "merchant", "currency",
    "description", "quantity", "unit_price", "line_total",
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--format", choices=("table", "csv", "json"), default="table")
    parser.add_argument("--line-items", action="store_true", help="one row per item")
    parser.add_argument("--since", help="earliest purchase date, YYYY-MM-DD")
    parser.add_argument("--until", help="latest purchase date, YYYY-MM-DD")
    parser.add_argument("--merchant", help="match part of the merchant name")
    parser.add_argument("--category", help="match part of the category")
    parser.add_argument("--unread", action="store_true", help="only receipts the model failed on")
    parser.add_argument("--out", type=Path, help="write to this file instead of stdout")
    parser.add_argument("--db", type=Path, help="SQLite file (default: from .env)")
    args = parser.parse_args()

    from app import db
    from app.config import settings

    database_path = args.db or settings.database_path
    if not Path(database_path).exists():
        print(f"No database at {database_path} - nothing captured yet.", file=sys.stderr)
        return 1
    db.configure(database_path)

    where, params = _filters(args)
    with db.connect() as conn:
        if args.line_items:
            columns = ITEM_COLUMNS
            rows = conn.execute(
                f"""SELECT li.receipt_id, r.purchased_on, r.merchant, r.currency,
                           li.description, li.quantity, li.unit_price, li.line_total
                    FROM line_items li JOIN receipts r ON r.id = li.receipt_id
                    {where}
                    ORDER BY COALESCE(r.purchased_on, '') DESC, li.receipt_id DESC, li.position""",
                params,
            ).fetchall()
        else:
            columns = RECEIPT_COLUMNS
            rows = conn.execute(
                f"""SELECT {', '.join(f'r.{c}' for c in RECEIPT_COLUMNS)} FROM receipts r
                    {where}
                    ORDER BY COALESCE(r.purchased_on, '') DESC, r.id DESC""",
                params,
            ).fetchall()

    output = _render(args.format, columns, rows)
    if args.out:
        args.out.write_text(output, encoding="utf-8")
        print(f"Wrote {len(rows)} rows to {args.out}")
    else:
        print(output, end="" if output.endswith("\n") else "\n")
    return 0


def _filters(args) -> tuple[str, list]:
    clauses, params = [], []
    if args.since:
        clauses.append("r.purchased_on >= ?")
        params.append(args.since)
    if args.until:
        clauses.append("r.purchased_on <= ?")
        params.append(args.until)
    if args.merchant:
        clauses.append("r.merchant LIKE ?")
        params.append(f"%{args.merchant}%")
    if args.category:
        clauses.append("r.category LIKE ?")
        params.append(f"%{args.category}%")
    if args.unread:
        clauses.append("r.extraction_error IS NOT NULL")
    return ("WHERE " + " AND ".join(clauses)) if clauses else "", params


def _render(fmt: str, columns: list[str], rows: list) -> str:
    if fmt == "json":
        return json.dumps([dict(zip(columns, row)) for row in rows], indent=2, default=str)

    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(columns)
        writer.writerows(list(row) for row in rows)
        return buffer.getvalue()

    return _table(columns, rows)


def _table(columns: list[str], rows: list) -> str:
    if not rows:
        return "No receipts match."

    # A readable subset; the full set is what --format csv/json is for.
    shown = [c for c in columns if c not in {
        "merchant_address", "merchant_vat_id", "purchased_at", "notes", "created_at",
        "subtotal", "tax", "tip", "payment_method",
    }]
    indexes = [columns.index(c) for c in shown]

    cells = [[_cell(row[i]) for i in indexes] for row in rows]
    widths = [
        max(len(header), *(len(row[position]) for row in cells))
        for position, header in enumerate(shown)
    ]

    lines = ["  ".join(h.ljust(w) for h, w in zip(shown, widths)).rstrip()]
    lines.append("  ".join("-" * w for w in widths))
    lines += ["  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip() for row in cells]

    total = sum(row["total"] or 0 for row in rows if "total" in row.keys())
    lines.append("")
    lines.append(f"{len(rows)} rows, total {total:.2f}")
    return "\n".join(lines)


def _cell(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


if __name__ == "__main__":
    sys.exit(main())
