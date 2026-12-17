# Troubleshooting

## "Could not reach LM Studio at http://127.0.0.1:1234/v1"

The server is not running. In LM Studio: Developer tab → Start Server. Loading
a model and starting the server are two separate switches; both are needed.

If LM Studio is on another port, set `LMSTUDIO_BASE_URL` in `.env` to match.

## The model answers but nothing is extracted

Look at *What the model returned* on the detail page, or at
`receipts.raw_response`. If it says it cannot see an image, a text-only model
is loaded — run `scripts/check_setup.py` and load a vision model.

## "The configured model is not being served"

`LMSTUDIO_MODEL` in `.env` does not match what LM Studio reports. Run
`scripts/check_setup.py` and copy an identifier from its output exactly; the
identifier often differs from the model's display name.

## Everything times out

Local vision models are slow, especially on a model larger than available
memory. Raise `LMSTUDIO_TIMEOUT` (seconds, default 300), lower
`MAX_IMAGE_EDGE`, or load a smaller model.

## `ModuleNotFoundError: No module named 'uvicorn'`

The virtualenv is not active, so `python` is a different interpreter from the
one `pip install` wrote to. Use `./run.sh`, or activate it first with
`source .venv/bin/activate`. Calling `.venv/bin/python` works either way.

## Pillow fails to build: "could not be found for jpeg"

The installed Python is newer than Pillow's published wheels, so pip tried to
compile from source. Dependencies are declared as minimum versions so pip can
pick a release with a wheel, but a just-released Python can get ahead of them.
Either build on an older interpreter:

```bash
rm -rf .venv && PYTHON=python3.12 ./run.sh
```

or install the C libraries so the source build succeeds:

```bash
brew install libjpeg zlib libtiff webp     # macOS
```

## A receipt was read wrongly

Open it in the web interface (`./run.sh`, then click the receipt) and correct
the fields directly, including adding and removing line items. For systematic
problems rather than one bad receipt, see `references/accuracy.md`.

## Nothing is ever lost

Whatever fails, the photo is stored. A receipt the model could not read appears
in the list marked "not read", and `scripts/export_receipts.py --unread` lists
them. Re-read them later with `--force`, or type the details in by hand.
