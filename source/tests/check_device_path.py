"""v12: the device's two-core path against the bench's single voice. The device voice core (its 4x
stream on os01 / os23, the accent's gain on acc_g) is run on the harness; the post core's chain with
the distortion off (the accent's gain ramped across each frame, the ceiling, the decimator) is redone
here in numpy and compared with the bench's output. Exits 1 above -60 dB.
usage: python3 -I tests/check_device_path.py"""
import os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import wavio, render, build_voice
os.chdir(os.path.dirname(HERE))
DEV = "build/build/dev_voice/dev_voice"
worst = -999
for sets in (["acc_vol=0.8"], ["muffler=2", "acc_vol=1", "sweep_speed=2"], ["filter_fm=0.6", "accent_lock=1"]):
    args = [DEV, "--seconds", str(2 * 16 * render.STEP + 0.5)]
    for s in sets:
        args += ["--set", s]
    subprocess.run(args + render.notes(2) + ["build/dv.wav"], check=True, capture_output=True)
    x, _ = wavio.read("build/dv.wav")
    os4 = x[:, :4].astype(np.float64)
    ag = x[:, 4].astype(np.float64)
    agp = np.concatenate([[1.0], ag[:-1]])
    ramp = np.stack([agp + (ag - agp) * (k + 1) / 4 for k in range(4)], 1)
    y = (os4 * ramp).reshape(-1)
    cr = np.abs(y) / 0.9
    y = y / np.exp(0.125 * np.log(1 + cr ** 8))
    h = np.array(build_voice.fir())
    yp = np.concatenate([np.zeros(128), y])
    out = np.array([np.dot(h, yp[4 * n + 4:4 * n + 132]) for n in range(len(ag))])
    out = np.concatenate([np.zeros(64), out])[:len(out)]   # v13c: the limiter's look-ahead (always on the path)
    render.render("build/bv.wav", ["limiter=0"] + sets)   # v13c: the emulation has no limiter
    b, _ = wavio.read("build/bv.wav")
    b = b[:, 0].astype(np.float64)
    e = 20 * np.log10(np.sqrt(np.mean((out - b) ** 2)) / np.sqrt(np.mean(b ** 2)))
    worst = max(worst, e)
    print(f"{' '.join(sets):45s} device path vs bench {e:6.1f} dB")
print("OK" if worst < -60 else "FAIL")
sys.exit(0 if worst < -60 else 1)
