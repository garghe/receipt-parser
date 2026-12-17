# Logo concepts

Three square app-icon concepts for the skill listing, each as SVG plus PNG at
1024 and 512.

| Concept | Reads as | Notes |
| --- | --- | --- |
| `a-scan` | Receipt with a scan beam crossing it | Cleanest. The beam fades below ~48px, leaving a plain receipt |
| `b-magnifier` | Receipt being inspected | Most distinctive small; the amber lens stands out in a grid of blue tech logos |
| `c-flat` | Receipt with values resolving beside it | Lightest. Its pale background disappears against a white page |

Regenerate after editing colours or geometry:

```bash
python3 docs/logo/generate.py
```

Edit `generate.py` rather than the SVG files directly, so the three stay
consistent with each other.
