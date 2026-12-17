# Setting up the local vision model

This skill sends receipt photos to a model running on the user's own machine.
Nothing works until that is in place, and nothing leaves the machine once it is.

## 1. Install LM Studio

Free, from https://lmstudio.ai — macOS (Apple Silicon or Intel), Windows, Linux.

## 2. Load a vision model

In the Discover tab, search for a vision model and download it. **A text-only
model will load without complaint and then refuse the image**, which is the
most confusing way this fails.

| Model | Size | Notes |
| --- | --- | --- |
| Qwen2.5-VL 7B | ~5 GB | Best accuracy per gigabyte on receipts; strong at structured output |
| Gemma 3 / 4 12B | ~8 GB | Good general reader; needs the prompt-only JSON path, which this skill handles |
| MiniCPM-V 2.6 | ~5 GB | Fast, good on small print |
| Qwen2.5-VL 3B | ~2.5 GB | For 8 GB machines; expect more mistakes |

Rule of thumb: the model needs to fit in RAM (Apple Silicon) or VRAM (discrete
GPU) with a couple of gigabytes to spare. A model that spills to disk still
works but may take several minutes per receipt.

## 3. Start the server

Developer tab → **Start Server**. The default is `http://127.0.0.1:1234`, which
is what this skill expects. The model must be loaded *and* the server running —
they are separate switches.

## 4. Point the skill at it

```bash
python3 scripts/check_setup.py
```

This prints the model identifiers LM Studio is serving. Copy the right one into
`LMSTUDIO_MODEL` in `.env`. The identifier is often not what the model is
called in the UI, so copy rather than type it.

## Settings

All in `.env`:

| Setting | Default | Notes |
| --- | --- | --- |
| `LMSTUDIO_BASE_URL` | `http://127.0.0.1:1234/v1` | change the port if LM Studio uses another |
| `LMSTUDIO_API_KEY` | `lm-studio` | LM Studio ignores it, but the header must exist |
| `LMSTUDIO_MODEL` | `google/gemma-4-12b` | must match what `check_setup.py` reports |
| `LMSTUDIO_TIMEOUT` | `300` | seconds; raise it on a slow machine |
| `DATABASE_PATH` | `receipts.db` | relative paths resolve next to the skill |
| `DATE_ORDER` | `day` | fallback only, for when the model cannot tell the order |
| `MAX_IMAGE_EDGE` | `1600` | longest edge sent to the model |

## Using a different OpenAI-compatible server

Nothing here is LM Studio specific — it is an OpenAI-compatible
`/v1/chat/completions` endpoint with image content parts. Ollama
(`http://127.0.0.1:11434/v1`), llama.cpp's server, vLLM and LocalAI all work;
point `LMSTUDIO_BASE_URL` at them and set `LMSTUDIO_MODEL` to a model they
serve.
