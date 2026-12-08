"""Expands nitro/acid_voice.nitro.in into build/acid_voice.nitro: the @INCLUDE path@ lines
(relative to the including file), the decimator's taps (@FIR@), and the Grid includes' `mono`
members made plain (one instance here).

usage: python3 -I build_voice.py [OUT]
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "nitro" / "acid_voice.nitro.in"
TAPS, BETA = 128, 8.6


def bessel_i0(x):
    s, t, k = 1.0, 1.0, 1
    while t > 1e-12 * s:
        t *= (x / (2 * k)) ** 2
        s += t
        k += 1
    return s


def fir():
    """A Kaiser-windowed sinc low-pass at the host's Nyquist (1/8 of the 4x rate), unity DC gain."""
    fc = 0.125
    c = (TAPS - 1) / 2
    h = []
    for n in range(TAPS):
        t = n - c
        s = 2 * fc if t == 0 else math.sin(2 * math.pi * fc * t) / (math.pi * t)
        w = bessel_i0(BETA * math.sqrt(1 - (t / c) ** 2)) / bessel_i0(BETA)
        h.append(s * w)
    k = sum(h)
    return [x / k for x in h]


def expand(path: Path) -> str:
    out = []
    for line in path.read_text().splitlines():
        m = re.fullmatch(r"\s*@INCLUDE (.+)@\s*", line)
        if m:
            out.append(expand((path.parent / m.group(1)).resolve()))
        else:
            out.append(line)
    return "\n".join(out)


def sections(text: str, mode: str) -> str:
    """Keeps the lines between //@BENCH and the next marker only for the bench (one component, the
    post section inside), those after //@DEVICE only for the device (the voice core alone)."""
    out, keep = [], True
    for line in text.splitlines():
        tag = line.strip()
        if tag in ("//@BENCH", "//@DEVICE", "//@END"):
            keep = tag == "//@END" or tag == ("//@BENCH" if mode == "bench" else "//@DEVICE")
            continue
        if keep:
            out.append(line)
    return "\n".join(out)


def build(out: Path, mode: str = "bench", src: Path | None = None) -> Path:
    """mode 'bench': the voice with the post section (the offline harness); 'device': the voice core."""
    text = sections(expand(src or SRC), mode)
    text = re.sub(r"^(\s*)mono ", r"\1", text, flags=re.M)
    text = text.replace("@FIR@", ", ".join(f"{x:.9f}" for x in fir()))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n")
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "build" / "acid_voice.nitro"))
