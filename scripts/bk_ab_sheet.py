"""Paired A/B review sheets (K5).

python scripts/bk_ab_sheet.py <old_review_dir> <new_review_dir> <out_dir> --scenes s1,s2 --control s9 [--seed 1]

For each scene, the old and new keyframe sit side by side, with their motion strips below.
Which side is old is randomised per scene; the key goes to <out_dir>/../ab_key.json, outside the
folder the reviewer reads. The control scene is unchanged, so any "better" or "worse" on it is noise.
"""
import argparse, json, os, random
from PIL import Image, ImageDraw

KW, KH, MH = 270, 480, 131          # keyframe half size, motion strip height at 540 wide


def tile(sid, a_dir, b_dir):
    t = Image.new("RGB", (540, KH + 2 * MH + 24), (20, 18, 30))
    d = ImageDraw.Draw(t)
    for i, src in enumerate((a_dir, b_dir)):
        k = Image.open(os.path.join(src, "keyframes", sid + ".png")).convert("RGB").resize((KW, KH), Image.NEAREST)
        t.paste(k, (i * KW, 24))
        m = os.path.join(src, "motion", sid + ".png")
        if os.path.exists(m):
            t.paste(Image.open(m).convert("RGB").resize((540, MH), Image.NEAREST), (0, 24 + KH + i * MH))
    d.text((4, 4), f"{sid}   A (left, motion row 1)   B (right, motion row 2)", fill=(255, 200, 80))
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old"); ap.add_argument("new"); ap.add_argument("out")
    ap.add_argument("--scenes", required=True); ap.add_argument("--control", required=True)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    scenes = [s for s in a.scenes.split(",") if s] + [a.control]
    rnd.shuffle(scenes)
    os.makedirs(a.out, exist_ok=True)
    key, tiles = {}, []
    for sid in scenes:
        old_left = rnd.random() < 0.5
        key[sid] = {"A": "old" if old_left else "new", "B": "new" if old_left else "old",
                    "control": sid == a.control}
        tiles.append(tile(sid, a.old if old_left else a.new, a.new if old_left else a.old))
    per = 6
    for n in range(0, len(tiles), per):
        group = tiles[n:n + per]
        cols = 3
        rows = (len(group) + cols - 1) // cols
        w, h = group[0].size
        sheet = Image.new("RGB", (cols * w, rows * h), (0, 0, 0))
        for i, t in enumerate(group):
            sheet.paste(t, ((i % cols) * w, (i // cols) * h))
        sheet.save(os.path.join(a.out, f"ab_{n // per + 1:02d}.png"))
    with open(os.path.join(os.path.dirname(os.path.abspath(a.out)), "ab_key.json"), "w") as f:
        json.dump({"scenes": key, "order": scenes}, f, indent=1)
    print(f"{len(tiles)} pairs in {(len(tiles) + per - 1) // per} sheets; key written beside {a.out}")


if __name__ == "__main__":
    main()
