"""v14 (the user: a realistic look, made in Blender, an original machine inspired by the known 303s, a
small discreet psychedelic touch): the flat layers the 3D panel is built from, in panel units (art.py's
layout), PRINT px per unit, written to panel/render3d/:
  print.png    the panel's colour: anodised lemon aluminium, the black name band, printed ink, wood cheeks
  metal.png    where the panel is bare anodised metal (white) or ink / paint / wood (black)
  caps.png     the push buttons' caps, seen from above: colours and their printed names
  layout.json  every 3D part's place (knobs, switch frames and caps, taps, type windows, screws, LEDs)
               and the preview's settings (build_device.py's defaults)
render3d.py (Blender) builds the scene from them.

usage: python3 -I panel/print3d.py
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import cairo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import art  # noqa: E402

OUT = HERE / "render3d"
PRINT = 24                      # px per unit
W, H = art.W, art.H
X0, X1 = art.CHEEK, W - art.CHEEK
BAND = 5.0                      # the name band's height (v14c: 6.5 -> 5, room for bigger knobs)

# v15 (the user: the yellow hurt the eyes, KickForge's look liked, round letters): a soft graphite
# body as KickForge's, a brushed aluminium name plate, light legends; lemon only in small lit accents
# v16 (the user: no grey, no yellow; an ivory face, some wood, LEDs from blue to red): ivory paint,
# walnut cheeks and name band, warm dark legends
LEMON = (0.93, 0.9, 0.82)       # the panel's paint: ivory (the name kept: it is the bare face)
BAND_BLACK = (0.3, 0.17, 0.09)  # the walnut name band (its grain drawn over)
EAR = (0.3, 0.17, 0.09)         # the walnut cheeks
INK = (0.22, 0.2, 0.18)         # the legends: a warm dark grey
PLATE_INK = (0.95, 0.91, 0.82)  # the name band's inlaid letters
HEAD = (0.2, 0.18, 0.16)        # the bays' header strips
HEAD_TEXT = (0.95, 0.92, 0.84)
CREAM = (0.93, 0.91, 0.85)
LEMON_INK = (1.0, 0.82, 0.18)   # the small vivid accents
SANS = "Rubik"
TITLE = "Rubik"

# the emblem: the voice's free column, rows 1-2
EMBLEM = (art.slot("VOICE", 2) + 5, 35.5, 4.6)    # centre x, y, radius


def surface():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W * PRINT, H * PRINT)
    c = cairo.Context(s)
    c.scale(PRINT, PRINT)
    return s, c


def face(c, size, weight=cairo.FONT_WEIGHT_BOLD, family=SANS):
    c.select_font_face(family, cairo.FONT_SLANT_NORMAL, weight)
    c.set_font_size(size)


def label(c, s, x, y, size, colour=INK, align=0.5, family=SANS, weight=cairo.FONT_WEIGHT_BOLD, track=0.0):
    """Text centred (align 0.5) on x, its caps' middle on y; track: extra spacing per letter (units)."""
    face(c, size, weight, family)
    widths = [c.text_extents(ch).x_advance for ch in s]
    total = sum(widths) + track * (len(s) - 1)
    caps = c.text_extents("H").height
    c.set_source_rgb(*colour)
    px = x - total * align
    for ch, w in zip(s, widths):
        c.move_to(px, y + caps / 2)
        c.show_text(ch)
        px += w + track


# ---------------------------------------------------------------- the print

def wood(c, x, w):
    g = cairo.LinearGradient(x, 0, x + w, 0)
    g.add_color_stop_rgb(0, 0.2, 0.1, 0.05)
    g.add_color_stop_rgb(0.5, 0.33, 0.18, 0.09)
    g.add_color_stop_rgb(1, 0.19, 0.1, 0.045)
    c.rectangle(x, 0, w, H)
    c.set_source(g)
    c.fill()
    rnd = random.Random(int(x * 7) + 3)
    for _ in range(40):
        gx = x + rnd.uniform(0.05, w - 0.05)
        ph, amp, per = rnd.uniform(0, 6.3), rnd.uniform(0.03, 0.2), rnd.uniform(6, 20)
        c.move_to(gx, 0)
        for i in range(1, 54):
            c.line_to(gx + amp * math.sin(ph + i / per * 6.28), i)
        c.set_source_rgba(0.07, 0.035, 0.015, rnd.uniform(0.15, 0.4))
        c.set_line_width(rnd.uniform(0.03, 0.1))
        c.stroke()


def wood_band(c):
    """v16: the name band in walnut, its grain along the length."""
    rnd = random.Random(11)
    g = cairo.LinearGradient(0, 0, 0, BAND)
    g.add_color_stop_rgb(0, 0.36, 0.2, 0.1)
    g.add_color_stop_rgb(0.5, 0.3, 0.17, 0.085)
    g.add_color_stop_rgb(1, 0.22, 0.12, 0.06)
    c.rectangle(X0, 0, X1 - X0, BAND)
    c.set_source(g)
    c.fill()
    for _ in range(60):
        gy = rnd.uniform(0.1, BAND - 0.1)
        ph, amp, per = rnd.uniform(0, 6.3), rnd.uniform(0.03, 0.25), rnd.uniform(20, 70)
        c.move_to(X0, gy)
        for i in range(0, int(X1 - X0) + 1, 2):
            c.line_to(X0 + i, gy + amp * math.sin(ph + i / per * 6.28))
        c.set_source_rgba(0.08, 0.04, 0.015, rnd.uniform(0.12, 0.35))
        c.set_line_width(rnd.uniform(0.03, 0.1))
        c.stroke()


def rounded(c, x, y, w, h, r):
    art.rounded(c, x, y, w, h, r)


def wave(c, xa, xb, y):
    """The name band's psychedelic thread: a thin line whose waves swell and ebb, its colour sliding
    through the spectrum (magenta, orange, lemon, lime, cyan)."""
    stops = [(0.25, 0.45, 1.0), (0.65, 0.8, 1.0), (1.0, 0.85, 0.65), (1.0, 0.5, 0.15), (1.0, 0.15, 0.08)]   # v16: as the LEDs
    g = cairo.LinearGradient(xa, 0, xb, 0)
    for k, col in enumerate(stops):
        g.add_color_stop_rgb(k / (len(stops) - 1), *col)
    for phase, width, alpha in ((0.0, 0.16, 0.95), (math.pi, 0.08, 0.55)):
        c.move_to(xa, y)
        n = 600
        for i in range(n + 1):
            t = i / n
            x = xa + (xb - xa) * t
            env = math.sin(math.pi * t) ** 1.5
            c.line_to(x, y + 0.75 * env * math.sin(2 * math.pi * x / 3.1 + phase) * (0.6 + 0.4 * math.sin(6.0 * t)))
        c.set_source(g)
        c.set_line_width(width)
        c.stroke()


# v16d (the user: smoother, and a brain explosion at the end): 31 stages (one per render frame), the
# face from kind (0) to mad (FACE_STAGES - 1), then the head blowing up
EMBLEM_STAGES = 31
FACE_STAGES = 25
EMBLEM_CELL = (29, 23, 14, 19)      # room above the head for the blast (the BASS label ends at 22)


def _mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _ramp(m, a, b):
    return min(max((m - a) / (b - a), 0.0), 1.0)


def emblem(c, j=None):
    """v16c (the user: the acid smiley; kind, going mad and mean as the sound gets aggressive; v16d: then
    a brain explosion, as the meme): stage j of EMBLEM_STAGES, None: the default settings' stage."""
    if j is None:
        j = FORCE_STAGE if FORCE_STAGE is not None else emblem_stage(PREVIEW_SCORE)
    cx, cy, R = EMBLEM
    m = min(j / (FACE_STAGES - 1), 1.0)
    e = max(j - (FACE_STAGES - 1), 0) / (EMBLEM_STAGES - FACE_STAGES)    # the explosion, 0..1
    for ring, n, rr in ((R * 1.17, 36, 0.11), (R * 1.29, 44, 0.07)):
        for k in range(n):
            a = 2 * math.pi * (k + (0.5 if n == 44 else 0)) / n
            push = 1 + 0.12 * e * (0.5 + 0.5 * math.sin(k * 2.7)) if a > math.pi else 1.0
            c.arc(cx + ring * push * math.cos(a), cy + ring * push * math.sin(a), rr, 0, 2 * math.pi)
            c.set_source_rgb(*INK)
            c.fill()
    if e == 0:
        _face(c, m)
    else:
        _explode(c, e)
    label(c, "MONSTER", cx, cy + R * 1.29 + 2.3, 1.05, INK, track=0.18)
    label(c, "LEMON", cx, cy + R * 1.29 + 3.75, 1.05, INK, track=0.18)


def _cut(c, cx, cy, R, upper):
    """The skull's jagged crack across the forehead; the region above (upper) or below it."""
    y0 = cy - R * 0.42
    pts = [(cx - R * 1.3, y0 + R * 0.1)]
    for k in range(11):
        x = cx - R + 2 * R * k / 10
        pts.append((x, y0 + (R * 0.13 if k % 2 else -R * 0.08) + R * 0.05 * math.sin(k * 1.7)))
    pts.append((cx + R * 1.3, y0 + R * 0.1))
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    yb = cy - R * 2 if upper else cy + R * 2
    c.line_to(cx + R * 1.3, yb)
    c.line_to(cx - R * 1.3, yb)
    c.close_path()
    return pts


def _explode(c, e):
    """The mad face blowing its top: a heat-coloured blast, the skull cap flying off with the leaf,
    the brain popping up, sparks."""
    cx, cy, R = EMBLEM
    bx, by = cx, cy - R * 0.75
    # the blast: a spiky star, white-hot to red, rings of the LEDs' colours round it
    rb = R * (0.45 + 0.65 * e)            # rings and all inside the emblem's cell
    rnd = random.Random(5)
    n = 18
    c.move_to(bx + rb, by)
    for k in range(1, 2 * n):
        a = math.pi * k / n
        r = rb if k % 2 == 0 else rb * (0.55 + 0.15 * rnd.random())
        c.line_to(bx + r * math.cos(a), by + r * math.sin(a) * 0.85)
    c.close_path()
    g = cairo.RadialGradient(bx, by, 0, bx, by, rb)
    g.add_color_stop_rgb(0, 1.0, 0.98, 0.9)
    g.add_color_stop_rgb(0.35, 1.0, 0.72, 0.3)
    g.add_color_stop_rgb(0.75, 0.98, 0.32, 0.1)
    g.add_color_stop_rgb(1, 0.8, 0.1, 0.06)
    c.set_source(g)
    c.fill()
    if e > 0.4:
        for k, col in enumerate(((0.25, 0.5, 1.0), (0.35, 0.8, 0.95), (0.95, 0.35, 0.75))):
            rr = rb * (1.05 + 0.12 * k) * min((e - 0.4) / 0.6 * 1.2, 1.0)
            c.save()
            c.translate(bx, by)
            c.scale(1, 0.85)
            c.arc(0, 0, rr, math.pi * 1.05, math.pi * 1.95)
            c.restore()
            c.set_source_rgba(*col, 0.85)
            c.set_line_width(0.22)
            c.stroke()
    # the face drawn once, then painted in two pieces: below the crack, and the cap flying off
    c.push_group()
    _face(c, 1.0, both_spiral=True)
    face = c.pop_group()
    # the cap: up and tilted, its leaf on it
    c.save()
    c.translate(R * 0.08 * e, -R * (0.3 + 0.62 * e))
    c.translate(cx, cy - R * 0.5)
    c.rotate(-0.3 * e)
    c.translate(-cx, -(cy - R * 0.5))
    _cut(c, cx, cy, R, True)
    c.clip()
    c.set_source(face)
    c.paint()
    c.restore()
    # the brain, popping out of the open skull
    rise = R * 0.55 * min(e * 1.5, 1.0)
    c.save()
    c.translate(cx, cy - R * 0.5 - rise)
    c.set_source_rgb(0.98, 0.62, 0.7)
    c.arc(0, R * 0.05, R * 0.6, math.pi, 2 * math.pi)
    c.close_path()
    c.fill()
    for k in range(7):                       # a cloud of lobes
        a = math.pi * (0.1 + 0.8 * k / 6)
        c.arc(-math.cos(a) * R * 0.5, -math.sin(a) * R * 0.3, R * 0.22, 0, 2 * math.pi)
        c.fill()
    c.set_source_rgb(0.62, 0.22, 0.32)
    c.set_line_width(0.1)
    for k in range(5):                       # its folds
        x0 = -R * 0.5 + R * 0.25 * k
        c.move_to(x0, R * 0.0)
        c.curve_to(x0 + R * 0.1, -R * 0.25, x0 - R * 0.1, -R * 0.35, x0 + R * 0.05, -R * 0.5)
        c.stroke()
    c.move_to(0, R * 0.05)
    c.line_to(0, -R * 0.55)
    c.stroke()
    c.restore()
    # the lower face, its open skull rim dark
    c.save()
    pts = _cut(c, cx, cy, R, False)
    c.clip()
    c.set_source(face)
    c.paint()
    c.restore()
    c.move_to(*pts[1])
    for p in pts[2:-1]:
        c.line_to(*p)
    c.set_source_rgb(0.13, 0.07, 0.05)
    c.set_line_width(0.16)
    c.stroke()
    # sparks
    rnd = random.Random(9)
    for k in range(int(10 + 20 * e)):
        a = rnd.uniform(math.pi * 1.05, math.pi * 1.95)
        r = rb * rnd.uniform(0.9, 1.25)
        c.arc(bx + r * math.cos(a), by + r * math.sin(a) * 0.85, rnd.uniform(0.06, 0.16), 0, 2 * math.pi)
        c.set_source_rgb(*rnd.choice(((1.0, 0.6, 0.2), (1.0, 0.25, 0.1), (0.3, 0.6, 1.0), (1.0, 0.9, 0.7))))
        c.fill()


def _face(c, m, both_spiral=False):
    """The smiley itself (leaf, face, features) at madness m."""
    cx, cy, R = EMBLEM
    ink = (0.13, 0.07, 0.05)
    c.save()
    c.translate(cx + R * 0.35, cy - R * 0.92)
    c.rotate(-0.6)
    c.move_to(0, 0)
    c.curve_to(R * 0.25, -R * 0.3, R * 0.65, -R * 0.3, R * 0.85, 0)
    c.curve_to(R * 0.6, R * 0.22, R * 0.25, R * 0.22, 0, 0)
    c.restore()
    c.set_source_rgb(0.32, 0.5, 0.3)
    c.fill_preserve()
    c.set_source_rgb(*INK)
    c.set_line_width(0.1)
    c.stroke()
    # the face: a soft peach when kind, red hot when mad
    g = cairo.RadialGradient(cx - R * 0.3, cy - R * 0.35, R * 0.1, cx, cy, R)
    g.add_color_stop_rgb(0, *_mix((1.0, 0.76, 0.5), (1.0, 0.56, 0.22), m))
    g.add_color_stop_rgb(0.65, *_mix((0.98, 0.62, 0.34), (0.95, 0.33, 0.12), m))
    g.add_color_stop_rgb(1, *_mix((0.9, 0.48, 0.24), (0.78, 0.16, 0.07), m))
    c.arc(cx, cy, R, 0, 2 * math.pi)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgb(*INK)
    c.set_line_width(0.2)
    c.stroke()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    # the brows: none when kind, then lower and steeper, the left one higher (mad)
    b = _ramp(m, 0.1, 1.0)
    if b > 0:
        for sx, y0, y1 in ((-1, -0.62, -0.3), (1, -0.55, -0.28)):
            yo = -0.7 + (y0 + 0.7) * b
            yi = -0.62 + (y1 + 0.62) * b
            c.move_to(cx + sx * R * 0.62, cy + R * yo)
            c.curve_to(cx + sx * R * 0.42, cy + R * (yo + 0.08 * b - 0.05 * (1 - b)), cx + sx * R * 0.22,
                       cy + R * (yi - 0.06), cx + sx * R * 0.08, cy + R * yi)
            c.set_source_rgb(*ink)
            c.set_line_width(R * (0.05 + 0.06 * b))
            c.stroke()
    # the eyes: two black ovals when kind; then white eyes, the left one wide with a spiral that winds
    # up, the right one narrowing round a shrinking pupil
    w = _ramp(m, 0.2, 0.45)
    if w == 0:
        for sx in (-1, 1):
            c.save()
            c.translate(cx + sx * R * 0.33, cy - R * 0.2)
            c.scale(R * 0.1, R * 0.17)
            c.arc(0, 0, 1, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgb(*ink)
            c.fill()
    else:
        ex, ey, er = cx - R * 0.35, cy - R * (0.2 - 0.12 * w), R * (0.15 + 0.09 * m)
        c.arc(ex, ey, er, 0, 2 * math.pi)
        c.set_source_rgb(0.98, 0.95, 0.88)
        c.fill_preserve()
        c.set_source_rgb(*ink)
        c.set_line_width(0.09)
        c.stroke()
        turns = 0.6 + 2.4 * _ramp(m, 0.3, 1.0)
        c.move_to(ex, ey)
        for k in range(1, 90):
            t = k / 89
            a = t * turns * 2 * math.pi
            r = er * 0.85 * t
            c.line_to(ex + r * math.cos(a), ey + r * math.sin(a))
        c.set_line_width(0.07)
        c.stroke()
        c.arc(ex, ey, er * 0.25 * (1 - _ramp(m, 0.4, 0.8)) + 0.001, 0, 2 * math.pi)
        c.fill()
        if both_spiral:                     # v16d: the blast: both eyes spinning
            ex, ey, er = cx + R * 0.35, cy - R * 0.06, R * 0.22
            c.arc(ex, ey, er, 0, 2 * math.pi)
            c.set_source_rgb(0.98, 0.95, 0.88)
            c.fill_preserve()
            c.set_source_rgb(*ink)
            c.set_line_width(0.09)
            c.stroke()
            c.move_to(ex, ey)
            for k in range(1, 90):
                t = k / 89
                a = -t * 3 * 2 * math.pi
                c.line_to(ex + er * 0.85 * t * math.cos(a), ey + er * 0.85 * t * math.sin(a))
            c.set_line_width(0.07)
            c.stroke()
        else:
            ex, ey, er = cx + R * 0.35, cy - R * (0.2 - 0.14 * w), R * 0.18
            c.save()
            c.translate(ex, ey)
            c.scale(1, 1 - 0.38 * m)
            c.arc(0, 0, er, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgb(0.98, 0.95, 0.88)
            c.fill_preserve()
            c.set_source_rgb(*ink)
            c.set_line_width(0.09)
            c.stroke()
            c.arc(ex + er * 0.15 * m, ey, er * (0.5 - 0.28 * m), 0, 2 * math.pi)
            c.fill()
    # the mouth: a kind smile's line, opening into a grin, then a split grin full of sharp teeth
    o = _ramp(m, 0.25, 0.6)          # how open
    width = 0.55 + 0.17 * m
    depth = 0.3 + 0.12 * m

    def lip(t, upper):
        x = cx + R * width * (2 * t - 1)
        y = cy + R * (0.22 + depth * math.sin(math.pi * t) ** 1.3)
        if upper:
            y -= R * 0.2 * o * math.sin(math.pi * t) ** 0.8
        return x, y

    def outline():
        c.move_to(*lip(0, True))
        for k in range(1, 41):
            c.line_to(*lip(k / 40, True))
        for k in range(40, -1, -1):
            c.line_to(*lip(k / 40, False))
        c.close_path()

    if o == 0:
        c.move_to(*lip(0, False))
        for k in range(1, 41):
            c.line_to(*lip(k / 40, False))
        c.set_source_rgb(*ink)
        c.set_line_width(R * 0.07)
        c.stroke()
    else:
        outline()
        c.set_source_rgb(0.2, 0.04, 0.03)
        c.fill()
        teeth = _ramp(m, 0.4, 1.0)
        if teeth > 0:
            c.save()
            outline()
            c.clip()
            n = 9
            c.set_source_rgb(0.98, 0.95, 0.88)
            for k in range(n):
                t0, t1 = (k + 0.08) / n, (k + 0.92) / n
                (x0, y0), (x1, y1) = lip(t0, True), lip(t1, True)
                xm, ym = lip((t0 + t1) / 2, False)
                tip = max(y0, y1) + (((ym + max(y0, y1)) / 2 + 0.1) - max(y0, y1)) * teeth
                c.move_to(x0, y0 - 0.2)
                c.line_to(x1, y1 - 0.2)
                c.line_to(xm, tip)
                c.close_path()
                c.fill()
            if teeth > 0.5:
                for k in range(n - 1):
                    t0, t1 = (k + 0.55) / n, (k + 1.45) / n
                    (x0, y0), (x1, y1) = lip(t0, False), lip(t1, False)
                    xm, ym = lip((t0 + t1) / 2, True)
                    c.move_to(x0, y0 + 0.2)
                    c.line_to(x1, y1 + 0.2)
                    c.line_to(xm, (y0 + y1) / 2 - (y0 + y1 - 2 * ym) * 0.18 * (teeth - 0.5) * 2)
                    c.close_path()
                    c.fill()
            c.restore()
        outline()
        c.set_source_rgb(*ink)
        c.set_line_width(0.12)
        c.stroke()
    # dimples curling up at the corners (mirrored)
    for sx in (-1, 1):
        c.save()
        c.translate(cx, cy)
        c.scale(sx, 1)
        x, y = R * width, R * 0.22
        c.move_to(x - R * 0.02, y + R * 0.02)
        c.curve_to(x + R * 0.1, y - R * 0.02, x + R * 0.12, y - R * 0.12, x + R * 0.05, y - R * 0.2)
        c.restore()
        c.set_source_rgb(*ink)
        c.set_line_width(0.1)
        c.stroke()


# the aggression score: the sum of these knobs' values (0..1 each); the smiley's stage from it
EMBLEM_SCORE = ("CUTOFF", "RES", "ENV_MOD", "OVERDRIVE", "DIST")
EMBLEM_LO, EMBLEM_HI = 0.6, 4.0       # kind under LO, mad at ~3.3, the brain blown over HI
PREVIEW_SCORE = 1.5                   # set from the defaults by main()
FORCE_STAGE = None                    # main() draws every stage's print with it


def emblem_edges():
    """The score's edges between the stages (EMBLEM_STAGES - 1 of them)."""
    n = EMBLEM_STAGES
    return [EMBLEM_LO + (EMBLEM_HI - EMBLEM_LO) * (k + 0.5) / (n - 1) for k in range(n - 1)]


def emblem_stage(score):
    return sum(score > e for e in emblem_edges())


def draw_print(c):
    """The panel's colour (metal_mask() derives the bare-metal mask from it)."""
    ink = INK
    c.set_source_rgb(*EAR)
    c.paint()
    c.rectangle(X0, 0, X1 - X0, H)
    c.set_source_rgb(*LEMON)
    c.fill()
    c.rectangle(X0, 0, X1 - X0, BAND)
    c.set_source_rgb(*BAND_BLACK)
    c.fill()
    wood(c, 0, X0)
    wood(c, X1, X0)
    wood_band(c)
    # the name plate: the title engraved (round letters), the thread, the subtitle, the maker
    label(c, "MONSTER", X0 + 6.2, BAND / 2, 2.6, PLATE_INK, align=0, weight=cairo.FONT_WEIGHT_BOLD, track=0.35)
    face(c, 2.6, cairo.FONT_WEIGHT_BOLD)
    wm = sum(c.text_extents(ch).x_advance for ch in "MONSTER ") + 0.35 * 8
    label(c, "LEMON", X0 + 6.2 + wm, BAND / 2, 2.6, (1.0, 0.55, 0.35), align=0, weight=cairo.FONT_WEIGHT_BOLD, track=0.35)
    wl = sum(c.text_extents(ch).x_advance for ch in "LEMON") + 0.35 * 4
    sub = "ACID BASS LINE"
    face(c, 1.35, cairo.FONT_WEIGHT_NORMAL)
    ws = sum(c.text_extents(ch).x_advance for ch in sub) + 0.14 * (len(sub) - 1)
    xs = X1 - 20
    label(c, sub, xs, BAND / 2, 1.35, (0.85, 0.78, 0.66), align=1, weight=cairo.FONT_WEIGHT_NORMAL, track=0.14)
    label(c, "by MindB", X1 - 6, BAND / 2, 1.3, (0.85, 0.78, 0.66), align=1, weight=cairo.FONT_WEIGHT_NORMAL)
    wave(c, X0 + 6.2 + wm + wl + 3, xs - ws - 3, BAND / 2)
    # bays: a header strip with the title in lemon
    for title, x, w in art.SECTIONS:
        y0 = art.TOP + 0.6
        rounded(c, x + 0.5, y0, w - 1.0, 2.6, 0.6)
        c.set_source_rgb(*HEAD)
        c.fill()
        label(c, title, x + w / 2, y0 + 1.3, 1.5, HEAD_TEXT, track=0.25, weight=cairo.FONT_WEIGHT_BOLD)
    # names under the knobs (the LED rings are their scales)
    for key, (x, y, d, name) in art.KNOBS.items():
        if name:
            label(c, name, x + d / 2, y + d + 1.1, 1.2, ink, track=0.07, weight=cairo.FONT_WEIGHT_BOLD)
    for key, (x, y, w, h, name, items) in art.SWITCHES.items():
        label(c, name, x + w / 2, y - 1.15, 1.2, ink, track=0.07, weight=cairo.FONT_WEIGHT_BOLD)
    draw_switch_legends(c, ink)
    for key, (x, y, w, h, name, *_rest) in art.TAPS.items():
        label(c, name, x + w / 2, y - 1.15, 1.2, ink, track=0.07, weight=cairo.FONT_WEIGHT_BOLD)
    # the distortion's band titles and dividers, the crossovers' row
    for (b, title), bx in zip(art.BANDS, art.BAND_X):
        label(c, title, bx + 6.5, 10.6, 1.1, (0.45, 0.42, 0.38), track=0.1, weight=cairo.FONT_WEIGHT_BOLD)
        if bx > art.BAND_X[0]:
            c.move_to(bx, 10)
            c.line_to(bx, 40.5)
            c.set_source_rgba(0, 0, 0, 0.25)
            c.set_line_width(0.12)
            c.stroke()
    edge = art.BAND_X[3] + 13
    c.move_to(edge, 10)
    c.line_to(edge, 50)
    c.set_source_rgba(0, 0, 0, 0.35)
    c.set_line_width(0.12)
    c.stroke()
    label(c, "X-OVER", art.BAND_X[0] + 4.2, 45, 1.1, ink, track=0.07, weight=cairo.FONT_WEIGHT_BOLD)
    tx, ty = art.BAND_X[0] + 8.3, 45
    c.move_to(tx - 0.3, ty - 0.45)
    c.line_to(tx + 0.4, ty)
    c.line_to(tx - 0.3, ty + 0.45)
    c.close_path()
    c.set_source_rgb(*ink)
    c.fill()
    emblem(c)


def metal_mask():
    """White where the colour image is the bare anodised face or band: the print compared with a
    copy without its inks."""
    s, c = surface()
    draw_print(c)
    s.flush()
    bare, cb = surface()
    cb.set_source_rgb(*EAR)
    cb.paint()
    cb.rectangle(X0, 0, X1 - X0, H)
    cb.set_source_rgb(*LEMON)
    cb.fill()
    cb.rectangle(X0, 0, X1 - X0, BAND)
    cb.set_source_rgb(*BAND_BLACK)
    cb.fill()
    bare.flush()
    import numpy as np
    a = np.ndarray((H * PRINT, W * PRINT, 4), np.uint8, s.get_data()).astype(np.int16)
    b = np.ndarray((H * PRINT, W * PRINT, 4), np.uint8, bare.get_data()).astype(np.int16)
    diff = np.abs(a[..., :3] - b[..., :3]).max(-1)
    # v15: bare metal = the name plate and the ears (the graphite face is paint)
    metal = np.zeros(diff.shape, bool)
    metal[:int(BAND * PRINT), :] = True
    metal[:, :int(X0 * PRINT)] = True
    metal[:, int(X1 * PRINT):] = True
    mask = np.clip(255 - diff * 6, 0, 255) * metal * 0   # v16: no bare metal (ivory paint, wood)
    return s, mask.astype(np.uint8)


# ---------------------------------------------------------------- the caps

PAD = (0.07, 0.07, 0.075)       # v15: KickForge's silicone pads
PAD_LABEL = (0.8, 0.8, 0.78)
LIT = (1.0, 0.58, 0.4)          # a selected pad's legend, lit from beneath (v16: a warm coral)


TOGGLE_ANGLE = 42.0       # v17: a bat toggle's lever, degrees from upright (up / centre / down)
ROTARY_ANGLES = (-135.0, -45.0, 45.0, 135.0)    # the rotary selector's positions (clockwise from 12 o'clock)
ROTARY_D = 6.4


def switch_geom(key):
    """v17 (the user: metal selectors as on the TD-3-MO): a bat toggle (2 or 3 positions) or a rotary
    selector; its pivot, each state's lever angle (toggles: + = up) and label place (x, y, align)."""
    x, y, w, h, _, items = art.SWITCHES[key]
    n = len(items)
    if key in art.ROTARY:
        px, py = x + w / 2, y + h / 2
        labels = []
        for a in ROTARY_ANGLES:
            r = math.radians(a)
            dx, dy = math.sin(r), -math.cos(r)
            labels.append((px + 3.35 * (1 if dx > 0 else -1), py + 3.7 * dy + (-1.35 if dy < 0 else 1.35), 0.5))
        return {"kind": "rotary", "pivot": [px, py], "d": ROTARY_D, "angles": list(ROTARY_ANGLES), "labels": labels}
    if n == 2:
        px, py = x + w / 2, y + h / 2
        return {"kind": "toggle", "pivot": [px, py], "angles": [TOGGLE_ANGLE, -TOGGLE_ANGLE],
                "labels": [(px, y + 0.8, 0.5), (px, y + h - 0.8, 0.5)]}
    px, py = x + 3.6, y + h / 2     # v17g: the wider base leaves the middle label room
    return {"kind": "toggle", "pivot": [px, py], "angles": [TOGGLE_ANGLE, 0.0, -TOGGLE_ANGLE],
            "labels": [(px, y + 0.8, 0.5), (px + 3.4, py, 0.0), (px, y + h - 0.8, 0.5)]}


def draw_switch_legends(c, ink):
    """v17: each state's name printed on the panel by its lever position; the rotary's ticks."""
    for key, sw in art.SWITCHES.items():
        g = switch_geom(key)
        for (lx, ly, al), name in zip(g["labels"], sw[5]):
            label(c, name, lx, ly, 1.2, ink, align=al, track=0.07, weight=cairo.FONT_WEIGHT_BOLD)   # v17d: as the knobs' names
        px, py = g["pivot"]
        c.new_path()
        if g["kind"] == "rotary":
            for a in g["angles"]:
                r = math.radians(a)
                dx, dy = math.sin(r), -math.cos(r)
                c.move_to(px + dx * (g["d"] / 2 + 0.25), py + dy * (g["d"] / 2 + 0.25))
                c.line_to(px + dx * (g["d"] / 2 + 0.85), py + dy * (g["d"] / 2 + 0.85))
            c.set_source_rgb(*ink)
            c.set_line_width(0.22)
            c.stroke()
        # (v17d: no printed ring round the washer: it looked like a sticker)


def switch_caps(key):
    """(x, y, w, h) of each pad of switch key, top to bottom."""
    x, y, w, h, _, items = art.SWITCHES[key]
    n, m, gap = len(items), 0.6, 0.45
    ch = (h - 2 * m - (n - 1) * gap) / n
    return [(x + m, y + m + k * (ch + gap), w - 2 * m, ch) for k in range(n)]


def tap_cap(key):
    x, y, w, h = art.TAPS[key][:4]
    return (x + 0.6, y + 0.6, w - 1.2, h - 1.2)


def draw_caps(c, lit):
    """The pads' legends: lit (the selected pad's, lemon) or not."""
    c.set_source_rgb(*PAD)
    c.paint()
    for key, (x, y, w, h, _, top, bot) in art.TAPS.items():
        cx, cy, cw, chh = tap_cap(key)
        label(c, "TAP", cx + cw / 2, cy + chh * 0.74, 1.7, top, track=0.15, weight=cairo.FONT_WEIGHT_BOLD)


# ---------------------------------------------------------------- the layout

def defaults():
    spec = importlib.util.spec_from_file_location("acid_build_device", HERE.parent / "build_device.py")
    bd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bd)
    knobs = {p[0]: (p[6] - p[4]) / (p[5] - p[4]) for p in bd.PARAMS + bd.POST_PARAMS}
    switches = {sw[0]: sw[4] for sw in bd.SWITCHES + bd.POST_SWITCHES}
    return knobs, switches


def main():
    global PREVIEW_SCORE, FORCE_STAGE
    OUT.mkdir(parents=True, exist_ok=True)
    knobs, switches = defaults()
    PREVIEW_SCORE = sum(knobs[k] for k in EMBLEM_SCORE)
    for j in range(EMBLEM_STAGES):          # v16c: one print per smiley stage (the cells' renders)
        FORCE_STAGE = j
        surface_j, _ = metal_mask()
        surface_j.write_to_png(str(OUT / f"print_e{j}.png"))
    FORCE_STAGE = None
    s, mask = metal_mask()
    s.write_to_png(str(OUT / "print.png"))
    from PIL import Image
    Image.fromarray(mask, "L").save(OUT / "metal.png")
    for lit, name in ((False, "caps.png"), (True, "caps_on.png")):
        cs, cc = surface()
        draw_caps(cc, lit)
        cs.write_to_png(str(OUT / name))
    lay = {
        "W": W, "H": H, "travel": art.TRAVEL, "pointers": art.POINTERS, "band": BAND, "cheek": art.CHEEK,
        "knobs": {k: [x, y, d] for k, (x, y, d, _) in art.KNOBS.items()},
        "switches": {k: {"frame": list(sw[:4]), "states": len(sw[5]), **switch_geom(k)} for k, sw in art.SWITCHES.items()},
        "taps": {k: {"frame": list(t[:4]), "cap": tap_cap(k), "colour": list(t[5]), "led": list(art.tap_led_cell(k))}
                 for k, t in art.TAPS.items()},
        "types": {k: list(v) for k, v in art.TYPES.items()},
        "screws": [[X0 + 2.4, BAND / 2], [X1 - 2.4, BAND / 2]] + [[ex, y] for ex in (art.CHEEK / 2, W - art.CHEEK / 2) for y in (3, H - 3)],
        "power_led": [X0 + 4.2, BAND / 2],
        "sections": [[x, art.TOP, w, H - 1.5 - art.TOP] for _, x, w in art.SECTIONS],
        "preview": {"knobs": knobs, "switches": switches},
        "emblem": {"cell": list(EMBLEM_CELL),
                   "stages": EMBLEM_STAGES, "score": list(EMBLEM_SCORE), "edges": emblem_edges(),
                   "default": emblem_stage(PREVIEW_SCORE)},
    }
    (OUT / "layout.json").write_text(json.dumps(lay, indent=1))
    print("print, metal, caps, layout written to", OUT)


if __name__ == "__main__":
    main()
