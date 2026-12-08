"""Renders the voice offline: an acid line (16ths at 130 BPM, accents, slides) or given notes.
usage: python3 -I tests/render.py OUT.wav [--set port=value ...]"""
import subprocess, sys
from pathlib import Path
BIN = Path(__file__).resolve().parents[1] / "build/build/acid_voice/acid_voice"
STEP = 60 / 130 / 4
# (key, accent, slide-into-next)
LINE = [(36,0,0),(36,1,0),(48,0,1),(36,0,0),(39,0,0),(36,1,0),(46,0,1),(48,0,0),
        (36,0,0),(43,1,0),(36,0,0),(36,0,1),(51,1,0),(36,0,0),(41,0,1),(39,1,0)]
def notes(bars=2):
    out = []
    for b in range(bars):
        for i, (k, a, s) in enumerate(LINE):
            t = (b * 16 + i) * STEP
            dur = STEP * (1.1 if s else 0.5)
            out += ["--note", f"{t:.5f}:{k}:{1.0 if a else 0.35}:{dur:.5f}"]
    return out
def render(out, sets=(), extra=(), seconds=None, bars=2):
    args = [str(BIN), "--seconds", str(seconds or bars * 16 * STEP + 0.5)]
    for s in sets:
        args += ["--set", s]
    subprocess.run(args + (list(extra) if extra else notes(bars)) + [str(out)], check=True, capture_output=True)
if __name__ == "__main__":
    sets = [a.split("=",1) and a for a in sys.argv[2:]]
    render(sys.argv[1], [s for s in sys.argv[2:]])
