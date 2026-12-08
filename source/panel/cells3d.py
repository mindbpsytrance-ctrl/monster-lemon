"""v16: Monster Lemon's panel images from the Blender renders (render3d.py --what preview,cells at
--scale 16): the background (preview_raw.png, the default settings) and every moving part
cropped from its frame (render3d/frames/frame_<k>.png: every knob at k / 30, every switch's k-th pad lit,
the smiley at stage k), a soft glow round the lit parts as in preview3d.py. Writes panel/out/<name>.svg
(as art.main did: bg, ptr_<KEY>_<k>, sw_<KEY>_<s>, type_<KEY>_<t>, plus emb_<j>), cells.json and
preview.png (the default settings).
usage: python3 -I panel/cells3d.py"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import art  # noqa: E402
from preview3d import glow  # noqa: E402

R3 = HERE / "render3d"


def emblem_cell(lay):
    x, y, w, h = lay["emblem"]["cell"]
    x0, y0 = math.floor(x), math.floor(y)
    return x0, y0, math.ceil(x + w) - x0, math.ceil(y + h) - y0


def main():
    lay = json.loads((R3 / "layout.json").read_text())
    art.SCALE = S = 16.0   # v16d (the user: blurry in Bitwig): 16 px per unit, sharp on dense screens and zooms
    frames = {}

    def frame(k):
        if k not in frames:
            im = Image.open(R3 / "frames" / f"frame_{k:02d}.png").convert("RGB")
            assert im.size == (art.W * S, art.H * S), im.size
            frames[k] = glow(im, S * 0.35).convert("RGBA")
        return frames[k]

    def crop(im, cell):
        x, y, w, h = cell
        return im.crop((round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)))

    art.OUT.mkdir(exist_ok=True)
    for old in art.OUT.glob("*.svg"):
        old.unlink()
    cells, images = {}, {}
    bg = glow(Image.open(R3 / "preview_raw.png").convert("RGB"), S * 0.35).convert("RGBA")
    assert bg.size == (art.W * S, art.H * S), bg.size
    cells["bg"] = (0, 0, art.W, art.H)
    images["bg"] = (bg, True)
    for key in art.KNOBS:
        for k in range(art.POINTERS):
            name = f"ptr_{key}_{k}"
            cells[name] = art.knob_cell(key)
            images[name] = (crop(frame(k), cells[name]), True)
    for key, sw in art.SWITCHES.items():
        for s in range(len(sw[5])):
            name = f"sw_{key}_{s}"
            cells[name] = art.switch_cell(key)
            images[name] = (crop(frame(s), cells[name]), True)
    for key in art.TYPES:
        for t in range(len(art.TYPE_NAMES)):
            name = f"type_{key}_{t}"
            cells[name] = art.TYPES[key]
            images[name] = (art.render(cells[name], lambda c, key=key, t=t: art.draw_type(c, key, t)), False)
    ec = emblem_cell(lay)
    for j in range(lay["emblem"]["stages"]):
        name = f"emb_{j}"
        cells[name] = ec
        images[name] = (crop(frame(j), ec), True)
    total = 0
    for name, (image, opaque) in images.items():
        text_svg = art.svg(image, cells[name], opaque)
        (art.OUT / f"{name}.svg").write_text(text_svg, encoding="utf-8")
        total += len(text_svg)
    (art.OUT / "cells.json").write_text(json.dumps(cells))
    # the preview at the default settings: the background and the default types over it
    panel = bg.copy()
    for key in art.TYPES:
        t = lay["preview"]["switches"][key]
        x, y, _, _ = cells[f"type_{key}_{t}"]
        panel.alpha_composite(images[f"type_{key}_{t}"][0], (round(x * S), round(y * S)))
    panel.convert("RGB").save(art.OUT / "preview.png")
    print(f"{len(images)} images, {total / 1e6:.2f} MB of SVG")
    return lay


if __name__ == "__main__":
    main()
