"""v13: no clicks when a knob jumps mid-note (the user: the controls clicked). A held note, one control
stepped at 0.5 s; the click = the 2nd difference's peak around the step, against its peak in the same
note before and after it (a brighter sound after is no click). Exits 1 if any step makes a click (ratio > 1.5).
usage: python3 -I tests/check_clicks.py"""
import os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wavio, render
os.chdir(os.path.dirname(HERE))
SR = 48000
BASE = ["--set", "vel_amp=0", "--set", "env_mod=0", "--set", "decay=1", "--set", "res=0.3", "--note", "0.05:36:0.5:0.9"]
STEPS = [("dist mix on", ["--set", "drv_lo=0.8", "--set", "drv_hi=0.8"], "dist=1"),
         ("dist mix off", ["--set", "dist=1", "--set", "drv_lo=0.8"], "dist=0"),
         ("cutoff", [], "cutoff=0.9"),
         ("resonance", [], "res=1"),
         ("overdrive", [], "overdrive=1"),
         ("band drive", ["--set", "dist=1"], "drv_lm=1"),
         ("band level", ["--set", "dist=1"], "lvl_lo=0"),
         ("crossover", ["--set", "dist=1", "--set", "drv_lm=1"], "xo_2=0"),
         ("volume", [], "volume=-24"),
         ("sub", [], "sub=1"),
         ("bass", [], "bass=1"),
         ("tone", ["--set", "dist=1", "--set", "drv_hm=1"], "dist_tone=1")]
bad = []
for name, sets, step in STEPS:
    out = "build/click.wav"
    subprocess.run([str(render.BIN), "--seconds", "1.0"] + BASE + sets + ["--at", f"0.5:{step}", out], check=True, capture_output=True)
    x, _ = wavio.read(out)
    m = x[:, 0].astype(float)
    d2 = np.abs(np.diff(m, 2))
    before = max(d2[int(0.3 * SR):int(0.48 * SR)].max(), d2[int(0.6 * SR):int(0.9 * SR)].max())
    at = d2[int(0.495 * SR):int(0.53 * SR)].max()
    r = at / (before + 1e-12)
    print(f"{'ok  ' if r < 1.5 else 'FAIL'} {name:14s} click ratio {r:.2f}")
    if r >= 1.5:
        bad.append(name)
print("ALL OK" if not bad else f"FAILED: {bad}")
sys.exit(1 if bad else 0)
