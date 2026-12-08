"""v15: the 3D preview as Bitwig will show it: render3d's render, a soft glow round the lit parts
(LEDs, lit pads: Cycles has no bloom), the type windows' names (art.draw_type) laid over.
usage: python3 -I panel/preview3d.py OUT.png [SCALE]"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import art  # noqa: E402


def glow(im, radius, gain=0.7):
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    mx, mn = a.max(-1), a.min(-1)
    lit = ((mx > 0.8) & (mx - mn > 0.35))[..., None] * a       # bright and coloured: an LED or a lit edge
    blur = np.asarray(Image.fromarray((lit * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius))).astype(np.float32) / 255
    out = 1 - (1 - a) * (1 - gain * blur)                       # screen
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


def main(out, scale=12):
    art.SCALE = scale
    im = glow(Image.open(HERE / "render3d" / "preview_raw.png"), scale * 0.35).convert("RGBA")
    lay = json.loads((HERE / "render3d" / "layout.json").read_text())
    for key, (x, y, w, h) in art.TYPES.items():
        t = lay["preview"]["switches"][key]
        im.alpha_composite(art.render((x, y, w, h), lambda c, key=key, t=t: art.draw_type(c, key, t)),
                           (round(x * scale), round(y * scale)))
    im.convert("RGB").save(out)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 12)
