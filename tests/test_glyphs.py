"""Pixel font glyphs at caption size: the period sits on the baseline, % reads as o / o, digits stay in the cap rows."""
import os
from pathlib import Path

import numpy as np

from psl import preset
from psl.captions import _mask
from psl.font import font

CFG = preset()["caption"]
FNT = font(CFG["font"])
K = int(CFG.get("scale", 1))
BASE = FNT.cap_height * K - 1          # last cap row in a caption mask


def rows_of(m):
    return np.where(m.any(1))[0]


def test_period_on_baseline():
    m = _mask(FNT, ".", CFG)
    r = rows_of(m)
    assert len(r), "period draws nothing"
    assert r.max() == BASE, f"period bottom row {r.max()}, baseline {BASE} (raised period)"
    assert len(r) <= K, "period is taller than one font pixel"


def test_period_in_number_aligns_with_digit_bottoms():
    m = _mask(FNT, "1.7%", CFG)
    one = _mask(FNT, "1", CFG)
    assert rows_of(m).max() == rows_of(one).max() == BASE


def _blobs(bits):
    """4-connected components of a bool array -> list of sets of (y, x)."""
    seen, out = set(), []
    for y, x in zip(*np.where(bits)):
        if (y, x) in seen:
            continue
        stack, comp = [(y, x)], set()
        while stack:
            p = stack.pop()
            if p in seen or not (0 <= p[0] < bits.shape[0] and 0 <= p[1] < bits.shape[1]) or not bits[p]:
                continue
            seen.add(p)
            comp.add(p)
            stack += [(p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)]
        out.append(comp)
    return out


def test_percent_reads_as_o_slash_o():
    _, _, _, bits = FNT.glyph("%")
    h, w = bits.shape
    assert h == FNT.cap_height, "percent must span the cap height"
    # the slash: one continuous diagonal from top-right to bottom-left
    for y in range(h):
        x = round((w - 1) * (1 - y / (h - 1)))
        assert bits[y, x], f"slash broken at row {y}"
    # two small o's: ink in the top-left and bottom-right corners, apart from the slash
    assert bits[0, 0] and bits[h - 1, w - 1]
    tl, br = bits[:2, :2].sum(), bits[h - 2:, w - 2:].sum()
    assert tl >= 2 and br >= 2, "the o's are missing"
    assert not bits[0, w // 2] and not bits[h - 1, w // 2], "top and bottom rows must not be solid bars"
    # o's apart from the slash: removing the diagonal leaves exactly two blobs, one per corner
    rest = bits.copy()
    for y in range(h):
        rest[y, round((w - 1) * (1 - y / (h - 1)))] = False
    blobs = _blobs(rest)
    assert len(blobs) == 2, f"expected two o's beside the slash, found {len(blobs)} blobs"


def test_digits_tabular_and_in_cap_rows():
    advs = {FNT.glyph(d)[0] for d in "0123456789"}
    assert len(advs) == 1
    for d in "0123456789":
        r = rows_of(_mask(FNT, d, CFG))
        assert r.min() == 0 and r.max() == BASE, f"digit {d} rows {r.min()}..{r.max()}"


def test_glyph_crop_saved():
    """Render '1.7%' at caption size, upscale 4x nearest neighbour, save for a look (path from env or the film)."""
    m = _mask(FNT, "1.7%", CFG)
    img = np.where(np.pad(m, 4)[..., None], np.array([255, 191, 64], np.uint8), np.array([20, 24, 40], np.uint8))
    img = np.repeat(np.repeat(img, 4, 0), 4, 1)
    out = Path(os.environ.get("PSCI_GLYPH_OUT", r"E:\ClaudeVideo\films\taipei101-damper\review_fix3\glyph_1.7pct.png"))
    if not out.parent.parent.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    Image.fromarray(img).save(out)
    assert out.exists()
