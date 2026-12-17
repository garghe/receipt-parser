# Data model

One SQLite file, by default `receipts.db` beside the skill. Photos are stored
in it as BLOBs, so the file is the whole archive — copy it and you have moved
everything.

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

Notes that matter when querying:

- `purchased_on` is an ISO `YYYY-MM-DD` string, or NULL when the date could not
  be read confidently. NULL means "check the photo", not "no date on it".
- `purchased_at` is `HH:MM`, 24-hour.
- Amounts are REAL. `total` is what was actually paid.
- `extraction_error` is non-NULL when the model failed. The photo is still
  there — these are receipts awaiting a re-read or manual entry.
- `raw_response` holds exactly what the model said, which is how you tell a
  misreading from a parsing gap.
- Photos are de-duplicated by `sha256`, so two receipts can share one image row.

## Example queries

Spend by month:

```sql
SELECT substr(purchased_on, 1, 7) AS month, currency,
       ROUND(SUM(total), 2) AS spent, COUNT(*) AS receipts
FROM receipts WHERE purchased_on IS NOT NULL
GROUP BY month, currency ORDER BY month DESC;
```

Spend by category this year:

```sql
SELECT COALESCE(category, 'uncategorised') AS category,
       ROUND(SUM(total), 2) AS spent
FROM receipts WHERE purchased_on >= '2026-01-01'
GROUP BY category ORDER BY spent DESC;
```

What was bought most often:

```sql
SELECT LOWER(description) AS item, COUNT(*) AS times,
       ROUND(SUM(line_total), 2) AS spent
FROM line_items WHERE description IS NOT NULL
GROUP BY item ORDER BY times DESC LIMIT 20;
```

Receipts that need attention:

```sql
SELECT id, filename, extraction_error
FROM receipts JOIN images ON images.id = receipts.image_id
WHERE extraction_error IS NOT NULL OR purchased_on IS NULL OR total IS NULL;
```

Recover a photo to a file:

```sql
-- sqlite3 receipts.db
.mode binary
.once receipt-12.jpg
SELECT i.data FROM images i JOIN receipts r ON r.image_id = i.id WHERE r.id = 12;
```
