---
name: receipt-parser
description: Extracts structured data from receipt photos using a vision model running locally, and stores the data together with the image in SQLite. Use when someone wants to digitise, log, file or total up receipts or expenses from photos or scans, including a whole folder at once, or wants to query, export or correct receipts already captured. Requires LM Studio running on the user's own machine with a vision model loaded; no receipt ever leaves it.
---

# Receipt Parser

Reads a photograph of a receipt and turns it into structured data: merchant,
address, VAT number, date, time, currency, subtotal, tax, tip, total, payment
method, category, and every line item. The data and the original photo are
saved together in one SQLite file.

Everything runs on the user's machine. The photo is sent to LM Studio on
localhost, never to a hosted API.

## Requirement: a local vision model

**This skill does not work without LM Studio running on the user's own machine
with a vision model loaded.** There is no cloud fallback and no API key to buy.
Before anything else, confirm the setup:

```bash
python3 scripts/check_setup.py
```

It reports whether LM Studio is reachable, which models it is serving, and
whether the configured model is among them. If it fails, read
`references/lmstudio-setup.md` and walk the user through it — do not try to
extract anything until this passes.

What the user needs:

- [LM Studio](https://lmstudio.ai), free, on macOS, Windows or Linux
- A **vision** model loaded in it — a text-only model will refuse the image.
  Gemma, Qwen-VL, MiniCPM-V and Llava families all work.
- Its local server started (Developer tab → Start Server), by default on
  `http://127.0.0.1:1234`
- Python 3.11+ on the same machine
- Roughly 8-16 GB of free RAM or VRAM, depending on the model

Expect 30 seconds to a few minutes per receipt. That is the local model
thinking, not a hang.

## First-time setup

```bash
./run.sh
```

This creates the virtualenv, installs dependencies, writes `.env` from
`.env.example`, and starts the web interface. Stop it with Ctrl-C once it has
built the environment if you only want the command line.

Then check `LMSTUDIO_MODEL` in `.env` matches what LM Studio reports —
`scripts/check_setup.py` prints the exact identifiers to copy.

## Extracting receipts

One photo, or a whole folder:

```bash
python3 scripts/extract_receipt.py receipt.jpg
python3 scripts/extract_receipt.py ~/Pictures/receipts/        # every image in it
python3 scripts/extract_receipt.py a.jpg b.png --json          # machine-readable
```

Each receipt is saved to SQLite and printed. Use `--json` when you need to read
the values yourself; the default output is for a person. `--dry-run` extracts
without saving, which is the right choice when the user only asked a question
about a receipt rather than asking to file it.

Images that are already in the database are skipped unless you pass `--force`,
so re-running over a folder is safe.

## Reading what has been captured

```bash
python3 scripts/export_receipts.py                             # table, newest first
python3 scripts/export_receipts.py --format json
python3 scripts/export_receipts.py --format csv --out 2026.csv
python3 scripts/export_receipts.py --since 2026-01-01 --merchant tesco
python3 scripts/export_receipts.py --line-items --format csv   # one row per item
```

For anything these flags do not cover, query the database directly — it is
plain SQLite, and `references/data-model.md` has the schema and example
queries. Totalling spend by month or category is a SQL query, not a flag.

## The web interface

```bash
./run.sh      # http://127.0.0.1:8000
```

Upload photos from a phone or desktop, see each receipt beside its photo, and
**correct anything the model got wrong** — including adding and removing line
items. Offer this to the user when the extracted data needs reviewing, which
with a local model it often does. It also exports CSV and can re-read a
receipt after they swap models.

## Accuracy, and what to tell the user

A local vision model is good but not reliable enough to trust unreviewed for
accounting. Two habits matter:

- The detail page flags receipts whose line items do not add up to the stated
  total. That catch is the single most useful signal that something was
  misread.
- A date that cannot be read confidently is stored empty rather than guessed.
  Empty means "check the photo", not "the receipt had no date".

If extraction quality is poor, `references/accuracy.md` covers the knobs: image
resolution, model choice, and how the date handling works.

## When something fails

The photo is **always** saved, even when the model is unreachable or returns
nonsense. Nothing is lost — the receipt is marked as unread and can be re-read
later or filled in by hand. Reassure the user of this rather than asking them
to photograph it again.

`references/troubleshooting.md` covers the failures that actually happen:
LM Studio not started, a text-only model loaded, timeouts, dependency install
problems on new Python versions.
