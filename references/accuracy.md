# Accuracy: what goes wrong and what to do about it

A local vision model is genuinely good at receipts and still wrong often enough
that totals should be reviewed before they reach a tax return. Treat the output
as a fast first pass, not as bookkeeping.

## The two built-in checks

**Line items vs total.** The detail page flags any receipt whose items do not
sum to the stated total (allowing for tax and tip). This catches most
misreadings, because a misread digit usually breaks the arithmetic.

**Dates are never guessed.** A date that cannot be read confidently is stored
as NULL rather than invented. An empty date means look at the photo.

## How dates are handled

Dates are the least reliable field, so they get extra work:

- The prompt tells the model where on a receipt the purchase date sits (beside
  the time, the till number, or the word TOTAL) and lists the dates that are
  *not* it: card expiry, best-before, return-by, loyalty join date.
- The model reports the order it read in a `date_format` field — `DMY`, `MDY`,
  `YMD`, `TEXT` or `UNKNOWN`. It is looking at the receipt and we are not, so
  `DMY` or `MDY` decides how an ambiguous `03/04/25` is read. `DATE_ORDER` in
  `.env` is only the fallback for `UNKNOWN`.
- Parsing absorbs what models return in practice: a time attached to the date,
  ISO timestamps with `T` and a timezone, weekday prefixes, months spelled out
  with any separator (`17-SEP-2026`), and Italian month names (`17 SET 2026`).

## When extraction is poor

In rough order of effect:

1. **The photo.** Flat, in focus, whole receipt in frame, no glare. This beats
   every software knob. A phone photo of a crumpled receipt under a kitchen
   light is the usual culprit.
2. **`MAX_IMAGE_EDGE`.** Default 1600. Raise to 2000-2400 when small print is
   being misread; it costs time and memory. Lower it to speed things up on
   clean receipts.
3. **The model.** A 7B vision model reads receipts noticeably better than a 3B.
   This is the biggest software lever.
4. **The prompt**, in `app/extractor.py`. Worth editing for an unusual receipt
   format — a specific supermarket's layout, a foreign language.

## Checking what the model actually said

Every response is stored verbatim in `receipts.raw_response`, and shown under
*What the model returned* on the detail page. Use it to tell two different
problems apart:

- The raw JSON has the right value but the column is empty → a parsing gap.
- The raw JSON has the wrong value → the model misread it; see the knobs above.

## Re-reading after a change

After swapping models or editing the prompt, re-read stored photos rather than
re-photographing:

```bash
python3 scripts/extract_receipt.py ~/Pictures/receipts/ --force
```

Or press *Read again with the model* on a receipt's page in the web interface.
