"""Regenerate the logo concepts as SVG. Square app-icon format, 1024x1024.

    python3 docs/logo/generate.py

Then render to PNG however you like; these were rendered with headless
Chromium. Edit the colours and geometry here rather than hand-editing the SVG,
so all three concepts stay consistent.
"""
from pathlib import Path

OUT = Path("/home/user/receipt-parser/docs/logo")
OUT.mkdir(parents=True, exist_ok=True)

SIZE = 1024
BG_RADIUS = 224          # squircle-ish, reads well on marketplace grids


def receipt_path(left, top, right, bottom, corner=34, teeth=8):
    """A receipt: rounded top corners, torn zigzag along the bottom."""
    width = right - left
    tooth = width / teeth
    half = tooth / 2
    depth = 30

    parts = [
        f"M{left},{top + corner}",
        f"a{corner},{corner} 0 0 1 {corner},{-corner}",
        f"L{right - corner},{top}",
        f"a{corner},{corner} 0 0 1 {corner},{corner}",
        f"L{right},{bottom}",
    ]
    for _ in range(teeth):
        parts.append(f"l{-half},{depth}")
        parts.append(f"l{-half},{-depth}")
    parts.append("Z")
    return " ".join(parts)


def bar(x, y, w, h, fill, radius=None, opacity=1.0):
    radius = h / 2 if radius is None else radius
    extra = f' opacity="{opacity}"' if opacity != 1.0 else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"{extra}/>'


# ---------------------------------------------------------------- concept A
# Receipt being scanned: brand blue, a bright beam crossing the paper.
def concept_a() -> str:
    left, right, top, bottom = 300, 724, 170, 772
    ink, faint = "#9aa7b8", "#c9d2dd"
    rows = "".join(
        bar(352, y, w, 20, ink if w > 200 else faint)
        for y, w in ((372, 230), (424, 150), (476, 196))
    )
    amounts = "".join(bar(596, y, 76, 20, faint) for y in (372, 424, 476))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0.4" y2="1">
      <stop offset="0" stop-color="#4b86e8"/><stop offset="1" stop-color="#1b4aa6"/>
    </linearGradient>
    <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#5de4c7" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#5de4c7" stop-opacity="0.45"/>
      <stop offset="1" stop-color="#5de4c7" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="paper"><path d="{receipt_path(left, top, right, bottom)}"/></clipPath>
  </defs>

  <rect width="{SIZE}" height="{SIZE}" rx="{BG_RADIUS}" fill="url(#bg)"/>
  <path d="{receipt_path(left, top, right, bottom)}" fill="#ffffff"/>

  <!-- merchant line, heavier than the rest -->
  {bar(352, 246, 200, 30, "#2f3b4d")}
  {bar(352, 296, 128, 16, faint)}
  {rows}{amounts}
  {bar(352, 546, 320, 6, "#e1e7ee", radius=3)}
  <!-- the total, the one number anyone cares about -->
  {bar(352, 580, 110, 34, "#1b4aa6")}
  {bar(542, 580, 130, 34, "#1b4aa6")}

  <!-- scan beam, clipped so it only lights the paper -->
  <g clip-path="url(#paper)">
    <rect x="{left}" y="400" width="{right - left}" height="150" fill="url(#beam)"/>
  </g>
  <rect x="252" y="470" width="520" height="10" rx="5" fill="#5de4c7"/>
</svg>"""


# ---------------------------------------------------------------- concept B
# Receipt plus a magnifier: reading and checking, on a dark slate ground.
def concept_b() -> str:
    left, right, top, bottom = 276, 668, 150, 736
    faint = "#c9d2dd"
    rows = "".join(
        bar(328, y, w, 18, "#9aa7b8" if w > 180 else faint)
        for y, w in ((344, 212), (392, 140), (440, 180))
    )
    amounts = "".join(bar(540, y, 72, 18, faint) for y in (344, 392, 440))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0.3" y2="1">
      <stop offset="0" stop-color="#2b3444"/><stop offset="1" stop-color="#161c26"/>
    </linearGradient>
  </defs>

  <rect width="{SIZE}" height="{SIZE}" rx="{BG_RADIUS}" fill="url(#bg)"/>
  <path d="{receipt_path(left, top, right, bottom)}" fill="#ffffff"/>

  {bar(328, 226, 186, 28, "#2f3b4d")}
  {bar(328, 272, 118, 14, faint)}
  {rows}{amounts}
  {bar(328, 500, 284, 6, "#e1e7ee", radius=3)}
  {bar(328, 532, 100, 30, "#2f6fdb")}
  {bar(496, 532, 116, 30, "#2f6fdb")}

  <!-- magnifier: inspection, not surveillance -->
  <g>
    <line x1="672" y1="676" x2="770" y2="774" stroke="#161c26" stroke-width="76" stroke-linecap="round"/>
    <line x1="676" y1="680" x2="766" y2="770" stroke="#f0b429" stroke-width="48" stroke-linecap="round"/>
    <circle cx="610" cy="614" r="132" fill="#161c26"/>
    <circle cx="610" cy="614" r="108" fill="#f0b429"/>
    <circle cx="610" cy="614" r="74" fill="#161c26"/>
    <circle cx="610" cy="614" r="52" fill="#ffffff" opacity="0.92"/>
  </g>
</svg>"""


# ---------------------------------------------------------------- concept C
# Flat and light: the receipt itself is the mark, data resolving on the right.
def concept_c() -> str:
    left, right, top, bottom = 232, 606, 182, 790
    blue, deep = "#2f6fdb", "#17355f"
    rows = "".join(
        bar(282, y, w, 20, blue, opacity=0.35)
        for y, w in ((392, 196), (444, 136), (496, 168))
    )

    chips = ""
    for index, (y, w) in enumerate(((330, 190), (420, 150), (510, 210), (600, 120))):
        chips += bar(658, y, w, 42, blue, radius=12, opacity=0.9 if index % 2 == 0 else 0.55)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}">
  <rect width="{SIZE}" height="{SIZE}" rx="{BG_RADIUS}" fill="#eef2f8"/>

  <path d="{receipt_path(left, top, right, bottom)}" fill="#ffffff"
        stroke="{deep}" stroke-width="18" stroke-linejoin="round"/>

  {bar(282, 262, 176, 28, deep)}
  {bar(282, 312, 110, 14, blue, opacity=0.35)}
  {rows}
  {bar(282, 566, 272, 6, blue, radius=3, opacity=0.3)}
  {bar(282, 598, 96, 32, deep)}
  {bar(434, 598, 120, 32, deep)}

  <!-- the same lines, come out as clean structured values -->
  {chips}
</svg>"""


for name, svg in (("a-scan", concept_a()), ("b-magnifier", concept_b()), ("c-flat", concept_c())):
    (OUT / f"concept-{name}.svg").write_text(svg, encoding="utf-8")
    print(f"wrote concept-{name}.svg")
