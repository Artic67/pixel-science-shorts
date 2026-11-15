#!/usr/bin/env python3
"""Bake a TTF pixel font into a JSON glyph atlas at its native pixel size (run once per font; needs Pillow).

  python scripts/bake_font.py assets/fonts/PixelifySans.ttf 16 assets/fonts/caption16.json
  python scripts/bake_font.py assets/fonts/Silkscreen-Regular.ttf 8 assets/fonts/label8.json

The engine reads only the atlas, so rendering never depends on the FreeType build of the machine.
Digits get one shared advance (tabular numerals).
"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

CHARS = "".join(chr(c) for c in range(32, 127)) + "°×·±µ²³’%"


def main():
    ttf, size, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    font = ImageFont.truetype(ttf, size)
    asc, desc = font.getmetrics()
    glyphs = {}
    pad = size
    for ch in dict.fromkeys(CHARS):
        im = Image.new("1", (size * 3, size * 3), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((pad, pad), ch, font=font, fill=1)
        box = im.getbbox()
        adv = int(round(font.getlength(ch)))
        if not box:
            glyphs[ch] = {"adv": adv, "ox": 0, "oy": 0, "rows": []}
            continue
        x0, y0, x1, y1 = box
        px = im.load()
        rows = ["".join("1" if px[x, y] else "0" for x in range(x0, x1)) for y in range(y0, y1)]
        glyphs[ch] = {"adv": adv, "ox": x0 - pad, "oy": y0 - pad, "rows": rows}
    cell = max(glyphs[c]["adv"] for c in "0123456789")
    for c in "0123456789":                               # tabular: centre each digit in the widest digit cell
        g = glyphs[c]
        g["ox"] += (cell - g["adv"]) // 2
        g["adv"] = cell
    if "Silkscreen" in ttf:                              # the face has no micro sign: a hand-made one
        glyphs["\u00b5"] = {"adv": 6, "ox": 0, "oy": glyphs["H"]["oy"] + 1, "rows": ["10010", "10010", "10010", "11101", "10000", "10000"]}
    H = glyphs["H"]
    atlas = {"source": ttf.replace("\\", "/").split("/")[-1], "size": size, "ascent": asc, "descent": desc,
             "cap_top": H["oy"], "cap_height": len(H["rows"]), "digit_cell": cell, "glyphs": glyphs}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(atlas, f, ensure_ascii=False, separators=(",", ":"))
    print(out, "cap height", atlas["cap_height"], "cap top", atlas["cap_top"], "digit cell", cell, "glyphs", len(glyphs))


if __name__ == "__main__":
    main()
