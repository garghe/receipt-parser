# Logo

`logo.svg` is the chosen mark: a receipt with a scan beam crossing it, on the
same blue as the app's accent colour. PNGs are rendered from it at 1024, 512,
256 and 128 with a transparent area outside the rounded square.

Upload `logo-512.png` to the Agensi listing unless they ask for a specific
size. The logo is deliberately excluded from the skill zip — it belongs in the
listing form, not in the package a buyer installs.

Two other concepts are kept for reference: `concept-b-magnifier.svg` (a receipt
being inspected, amber lens — the most distinctive at very small sizes) and
`concept-c-flat.svg` (light and flat).

Regenerate the SVGs after editing colours or geometry:

```bash
python3 docs/logo/generate.py
```

Edit `generate.py` rather than the SVG files directly, so the concepts stay
consistent with each other.
