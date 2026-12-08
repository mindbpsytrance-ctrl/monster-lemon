"""Acid Citron's panel: the layout (shared with build_device.py) and its art, drawn with pycairo
into panel/out/<name>.svg (each image exactly its cell, 4 SVG px per unit, rendered at SCALE px
per unit for dense screens):
  bg                 the whole panel, opaque (JPEG): sections, labels, knob scales
  ptr_<KEY>_<k>      knob KEY at its k-th of POINTERS positions (transparent outside the knob)
  sw_<KEY>_<s>       switch KEY showing state s
plus out/cells.json (name -> [x, y, w, h]) and out/preview.png (the default settings).
Our own look: a yellow panel, black knobs, Grid-style section headers.

usage: python3 -I panel/art.py
"""
from __future__ import annotations

import base64
import io
import json
import math
import random
from pathlib import Path

import cairo
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
PX_PER_UNIT = 4.0
SCALE = 8.0
W, H = 251, 53      # v13 (the user: it must fit a full screen): 356 -> 233; v14c (the user: a little bigger): 251
POINTERS = 31
TRAVEL = 300.0          # degrees
CHEEK = 2.0             # the wooden end cheeks
KD, PITCH = 10, 13      # v14c: every knob 10 units, columns 13 apart (v13: 9, 12)
ROWS = (10, 24, 38)     # the knob rows' tops (labels under them)
LABEL = 1.5             # the labels' size

YELLOW = (0.93, 0.75, 0.13)
YELLOW_DARK = (0.80, 0.60, 0.06)
INK = (0.085, 0.075, 0.065)
CREAM = (0.98, 0.95, 0.86)
LED_ON = (1.0, 0.22, 0.08)
FONT = "Rubik"                 # v15 (the user: round letters)

# sections: title, x, w
SECTIONS = []
_x = 3
for _title, _w in (("VOICE", 39), ("FILTER", 39), ("ENVELOPES", 26), ("ACCENT", 39),
                   ("4-BAND DISTORTION", 66), ("OUTPUT", 26)):
    SECTIONS.append((_title, _x, _w))
    _x += _w + 2
SX = {t: x for t, x, _ in SECTIONS}
TOP = 6                 # section boxes from here to H - 2 (v14c: the name band 5 high)


def at(section, col, row, d=KD):
    """A knob's cell: column col, row row of a section (a smaller knob centred in the slot)."""
    return SX[section] + 2 + PITCH * col + (KD - d) // 2, ROWS[row] + (KD - d) // 2, d


def slot(section, col):
    return SX[section] + 2 + PITCH * col


# the distortion's band columns (12 wide): title, type window, drive, level; the crossovers astride the
# columns' borders at the bottom; the mix and tone in a fifth column
BAND_X = [slot("4-BAND DISTORTION", k) - 1 for k in range(4)]
BANDS = [("LO", "LOW"), ("LM", "LO-MID"), ("HM", "HI-MID"), ("HI", "HIGH")]
TYPE_NAMES = ["TUBE", "DRIVE", "DIST", "GRIT", "FUZZ", "METAL", "FOLD", "CRUSH"]
TYPES = {f"TYPE_{b}": (bx + 1, 12, 11, 4) for (b, _), bx in zip(BANDS, BAND_X)}
# v13c (the user: coherent buttons): one module everywhere, a small push button 9 x 4.5 in a column;
# switches stack them, a TAP button is the size of two (9 x 9), all aligned on the knob columns
BTN_W, BTN_H = 10, 5
TAPS = {
    "TAP": (slot("ACCENT", 1), 40, 10, 10, "TAP ACC", (0.86, 0.17, 0.12), (0.5, 0.05, 0.03)),
    "TAP_SLIDE": (slot("VOICE", 1), 40, 10, 10, "TAP SLIDE", (0.93, 0.5, 0.1), (0.58, 0.26, 0.03)),
}


# knob preset id -> (x, y, cell size, label); the label under the knob
KNOBS = {
    # v14 (the user: no Pulse): the voice's third column, rows 1-2, holds the lemon emblem
    "TUNE": (*at("VOICE", 0, 0), "TUNING"),
    "SLIDE": (*at("VOICE", 1, 0), "SLIDE TIME"),
    "BASS": (*at("VOICE", 2, 0), "BASS"),
    "SUB": (*at("VOICE", 0, 1), "SUB OSC"),
    "CUTOFF": (*at("FILTER", 0, 0), "CUT OFF"),
    "RES": (*at("FILTER", 1, 0), "RESONANCE"),
    "ENV_MOD": (*at("FILTER", 2, 0), "ENV MOD"),
    "ENV_ATTACK": (*at("FILTER", 0, 1), "ENV ATTACK"),
    "TRACKING": (*at("FILTER", 1, 1), "TRACKING"),
    "FILTER_FM": (*at("FILTER", 2, 1), "FILTER FM"),
    "OVERDRIVE": (*at("FILTER", 0, 2), "OVERDRIVE"),
    "DECAY": (*at("ENVELOPES", 0, 0), "DECAY"),
    "NORM_DECAY": (*at("ENVELOPES", 1, 0), "NORM DECAY"),
    "SOFT_ATTACK": (*at("ENVELOPES", 0, 1), "SOFT ATTACK"),
    "RELEASE": (*at("ENVELOPES", 1, 1), "RELEASE"),
    "ACCENT": (*at("ACCENT", 0, 0), "ACCENT"),
    "ACC_VOL": (*at("ACCENT", 1, 0), "ACC VOL"),
    "ACC_ATTACK": (*at("ACCENT", 2, 0), "ACC ATTACK"),
    "ACC_DECAY": (*at("ACCENT", 0, 1), "ACC DECAY"),
    **{f"DRV_{b}": (bx + 2, 17, 10, "DRIVE") for (b, _), bx in zip(BANDS, BAND_X)},
    **{f"LVL_{b}": (bx + 3, 30, 8, "LEVEL") for (b, _), bx in zip(BANDS, BAND_X)},
    **{f"XO_{k}": (BAND_X[k] - 4, 41, 8, "") for k in (1, 2, 3)},
    "DIST": (*at("4-BAND DISTORTION", 4, 0), "MIX"),
    "DIST_TONE": (*at("4-BAND DISTORTION", 4, 1), "TONE"),
    "VOLUME": (*at("OUTPUT", 0, 0), "VOLUME"),
    "VEL_AMP": (*at("OUTPUT", 1, 0), "VELOCITY"),
}
SWITCHES = {
    "SUB_OCT": (slot("VOICE", 1), 26, 10, 10, "OCTAVE", ["-1", "-2"]),
    "WAVE": (slot("VOICE", 0), 40, 10, 10, "WAVE", ["SAW", "SQUARE"]),
    "HI_RES": (slot("FILTER", 1), 40, 10, 10, "HI RES", ["OFF", "ON"]),
    "FM_SRC": (slot("FILTER", 2), 40, 10, 10, "FM SRC", ["VCA", "FILTER"]),
    "ACCENT_LOCK": (slot("ACCENT", 1), 26, 10, 10, "ACCENT IN", ["VELO", "ALWAYS"]),
    "SWEEP_SPEED": (slot("ACCENT", 2), 26, 10, 20, "SWEEP", ["FAST", "NORM", "SLOW", "OFF"]),
    "MUFFLER": (slot("OUTPUT", 0) + 6, 26, 10, 15, "MUFFLER", ["OFF", "SOFT", "HARD"]),
}
VERTICAL = set(SWITCHES)
ROTARY = {"SWEEP_SPEED"}   # v17: a metal rotary selector (v17c: a native knob under it); the others: bat toggles


def knob_cell(key):
    x, y, d, _ = KNOBS[key]
    return x, y, d, d


def switch_cell(key):
    x, y, w, h = SWITCHES[key][:4]
    return x, y, w, h


def font(c, size, bold=True):
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def text(c, s, x, y, size, color=INK, bold=True, align=0.5):
    font(c, size, bold)
    e = c.text_extents(s)
    c.set_source_rgb(*color)
    c.move_to(x - e.x_bearing - e.width * align, y + size * 0.36)
    c.show_text(s)


def printed(c, s, x, y, size, align=0.5):
    """Silkscreened text: ink with a faint light edge below (paint on a slightly worn panel)."""
    font(c, size, True)
    e = c.text_extents(s)
    c.set_source_rgba(1, 0.95, 0.75, 0.35)
    c.move_to(x - e.x_bearing - e.width * align + 0.06, y + size * 0.36 + 0.08)
    c.show_text(s)
    text(c, s, x, y, size, INK, True, align)


def rounded(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()


def screw(c, x, y, r, slot):
    """A Phillips panel screw: shadow, domed head, cross."""
    c.arc(x + 0.12, y + 0.18, r * 1.05, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.45)
    c.fill()
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r)
    g.add_color_stop_rgb(0, 0.92, 0.92, 0.9)
    g.add_color_stop_rgb(0.6, 0.6, 0.6, 0.58)
    g.add_color_stop_rgb(1, 0.3, 0.3, 0.3)
    c.arc(x, y, r, 0, 2 * math.pi)
    c.set_source(g)
    c.fill()
    c.set_line_width(r * 0.22)
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    for a in (slot, slot + math.pi / 2):
        c.move_to(x - r * 0.62 * math.cos(a), y - r * 0.62 * math.sin(a))
        c.line_to(x + r * 0.62 * math.cos(a), y + r * 0.62 * math.sin(a))
        c.set_source_rgba(0.12, 0.12, 0.12, 0.9)
        c.stroke()


def wood(c, x, w):
    """An end cheek: walnut, its grain along the height."""
    g = cairo.LinearGradient(x, 0, x + w, 0)
    g.add_color_stop_rgb(0, 0.22, 0.12, 0.06)
    g.add_color_stop_rgb(0.5, 0.36, 0.2, 0.1)
    g.add_color_stop_rgb(1, 0.2, 0.11, 0.05)
    c.rectangle(x, 0, w, H)
    c.set_source(g)
    c.fill()
    rnd = random.Random(int(x * 7) + 3)
    for k in range(26):
        gx = x + rnd.uniform(0.1, w - 0.1)
        ph, amp, per = rnd.uniform(0, 6.3), rnd.uniform(0.05, 0.25), rnd.uniform(6, 20)
        c.move_to(gx, 0)
        for i in range(1, 54):
            c.line_to(gx + amp * math.sin(ph + i / per * 6.28), i)
        c.set_source_rgba(0.08, 0.04, 0.02, rnd.uniform(0.12, 0.35))
        c.set_line_width(rnd.uniform(0.04, 0.12))
        c.stroke()
    # its rounded edges
    for ex, a in ((x, 0.35), (x + w - 0.25, 0.25)):
        c.rectangle(ex, 0, 0.25, H)
        c.set_source_rgba(0, 0, 0, a)
        c.fill()


def draw_bg(c):
    x0, x1 = CHEEK, W - CHEEK
    wood(c, 0, CHEEK)
    wood(c, W - CHEEK, CHEEK)
    # powder-coated yellow, a little darker towards the bottom
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.95, 0.78, 0.17)
    g.add_color_stop_rgb(1, 0.86, 0.66, 0.1)
    c.rectangle(x0, 0, x1 - x0, H)
    c.set_source(g)
    c.fill()
    # the name band: black anodised, a highlight on its lower edge
    g = cairo.LinearGradient(0, 0, 0, 6)
    g.add_color_stop_rgb(0, 0.13, 0.12, 0.11)
    g.add_color_stop_rgb(1, 0.05, 0.05, 0.05)
    c.rectangle(x0, 0, x1 - x0, 6)
    c.set_source(g)
    c.fill()
    c.rectangle(x0, 6, x1 - x0, 0.15)
    c.set_source_rgba(1, 0.9, 0.5, 0.35)
    c.fill()
    c.rectangle(x0, 6.15, x1 - x0, 0.35)
    c.set_source_rgba(0, 0, 0, 0.18)
    c.fill()
    text(c, "MONSTER LEMON", x0 + 6.5, 3, 3.4, YELLOW, align=0)
    text(c, "MONOPHONIC ACID SYNTHESIZER  ·  SLIDE  ·  ACCENT", x1 - 13, 3, 1.9, (0.85, 0.7, 0.25), bold=False, align=1)
    # the power LED, lit
    lx, ly = x1 - 9.5, 3
    for k in range(8):
        c.arc(lx, ly, 0.5 + 0.18 * k, 0, 2 * math.pi)
        c.set_source_rgba(*LED_ON, 0.05)
        c.fill()
    g = cairo.RadialGradient(lx - 0.15, ly - 0.15, 0.05, lx, ly, 0.55)
    g.add_color_stop_rgb(0, 1, 0.85, 0.7)
    g.add_color_stop_rgb(1, *LED_ON)
    c.arc(lx, ly, 0.55, 0, 2 * math.pi)
    c.set_source(g)
    c.fill()
    for sx in (x0 + 2.6, x1 - 2.6):
        screw(c, sx, 3, 1.05, 0.4 + sx * 0.07)
    for title, x, w in SECTIONS:
        # the section's printed frame, slightly embossed
        rounded(c, x + 0.08, TOP + 0.1, w, H - TOP - 2, 1.2)
        c.set_source_rgba(1, 0.95, 0.7, 0.45)
        c.set_line_width(0.3)
        c.stroke()
        rounded(c, x, TOP, w, H - TOP - 2, 1.2)
        c.set_source_rgba(*INK, 1)
        c.set_line_width(0.3)
        c.stroke()
        rounded(c, x, TOP, w, 3.2, 1.2)
        c.fill()
        c.rectangle(x, TOP + 1.6, w, 1.6)
        c.fill()
        text(c, title, x + w / 2, TOP + 1.6, 2.0, YELLOW)
    for key, (x, y, d, name) in KNOBS.items():
        cx, cy, r = x + d / 2, y + d / 2, d / 2
        c.set_source_rgb(*INK)
        for k in range(11):
            a = math.radians(-90 - TRAVEL / 2 + TRAVEL * k / 10)
            if k in (0, 5, 10):
                c.set_line_width(0.26)
                r0, r1 = r * 0.88, r * 1.02
            else:
                c.set_line_width(0.16)
                r0, r1 = r * 0.9, r * 0.97
            c.move_to(cx + r0 * math.cos(a), cy + r0 * math.sin(a))
            c.line_to(cx + r1 * math.cos(a), cy + r1 * math.sin(a))
            c.stroke()
        if name:
            printed(c, name, cx, y + d + 1.3, LABEL)
    for key, (x, y, w, h, name, items) in SWITCHES.items():
        if name:
            printed(c, name, x + w / 2, y - 1.3, LABEL)
    # v12: the band columns' titles and dividers, the crossovers' marks, the TAP buttons
    for (b, title), bx in zip(BANDS, BAND_X):
        printed(c, title, bx + 6, 12.2, 1.4)
        if bx > BAND_X[0]:
            c.move_to(bx, 11.8)
            c.line_to(bx, 42)
            c.set_source_rgba(*INK, 0.35)
            c.set_line_width(0.15)
            c.stroke()
    edge = BAND_X[3] + 12
    c.move_to(edge, 11.5)
    c.line_to(edge, 50)
    c.set_source_rgba(*INK, 0.35)
    c.set_line_width(0.15)
    c.stroke()
    printed(c, "X-OVER", BAND_X[0] + 4.5, 46.5, 1.3)   # the crossovers' row, at its left
    printed(c, "\u25b8", BAND_X[0] + 8.2, 46.5, 1.3)
    for key, (x, y, w, h, label, _, _) in TAPS.items():
        printed(c, label, x + w / 2, y - 1.3, LABEL)
        draw_tap(c, key, hole=False)


def bezel(c, x, y, w, h):
    """v13c-2 (the user disliked the 3D): a flat black frame round the push buttons."""
    rounded(c, x, y, w, h, 0.75)
    c.set_source_rgb(0.05, 0.05, 0.048)
    c.fill()


def cap(c, bx, by, bw, bh, top, bot, pressed=False):
    """A flat push button cap: one colour (darker when pressed), a thin outline. No shadow, no relief."""
    col = bot if pressed else top
    rounded(c, bx, by, bw, bh, 0.45)
    c.set_source_rgb(*col)
    c.fill()
    rounded(c, bx, by, bw, bh, 0.45)
    c.set_source_rgba(0, 0, 0, 0.35)
    c.set_line_width(0.08)
    c.stroke()
    return bx, by, bw, bh


def tap_led_cell(key):
    """v13d: the Tap's native LED, centred at the top of its cap (v14c: 4 x 4, centred on the 10-wide cap;
    Bitwig draws it as a square)."""
    x, y, w = TAPS[key][:3]
    return x + (w - 4) // 2, y + 1, 4, 4


def draw_tap(c, key, hole=False):
    """A TAP push button: two small buttons' size, a coloured cap, centred in its frame; a dark socket
    at its top under the native LED, the name below it."""
    x, y, w, h, _, top, bot = TAPS[key]
    bezel(c, x, y, w, h)
    fx, fy, fw, fh = cap(c, x + 0.45, y + 0.45, w - 0.9, h - 0.9, top, bot)
    lx, ly, lw, lh = tap_led_cell(key)
    c.arc(lx + lw / 2, ly + lh / 2, 1.2, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.55)
    c.fill()
    text(c, "TAP", fx + fw / 2, fy + fh * 0.74, 1.7, CREAM)


def draw_type(c, key, t):
    """A band's type window: a black display, the type's name lit in amber."""
    x, y, w, h = TYPES[key]
    rounded(c, x, y, w, h, 0.6)
    c.set_source_rgb(0.04, 0.035, 0.03)
    c.fill()
    rounded(c, x + 0.3, y + 0.3, w - 0.6, h - 0.6, 0.4)
    c.set_source_rgb(0.12, 0.07, 0.03)
    c.fill()
    text(c, TYPE_NAMES[t], x + w / 2 - 0.5, y + h / 2, 1.55, (0.5, 0.82, 1.0))   # v16: a cool display blue
    # a small arrow: it opens a menu
    ax, ay = x + w - 1.1, y + h / 2
    c.move_to(ax - 0.42, ay - 0.25)
    c.line_to(ax + 0.42, ay - 0.25)
    c.line_to(ax, ay + 0.32)
    c.close_path()
    c.set_source_rgb(0.4, 0.65, 0.85)
    c.fill()


def grain(img, seed=7):
    """The panel's wear: a fine grain and a soft vignette (numpy over the rendered background)."""
    import numpy as np
    a = np.asarray(img).astype(np.float32)
    rng = np.random.default_rng(seed)
    hgt, wid = a.shape[:2]
    n = rng.normal(0, 3.2, (hgt, wid, 1))
    speck = (rng.random((hgt, wid, 1)) < 0.0015) * rng.uniform(-28, -8, (hgt, wid, 1))
    yy, xx = np.mgrid[0:hgt, 0:wid]
    v = 1 - 0.1 * (((xx / wid - 0.5) * 1.3) ** 2 + ((yy / hgt - 0.45) * 1.6) ** 2)
    a[..., :3] = np.clip((a[..., :3] + n + speck) * v[..., None], 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def draw_knob(c, key, f):
    """v13c-2 (the user disliked the 3D): a flat analog knob, exactly centred in its cell: a dark skirt
    with a cream line, a fluted black body (the flutes turn), a flat aluminium cap, a cream pointer."""
    x, y, d, _ = KNOBS[key]
    cx, cy = x + d / 2, y + d / 2
    R = d / 2 * 0.82                 # the skirt
    rb = R * 0.74                    # the body
    ri = rb * 0.55                   # the cap
    a = math.radians(-90 - TRAVEL / 2 + TRAVEL * f)
    ca, sa = math.cos(a), math.sin(a)
    c.arc(cx, cy, R, 0, 2 * math.pi)
    c.set_source_rgb(0.16, 0.155, 0.15)
    c.fill()
    c.arc(cx, cy, R - 0.06, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.6)
    c.set_line_width(0.12)
    c.stroke()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(max(0.22, 0.03 * d))
    c.set_source_rgb(*CREAM)
    c.move_to(cx + rb * 1.04 * ca, cy + rb * 1.04 * sa)
    c.line_to(cx + R * 0.92 * ca, cy + R * 0.92 * sa)
    c.stroke()
    c.arc(cx, cy, rb, 0, 2 * math.pi)
    c.set_source_rgb(0.06, 0.058, 0.055)
    c.fill()
    n = 20
    c.set_line_width(max(0.1, 0.014 * d))
    c.set_source_rgb(0.2, 0.195, 0.19)
    for k in range(n):
        b = a + math.pi / n + 2 * math.pi * k / n
        c.move_to(cx + rb * 0.8 * math.cos(b), cy + rb * 0.8 * math.sin(b))
        c.line_to(cx + rb * 0.97 * math.cos(b), cy + rb * 0.97 * math.sin(b))
        c.stroke()
    c.arc(cx, cy, ri, 0, 2 * math.pi)
    c.set_source_rgb(0.7, 0.69, 0.66)
    c.fill()
    for k in range(2, 10, 2):
        c.arc(cx, cy, ri * k / 10, 0, 2 * math.pi)
        c.set_source_rgba(1, 1, 1, 0.1)
        c.set_line_width(ri / 22)
        c.stroke()
    c.arc(cx, cy, ri, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.5)
    c.set_line_width(0.08)
    c.stroke()
    c.set_line_width(max(0.3, 0.045 * d))
    c.set_source_rgb(*CREAM)
    c.move_to(cx + ri * 1.1 * ca, cy + ri * 1.1 * sa)
    c.line_to(cx + rb * 0.92 * ca, cy + rb * 0.92 * sa)
    c.stroke()
    c.set_line_width(max(0.16, 0.022 * d))
    c.set_source_rgb(0.12, 0.12, 0.12)
    c.move_to(cx + ri * 0.2 * ca, cy + ri * 0.2 * sa)
    c.line_to(cx + ri * 0.92 * ca, cy + ri * 0.92 * sa)
    c.stroke()


def draw_switch(c, key, state):
    """A column of flat push buttons in a black frame, evenly spaced; a red LED in the pressed one,
    the name centred on its cap."""
    x, y, w, h, _, items = SWITCHES[key]
    n = len(items)
    bezel(c, x, y, w, h)
    m, gap = 0.45, 0.3
    ch = (h - 2 * m - (n - 1) * gap) / n
    for k, name in enumerate(items):
        on = k == state
        top, bot = (0.9, 0.88, 0.82), (0.68, 0.66, 0.6)
        fx, fy, fw, fh = cap(c, x + m, y + m + k * (ch + gap), w - 2 * m, ch, top, bot, pressed=on)
        lr = min(0.3, fh * 0.15)
        lx, ly = fx + 0.4 + lr, fy + fh / 2
        c.arc(lx, ly, lr, 0, 2 * math.pi)
        c.set_source_rgb(*(LED_ON if on else (0.3, 0.07, 0.05)))
        c.fill()
        size = 1.4 if len(name) < 6 else 1.2
        text(c, name, fx + fw / 2 + 0.35, ly, size, INK)


def render(cell, painter):
    x, y, w, h = cell
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, round(w * SCALE), round(h * SCALE))
    c = cairo.Context(surface)
    c.scale(SCALE, SCALE)
    c.translate(-x, -y)
    painter(c)
    buf = io.BytesIO()
    surface.write_to_png(buf)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGBA")


def svg(image, cell, opaque=False):
    x, y, w, h = cell
    buffer = io.BytesIO()
    if opaque:
        image.convert("RGB").save(buffer, "JPEG", quality=92)
        mime = "jpeg"
    else:
        image.save(buffer, "PNG", optimize=True)
        mime = "png"
    data = base64.b64encode(buffer.getvalue()).decode()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w * PX_PER_UNIT:.2f}" height="{h * PX_PER_UNIT:.2f}" '
            f'viewBox="0 0 {w * PX_PER_UNIT:.2f} {h * PX_PER_UNIT:.2f}">'
            f'<image width="{w * PX_PER_UNIT:.2f}" height="{h * PX_PER_UNIT:.2f}" '
            f'xlink:href="data:image/{mime};base64,{data}"/></svg>')


def main(defaults=None):
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    cells, images = {}, {}
    cells["bg"] = (0, 0, W, H)
    images["bg"] = (grain(render(cells["bg"], draw_bg)), True)
    for key in KNOBS:
        for k in range(POINTERS):
            name = f"ptr_{key}_{k}"
            cells[name] = knob_cell(key)
            images[name] = (render(cells[name], lambda c, key=key, k=k: draw_knob(c, key, k / (POINTERS - 1))), False)
    for key, sw in SWITCHES.items():
        for s in range(len(sw[5])):
            name = f"sw_{key}_{s}"
            cells[name] = switch_cell(key)
            images[name] = (render(cells[name], lambda c, key=key, s=s: draw_switch(c, key, s)), False)
    for key in TYPES:
        for t in range(len(TYPE_NAMES)):
            name = f"type_{key}_{t}"
            cells[name] = TYPES[key]
            images[name] = (render(cells[name], lambda c, key=key, t=t: draw_type(c, key, t)), False)
    total = 0
    for name, (image, opaque) in images.items():
        text_svg = svg(image, cells[name], opaque)
        (OUT / f"{name}.svg").write_text(text_svg, encoding="utf-8")
        total += len(text_svg)
    (OUT / "cells.json").write_text(json.dumps(cells))
    # a preview at the given (or middle) settings
    defaults = defaults or {}
    panel = images["bg"][0].copy()
    for key in KNOBS:
        k = defaults.get(key, POINTERS // 2)
        x, y, _, _ = cells[f"ptr_{key}_{k}"]
        panel.alpha_composite(images[f"ptr_{key}_{k}"][0], (round(x * SCALE), round(y * SCALE)))
    for key in SWITCHES:
        s = defaults.get(key, 0)
        x, y, _, _ = cells[f"sw_{key}_{s}"]
        panel.alpha_composite(images[f"sw_{key}_{s}"][0], (round(x * SCALE), round(y * SCALE)))
    for key in TYPES:
        t = defaults.get(key, 0)
        x, y, _, _ = cells[f"type_{key}_{t}"]
        panel.alpha_composite(images[f"type_{key}_{t}"][0], (round(x * SCALE), round(y * SCALE)))
    panel.convert("RGB").save(OUT / "preview.png")
    print(f"{len(images)} images, {total / 1e6:.2f} MB of SVG")


if __name__ == "__main__":
    main()
