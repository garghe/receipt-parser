# Receipt Parser

Photograph a receipt, have a local vision model read it, keep the data and the
photo in one SQLite file. Nothing leaves your machine — the model runs in
LM Studio on localhost.

Usable two ways: a web interface for uploading and correcting receipts, and a
set of command-line scripts so an agent can read a folder of photos without a
browser. `SKILL.md` packages it as an Agent Skill.

![Receipt detail view](docs/detail.png)

## Requirements

- Python 3.11 or newer (3.12 / 3.13 are the smoothest — see the note below)
- [LM Studio](https://lmstudio.ai) with a **vision** model loaded and its server
  started (Developer tab → Start Server, default `http://127.0.0.1:1234`)

## Setup

```bash
./run.sh
```

That creates the virtualenv, installs the dependencies, copies `.env.example`
to `.env` if you don't have one, and starts the app on
http://127.0.0.1:8000. Re-running it just starts the app.

It picks the newest of `python3.13`, `python3.12`, `python3.11` that you have,
falling back to plain `python3`. Force a specific one with
`PYTHON=python3.14 ./run.sh`.

Prefer to do it by hand:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then check LMSTUDIO_MODEL matches your loaded model
python -m app
```

Visit **/models** to see exactly what LM Studio is serving; paste the right
identifier into `LMSTUDIO_MODEL` in `.env` and restart. A text-only model will
reject the image, so make sure it's a vision one.

## What it does

- **Upload** a photo (drag in a file, or use your phone camera on the file picker).
- **Extract** merchant, address, VAT number, date, time, currency, subtotal,
  tax, tip, total, payment method, category, and every line item.
- **Store** all of it in SQLite, photo included, as a BLOB — one file to back up.
- **Edit** anything the model got wrong, including adding and removing line items.
- **Re-read** a receipt with the model after you swap models or tune the prompt.
- **Export** to CSV, one file per receipt row and one per line item.
- **Search** by merchant, note, or category.

The detail page flags receipts where the line items don't add up to the stated
total — the most common way a local model gets a receipt wrong.

## Troubleshooting

**`ModuleNotFoundError: No module named 'uvicorn'`** — the virtualenv isn't
active in your shell, so `python` is a different interpreter from the one `pip
install` wrote to. Check with `which python`; it should point inside `.venv`.
Use `./run.sh`, or activate first with `source .venv/bin/activate`. Calling
`.venv/bin/python -m app` works either way.

**Pillow fails to build: `The headers or library files could not be found for
jpeg`** — your Python is newer than Pillow's published wheels, so pip tried to
compile it from source. The dependencies are declared as minimum versions
rather than exact pins so pip can pick a release with a wheel for your
interpreter, but a just-released Python can still get ahead of them. Either
build the venv on an older interpreter:

```bash
rm -rf .venv && PYTHON=python3.12 ./run.sh
```

or install the C libraries so the source build succeeds:

```bash
brew install libjpeg zlib libtiff webp     # macOS
```

**"Could not reach LM Studio"** — the server isn't running. In LM Studio, go to
the Developer tab and press Start Server, with a vision model loaded.

**The model answers but nothing gets extracted** — open *What the model
returned* on the detail page to see the raw reply. A text-only model will say
it cannot see an image; check `/models` and pick a vision one.

## Command line

```bash
python3 scripts/check_setup.py                       # is LM Studio ready?
python3 scripts/extract_receipt.py photo.jpg         # read one
python3 scripts/extract_receipt.py ~/receipts/       # read a folder
python3 scripts/export_receipts.py --format csv      # read back what's stored
```

`extract_receipt.py` takes `--json` for machine-readable output, `--dry-run` to
extract without saving, and `--force` to re-read photos already in the
database (it skips duplicates by default, so re-running over a folder is
safe). `export_receipts.py` filters with `--since`, `--until`, `--merchant`,
`--category` and `--unread`, and writes `table`, `csv` or `json`.

Every script exits non-zero on failure, so they compose in a shell.

## Packaging as a skill

`SKILL.md` at the repository root describes the skill: what it does, that it
requires a local vision model, and how to drive the scripts. `references/` has
the detail it points to — LM Studio setup, the data model, accuracy tuning,
troubleshooting.

```bash
./package.sh
```

Builds `dist/receipt-parser.zip` with `SKILL.md` at the root, excluding the
virtualenv, git history, databases and your `.env`. It refuses to declare the
zip ready if the frontmatter is missing a `name` or `description`, if the zip
is over 50 MB, or if a `.env` or `.db` file would have been included.

## Configuration

All in `.env` (see `.env.example`):

| Setting | Default | Notes |
| --- | --- | --- |
| `LMSTUDIO_BASE_URL` | `http://127.0.0.1:1234/v1` | LM Studio's OpenAI-compatible endpoint |
| `LMSTUDIO_API_KEY` | `lm-studio` | LM Studio ignores it, but the header must exist |
| `LMSTUDIO_MODEL` | `google/gemma-4-12b` | must match what `/models` reports |
| `LMSTUDIO_TIMEOUT` | `300` | seconds; local vision models are slow |
| `DATABASE_PATH` | `receipts.db` | relative paths resolve next to this README |
| `DATE_ORDER` | `day` | fallback only, for when the model can't tell the order |
| `MAX_IMAGE_EDGE` | `1600` | longest edge sent to the model; smaller is faster but loses small print |

Change the host or port with `HOST` and `PORT`; set `RELOAD=1` while developing.

## How the model call works

Two details drive the design of `app/extractor.py`:

1. **Gemma's chat template has no system role.** The instruction and the image
   go together in a single user turn.
2. **JSON-schema mode isn't supported by every model LM Studio can load.** The
   app asks for structured output, and if the server answers `400`, retries the
   same request with plain prompting. Either way the response goes through
   `app/parsing.py`, which digs the JSON out of code fences or surrounding
   prose and coerces the values — `£12.50`, `12,50` and `1.234,56` all land as
   floats, and dates are read in the order `DATE_ORDER` specifies.

### Dates

Dates are where a local model most often goes wrong, so they get special
handling. The prompt tells it where on a receipt the purchase date usually sits
(beside the time, the till number or the word TOTAL), lists the dates that are
*not* the purchase date (card expiry, best-before, return-by, loyalty join
date), and insists it copy the digits verbatim rather than reformatting them.

It also asks the model to report the order the receipt uses in a `date_format`
field — `DMY`, `MDY`, `YMD`, `TEXT` or `UNKNOWN`. The model is looking at the
receipt and we are not, so when it commits to `DMY` or `MDY` that decides how
`03/04/25` is read. `DATE_ORDER` in `.env` is only the fallback for when it
answers `UNKNOWN` or says nothing.

Parsing then absorbs the shapes models return in practice: a time attached to
the date (`17/09/2026 18:42`), ISO timestamps with `T` and a timezone, weekday
prefixes, months spelled out with any separator (`17-SEP-2026`), and Italian
month names (`17 SET 2026`). A date that can't be read confidently is stored as
empty rather than guessed — the detail page lets you type it in.

If the model can't be reached or returns nothing usable, **the photo is still
saved**. The receipt appears in the list marked "not read", and you can either
fix LM Studio and press *Read again with the model*, or type the details in.

## Data model

```
images     id, sha256 (unique), mime_type, filename, byte_size,
           width, height, data BLOB, thumbnail BLOB, created_at
receipts   id, image_id → images, merchant, merchant_address, merchant_vat_id,
           purchased_on, purchased_at, currency, subtotal, tax, tip, total,
           payment_method, category, notes, model, raw_response,
           extraction_error, created_at, updated_at
line_items id, receipt_id → receipts, position, description,
           quantity, unit_price, line_total
```

Photos are de-duplicated by SHA-256: upload the same picture twice and you get
two receipts sharing one stored image. Deleting a receipt drops its photo only
when no other receipt still points at it.

`raw_response` keeps exactly what the model said, so you can see where a bad
reading came from — it's under *What the model returned* on the detail page.

Query it directly whenever you like:

```bash
sqlite3 receipts.db "SELECT purchased_on, merchant, total FROM receipts ORDER BY 1 DESC LIMIT 10;"
```

## Tests

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```

115 tests covering amount/date/time parsing, JSON recovery from messy model
output, the schema-rejection fallback, and the upload → store → edit → export
round trip, and the three command-line scripts. LM Studio is stubbed out, so
the suite runs without it.
