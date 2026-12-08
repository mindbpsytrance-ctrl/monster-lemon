"""Every control of Acid Citron, end to end on the offline bench: each knob and switch must change
the sound the way its name says. Exits 1 on any failure.
usage: python3 -I tests/check_all.py"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import wavio  # noqa: E402
from render import render, STEP  # noqa: E402

SR = 48000
FAIL = []
_n = [0]


def run(sets=(), notes=None, seconds=None):
    _n[0] += 1
    path = f"build/chk_{os.getpid()}_{_n[0]}_{abs(hash((tuple(sets), tuple(notes or ())))) % 10**8}.wav"
    # v7: the older checks play soft notes (velocity 0.1): measured without the velocity's level
    # (vel_amp 0) unless a check sets it
    sets = list(sets) if any(a.startswith("vel_amp=") for a in sets) else ["vel_amp=0"] + list(sets)
    render(path, list(sets), notes, seconds=seconds)
    x, _ = wavio.read(path)
    os.unlink(path)
    m = x[:, 0].astype(float)
    assert not np.isnan(m).any(), sets
    return m


def seg(m, t, d=0.04):
    return m[int(t * SR):int((t + d) * SR)]


def rms(a):
    return float(np.sqrt(np.mean(a * a)) + 1e-12)


def centroid(a):
    X = np.abs(np.fft.rfft(a * np.hanning(len(a))))
    f = np.fft.rfftfreq(len(a), 1 / SR)
    return float((X * f).sum() / (X.sum() + 1e-12))


def pitch(a):
    a = a - a.mean()
    c = np.correlate(a, a, "full")[len(a) - 1:]
    lo, hi = int(SR / 1000), int(SR / 30)
    p = lo + int(np.argmax(c[lo:hi]))
    return 69 + 12 * np.log2(SR / p / 440)


def check(name, ok, detail):
    print(f"{'ok  ' if ok else 'FAIL'} {name:28s} {detail}")
    if not ok:
        FAIL.append(name)


def note(t, key=36, vel=0.1, dur=0.5):   # 0.1: a normal note (accent = velocity squared)
    return ["--note", f"{t:.4f}:{key}:{vel}:{dur:.4f}"]


ONE = note(0.05, dur=1.2)          # one long normal note
ACC = note(0.05, vel=1.0, dur=1.2)  # one long accented note


def test_cutoff():
    c = [centroid(seg(run([f"cutoff={v}", "env_mod=0"], ONE, 1.4), 0.6, 0.1)) for v in (0.0, 0.25, 0.5, 0.75, 1.0)]
    lo = rms(seg(run(["cutoff=0"], ONE, 1.4), 0.3, 0.3)) / rms(seg(run(["cutoff=0.5"], ONE, 1.4), 0.3, 0.3))
    check("cutoff at 0 still heard", lo > 0.25, f"{20 * np.log10(lo):.1f} dB against 50 %")
    check("cutoff rises", all(b > a * 1.3 for a, b in zip(c, c[1:])), " ".join(f"{x:.0f}" for x in c))


def test_res():
    def peak(v):
        a = seg(run([f"res={v}", "env_mod=0", "cutoff=0.6"], ONE, 1.4), 0.6, 0.2)
        X = np.abs(np.fft.rfft(a * np.hanning(len(a)))) ** 2
        f = np.fft.rfftfreq(len(a), 1 / SR)
        fc = 200 * np.exp(0.6 * 3.2188758)
        return float(X[(f > 0.7 * fc) & (f < 1.4 * fc)].sum() / X.sum() * 100)   # % of the energy around the cutoff
    p = [peak(v) for v in (0.0, 0.5, 1.0)]
    check("resonance peaks", p[0] < p[1] < p[2], " ".join(f"{x:.0f}" for x in p))


def test_env_mod():
    def sweep(v):
        m = run([f"env_mod={v}"], ONE, 1.4)
        return centroid(seg(m, 0.06)) / centroid(seg(m, 1.0))
    s = [sweep(v) for v in (0.0, 0.5, 1.0)]
    check("env mod sweeps", s[0] < 1.25 and s[1] > 1.5 and s[2] > s[1], " ".join(f"{x:.2f}" for x in s))


def test_decay():
    def tail(v):
        m = run([f"decay={v}"], note(0.05, dur=2.0), 2.2)
        return rms(seg(m, 0.5, 0.1)) / rms(seg(m, 0.06, 0.02))
    t = [tail(v) for v in (0.0, 0.25, 0.5, 0.75, 1.0)]
    check("decay lengthens / sustains", t[0] < 1e-3 and t[0] < t[1] < t[2] < t[3] < t[4] and t[4] > 0.5,
          " ".join(f"{x:.3g}" for x in t))


def test_accent():
    c = [centroid(seg(run([f"accent={v}", "env_mod=0"], ACC, 1.4), 0.08)) for v in (0.0, 0.5, 1.0)]
    check("accent sweeps the filter", c[0] * 1.2 < c[1] < c[2], " ".join(f"{x:.0f}" for x in c))
    early = [centroid(seg(run([f"acc_attack={v}", "env_mod=0", "res=0.3", "sweep_speed=0"], ACC, 1.4), 0.06, 0.02)) for v in (0.0, 0.5, 1.0)]
    check("accent attack slows the swell", early[0] > early[1] > early[2], " ".join(f"{x:.0f}" for x in early))


def test_overdrive():
    def harm(od):   # harmonics 6..16 against the fundamental, a held note: the distortion
        m = run([f"overdrive={od}", "env_mod=0", "decay=1", "res=0"], note(0.05, dur=1.5), 1.6)
        a = seg(m, 0.5, 1.0)
        X = np.abs(np.fft.rfft(a * np.hanning(len(a))))
        f0 = 440 * 2 ** ((36 - 69) / 12)
        h = [X[int(round(n * f0)) - 2:int(round(n * f0)) + 3].max() for n in range(1, 17)]
        return rms(a), 20 * np.log10(np.mean(h[5:]) / h[0])
    r = [harm(v) for v in (0.0, 0.5, 1.0)]
    check("overdrive 0 plays", r[0][0] > 0.05, f"{r[0][0]:.3f}")
    # v8: a tube stage (the user: the clipper destroyed the sound): mild at half, saturating at full
    check("overdrive louder, saturates", r[0][0] < r[1][0] < r[2][0] < 4 * r[0][0] and r[0][1] + 8 < r[2][1],
          " ".join(f"{a:.3f}/{h:.0f}dB" for a, h in r))


def test_meg_decays():
    def late(sets, notes):
        m = run(sets, notes, 1.4)
        return centroid(seg(m, 0.35, 0.1))
    n = [late([f"norm_decay={v}", "env_mod=0.8"], ONE) for v in (0.0, 0.5, 1.0)]
    check("normal decay", n[0] < n[1] < n[2], " ".join(f"{x:.0f}" for x in n))
    a = [late([f"acc_decay={v}", "env_mod=0.8"], ACC) for v in (0.0, 0.5, 1.0)]
    check("accent decay", a[0] < a[1] < a[2], " ".join(f"{x:.0f}" for x in a))
    a0, a1 = late(["acc_decay=0", "env_mod=0.8"], ONE), late(["acc_decay=1", "env_mod=0.8"], ONE)
    same = abs(a0 - a1) / a0 < 0.08   # (a soft note: velocity 0.1, accent 0.01: 100^0.01 = 5 % of the time)
    check("accent decay leaves normal notes", same, f"{a0:.0f} vs {a1:.0f}")


def test_soft_attack():
    def rise(sets, notes):
        m = np.abs(run(sets, notes, 0.5))
        env = np.convolve(m, np.ones(48) / 48, "same")
        start = int(0.05 * SR)
        top = env[start:start + int(0.1 * SR)].max()
        return (np.argmax(env[start:] > 0.7 * top)) / SR * 1000
    # a high note: the level within its first periods, not the waveform's shape (a 65 Hz period is 15 ms)
    r = [rise([f"soft_attack={v}", "res=0"], note(0.05, 72, dur=0.4)) for v in (0.0, 0.5, 1.0)]
    check("soft attack slows", r[0] < r[1] < r[2] and r[2] > 10, " ".join(f"{x:.1f}ms" for x in r))
    ra = rise(["soft_attack=1", "accent=0", "res=0"], note(0.05, 72, vel=1.0, dur=0.4))   # the VEG alone (no accent swell)
    check("accented attack stays fast", ra < 5, f"{ra:.1f}ms")


def test_slide_tune():
    def mid(v):
        m = run([f"slide={v}", "cutoff=1", "env_mod=0", "res=0", "decay=1"],
                note(0.05, 36, dur=0.6) + note(0.4, 48, dur=0.5), 1.0)
        return pitch(seg(m, 0.44, 0.1))
    s = [mid(v) for v in (0.0, 0.2545, 1.0)]
    check("slide: 20 ms .. 1.5 s", s[0] > 47.5 and s[1] > 45 and s[2] < 39, " ".join(f"{x:.1f}" for x in s))
    p = [pitch(seg(run([f"tune={v}", "cutoff=1", "env_mod=0", "res=0", "decay=1"], note(0.05, 48, dur=0.6), 0.7), 0.3, 0.08))
         for v in (-12, 0, 7)]
    check("tuning", abs(p[0] - 36) < 0.3 and abs(p[1] - 48) < 0.3 and abs(p[2] - 55) < 0.3, " ".join(f"{x:.2f}" for x in p))
    m = run(["cutoff=1", "env_mod=0", "res=0", "decay=1"], note(0.05, 48, dur=0.6) + ["--bend", "0.2:2"], 0.7)
    check("pitch bend", abs(pitch(seg(m, 0.4, 0.08)) - 50) < 0.3, f"{pitch(seg(m, 0.4, 0.08)):.2f}")


def test_tracking():
    def ratio(v):
        hi = centroid(seg(run([f"tracking={v}", "env_mod=0", "cutoff=0.3"], note(0.05, 60, dur=1.2), 1.4), 0.6, 0.1))
        lo = centroid(seg(run([f"tracking={v}", "env_mod=0", "cutoff=0.3"], note(0.05, 36, dur=1.2), 1.4), 0.6, 0.1))
        return hi / lo
    r = [ratio(v) for v in (0.0, 1.0)]
    check("filter tracking", r[1] > r[0] * 1.5, " ".join(f"{x:.2f}" for x in r))


def test_filter_fm():
    a = seg(run(["filter_fm=0"], ONE, 1.4), 0.2, 0.2)
    b = seg(run(["filter_fm=1"], ONE, 1.4), 0.2, 0.2)
    d = rms(a - b) / rms(a)
    check("filter fm changes the sound", d > 0.25, f"{d:.2f}")


def test_levels():
    def lvl(sets, vel):
        return rms(seg(run(sets, note(0.05, vel=vel, dur=0.4), 0.5), 0.06, 0.05))
    # v11: the accent's loudness is Acc Volume's (Accent: its filter sweep)
    r = [lvl([f"acc_vol={v}"], 1.0) / lvl([f"acc_vol={v}"], 0.2) for v in (0.0, 0.6, 1.0)]
    check("accent lifts accented notes", r[0] < 1.3 and r[1] > 2.2 and r[2] > 3.0, " ".join(f"{20 * np.log10(x):.1f}dB" for x in r))
    v0, v1 = lvl(["volume=0"], 0.6), lvl(["volume=-12"], 0.6)
    check("volume", abs(20 * np.log10(v1 / v0) + 12) < 0.2, f"{20 * np.log10(v1 / v0):.2f} dB")


def test_velocity_accent():
    def strength(vel, sets=()):
        m = run(list(sets) + ["env_mod=0"], note(0.05, vel=vel, dur=0.4), 0.5)
        return centroid(seg(m, 0.07)), rms(seg(m, 0.07, 0.03))
    vs = (0.2, 0.4, 0.6, 0.8, 1.0)
    s = [strength(v) for v in vs]
    mono = all(b[0] > a[0] and b[1] > a[1] for a, b in zip(s, s[1:]))
    check("velocity sets accent intensity", mono and s[-1][1] > 2.5 * s[0][1],
          " ".join(f"{v}:{c:.0f}Hz/{r:.3f}" for v, (c, r) in zip(vs, s)))
    lock = strength(0.3, ["accent_lock=1"])[0]
    check("accent in: always", abs(lock - s[-1][0]) / s[-1][0] < 0.05, f"{lock:.0f} vs {s[-1][0]:.0f}")


def test_switches():
    line = None
    base = run([])
    for port, states in (("wave", 2), ("sweep_speed", 3), ("hi_res", 2), ("muffler", 3), ("accent_lock", 2)):
        outs = [run([f"{port}={s}", "res=0.9", "overdrive=0.5"]) for s in range(states)]
        diffs = [rms(outs[i] - outs[j]) / rms(outs[i]) for i in range(states) for j in range(i + 1, states)]
        check(f"switch {port}", min(diffs) > 0.05, " ".join(f"{d:.2f}" for d in diffs))
    def ring(sw):   # the energy around the cutoff, against the whole: the self-oscillation
        a = seg(run([f"hi_res={sw}", "res=1", "env_mod=0", "cutoff=0.6"], ONE, 1.4), 0.5, 0.3)
        X = np.abs(np.fft.rfft(a * np.hanning(len(a)))) ** 2
        f = np.fft.rfftfreq(len(a), 1 / SR)
        fc = 200 * np.exp(0.6 * 3.2188758)
        return float(X[(f > 0.7 * fc) & (f < 1.4 * fc)].sum() / X.sum())
    rn, rh = ring(0), ring(1)
    check("hi res rings more", rh > rn * 1.05, f"{rn:.2f} -> {rh:.2f}")



def test_vel_amp():
    # v7: the level follows the velocity (accent off: the VCA alone)
    def lvl(va, vel):
        return rms(seg(run([f"vel_amp={va}", "accent=0", "acc_vol=0", "env_mod=0"], note(0.05, vel=vel, dur=0.4), 0.5), 0.06, 0.1))
    d = [20 * np.log10(lvl(va, 0.35) / lvl(va, 1.0)) for va in (0.0, 0.5, 1.0)]
    check("velocity sets the level", abs(d[0]) < 1.5 and d[1] < d[0] - 3 and d[2] < d[1] - 3,
          " ".join(f"{x:+.1f}dB" for x in d))


def spec(a):
    X = np.abs(np.fft.rfft(a * np.hanning(len(a)))) ** 2
    return X, np.fft.rfftfreq(len(a), 1 / SR)


def test_mods():
    # v11: the other models' / mods' controls
    f0 = 440 * 2 ** ((36 - 69) / 12)
    def band(sets, lo, hi, t0=0.3, t1=0.5):
        a = seg(run(["env_mod=0", "decay=1", "res=0"] + sets, note(0.05, dur=1.0), 1.1), t0, t1)
        X, f = spec(a)
        return X[(f > lo) & (f < hi)].sum() / X.sum()
    s1 = [band([f"sub={v}"], 0.4 * f0, 0.6 * f0) for v in (0.0, 1.0)]
    s2 = band(["sub=1", "sub_oct=1"], 0.2 * f0, 0.3 * f0)
    check("sub osc -1 / -2 octaves", s1[0] < 1e-4 and s1[1] > 0.05 and s2 > 0.01,
          f"{s1[0]:.1e} {s1[1]:.2f} {s2:.2f}")
    sq = seg(run(["wave=1", "cutoff=1", "env_mod=0", "res=0", "overdrive=0", "bass=1", "decay=1"],
                 ["--note", "0.05:33:0.3:1.0"], 1.2), 0.3, 0.5)
    X, f = spec(sq)
    hm = [10 * np.log10(X[(f > k * 55 - 5) & (f < k * 55 + 5)].max()) for k in (1, 2, 3, 4, 5)]
    # v14: the 303's square (Open303's): 47 % duty, so the 2nd harmonic about 20 dB down, not absent
    check("square: the 303's (47 %)", abs(hm[2] - hm[0] + 9.5) < 3 and -24 < hm[1] - hm[0] < -14,
          " ".join(f"{h - hm[0]:+.0f}" for h in hm))
    def lift(sets):
        lv = lambda vel: rms(seg(run(sets + ["env_mod=0"], note(0.05, vel=vel, dur=0.4), 0.5), 0.07, 0.05))
        return 20 * np.log10(lv(1.0) / lv(0.2))
    # (0 .. 50 %: higher, the loudest accents meet the output ceiling, which brightens them)
    l = [lift([f"acc_vol={v}"]) for v in (0.0, 0.5)]
    cz = [centroid(seg(run([f"acc_vol={v}", "env_mod=0"], note(0.05, vel=1.0, dur=0.4), 0.5), 0.07)) for v in (0.0, 0.5)]
    check("accent volume apart from its sweep", l[1] > l[0] + 5 and abs(cz[1] - cz[0]) / cz[0] < 0.25,
          f"{l[0]:.1f}dB {l[1]:.1f}dB centroids {cz[0]:.0f} {cz[1]:.0f}")
    def tail(v):
        m = run([f"release={v}", "decay=1"], note(0.05, dur=0.3), 1.5)
        e = np.abs(m[int(0.36 * SR):])
        return (np.nonzero(e > 1e-3)[0].max() if (e > 1e-3).any() else 0) / SR * 1000
    t = [tail(v) for v in (0.0, 0.301, 0.8)]
    check("release lengthens the end", t[0] < t[1] < t[2] and t[2] > 300, " ".join(f"{x:.0f}ms" for x in t))
    ea = [centroid(seg(run([f"env_attack={v}", "res=0.3"], note(0.05, vel=0.3, dur=0.5), 0.6), 0.07, 0.02)) for v in (0.0, 1.0)]
    check("env attack softens the sweep's start", ea[1] < 0.7 * ea[0], f"{ea[0]:.0f} {ea[1]:.0f}")
    def hd(sets):   # energies (dB) above 2 kHz and under 100 Hz, and the level
        a = seg(run(["env_mod=0", "decay=1", "res=0"] + sets, note(0.05, dur=1.0), 1.1), 0.3, 0.5)
        X, f = spec(a)
        return 10 * np.log10(X[f > 2000].sum()), 10 * np.log10(X[f < 100].sum()), 20 * np.log10(rms(a))
    # v12: the 4-band distortion (dist: its mix); every band driven hard, two types
    hard = ["drv_lo=0.8", "drv_lm=0.8", "drv_hm=0.8", "drv_hi=0.8"]
    allt = lambda t: [f"type_{b}={t}" for b in ("lo", "lm", "hm", "hi")]
    d0, d1, d2 = hd([]), hd(["dist=1"] + hard + allt(2)), hd(["dist=1"] + hard + allt(1))
    ln = [wavio.kweight_lufs(run(x), SR) for x in ([], ["dist=1"] + hard + allt(2), ["dist=1"] + hard + allt(1))]
    check("distortion: harmonics up, a line's level kept", d1[0] > d0[0] + 20 and d2[0] > d0[0] + 15
          and abs(ln[1] - ln[0]) < 3 and abs(ln[2] - ln[0]) < 3,
          f"hi {d0[0]:.0f} {d1[0]:.0f} {d2[0]:.0f}dB line {ln[0]:.1f} {ln[1]:.1f} {ln[2]:.1f} LUFS")
    hard = hard + allt(2)
    tn = [hd(["dist=1", f"dist_tone={v}"] + hard)[0] for v in (0.0, 1.0)]
    check("distortion tone", tn[1] > tn[0] + 10, f"{tn[0]:.0f} {tn[1]:.0f}dB")
    fa = [seg(run(["filter_fm=0.6", f"fm_src={v}"], ONE, 1.4), 0.2, 0.2) for v in (0, 1)]
    check("fm source changes the sound", rms(fa[0] - fa[1]) / rms(fa[0]) > 0.3, f"{rms(fa[0] - fa[1]) / rms(fa[0]):.2f}")
    so = [(centroid(seg(run([f"sweep_speed={v}", "env_mod=0", "res=0.8"], note(0.05, vel=1.0, dur=0.4), 0.5), 0.08)),
           rms(seg(run([f"sweep_speed={v}", "env_mod=0", "res=0.8"], note(0.05, vel=1.0, dur=0.4), 0.5), 0.07, 0.05))) for v in (1, 3)]
    check("sweep off: no filter sweep, still louder", so[1][0] < 0.8 * so[0][0] and so[1][1] > 0.5 * so[0][1],
          f"{so[0][0]:.0f}Hz/{so[0][1]:.3f} {so[1][0]:.0f}Hz/{so[1][1]:.3f}")


def test_bands():
    # v12: the 4-band distortion, the accent's volume after it, the Muffler
    dry = run([])
    allt = lambda t: [f"type_{b}={t}" for b in ("lo", "lm", "hm", "hi")]
    alld = lambda d: [f"drv_{b}={d}" for b in ("lo", "lm", "hm", "hi")]
    # (the Linkwitz-Riley split sums to an allpass of the input: its spectrum, not its waveform)
    dry0 = run(["acc_vol=0"])   # (under the output ceiling: its clipping follows the waveform)
    clean = run(["acc_vol=0", "dist=1"] + allt(7) + alld(0))
    Xd, f = spec(dry0)
    Xc, _ = spec(clean)
    octs = [20 * np.log10(np.sqrt(Xc[(f >= lo) & (f < 2 * lo)].sum() / Xd[(f >= lo) & (f < 2 * lo)].sum()))
            for lo in (40, 80, 160, 320, 640, 1280, 2560, 5120, 10240)]
    check("bands sum back flat", max(abs(x) for x in octs) < 0.5, " ".join(f"{x:+.2f}" for x in octs))
    names = "tube drive dist grit fuzz metal fold crush".split()
    outs = [run(["dist=1"] + allt(t) + alld(0.7)) for t in range(8)]
    lv = [20 * np.log10(rms(o) / rms(dry)) for o in outs]
    dm = min(rms(outs[i] - outs[j]) / rms(outs[i]) for i in range(8) for j in range(i + 1, 8))
    check("8 types: distinct, level kept", dm > 0.1 and max(abs(x) for x in lv) < 4,
          f"min diff {dm:.2f} " + " ".join(f"{n}{x:+.1f}" for n, x in zip(names, lv)))
    def hl(sets):   # energy under 120 Hz and over 4 kHz (dB), a held note
        a = seg(run(["limiter=0", "env_mod=0", "decay=1", "res=0", "dist=1"] + alld(0) + sets, note(0.05, dur=1.0), 1.1), 0.3, 0.5)
        X, f = spec(a)
        return 10 * np.log10(X[f < 120].sum()), 10 * np.log10(X[f > 4000].sum())
    base, lo_d, hi_d = hl([]), hl(["drv_lo=1", "type_lo=2"]), hl(["drv_hi=1", "type_hi=2"])
    # v13c: the auto-gain keeps the whole level: a band's change is measured against the other end
    tilt = lambda v: v[1] - v[0]
    check("each band's drive its own", tilt(hi_d) > tilt(base) + 6 and abs(hi_d[0] - base[0]) < 1.5 and lo_d[1] > base[1] + 6,
          f"lo {base[0]:.0f}/{lo_d[0]:.0f}/{hi_d[0]:.0f} hi {base[1]:.0f}/{lo_d[1]:.0f}/{hi_d[1]:.0f} dB")
    mute = hl(["lvl_lo=0"])
    check("band level (low muted)", tilt(mute) > tilt(base) + 10, f"{base[0]:.0f} -> {mute[0]:.0f} dB")
    xo = [hl(["lvl_lo=0", f"xo_1={v}"])[0] for v in (0.0, 1.0)]
    check("crossover moves the split", xo[1] < xo[0] - 6, f"{xo[0]:.0f} {xo[1]:.0f} dB")
    def lift(sets):
        lv = lambda vel: rms(seg(run(sets + ["env_mod=0"], note(0.05, vel=vel, dur=0.4), 0.5), 0.07, 0.05))
        return 20 * np.log10(lv(1.0) / lv(0.2))
    heavy = ["dist=1"] + allt(3) + alld(1)
    la = [lift(heavy + [f"acc_vol={v}"]) for v in (0.0, 0.5)]
    check("accent volume after the distortion", la[1] > la[0] + 5, f"{la[0]:.1f} -> {la[1]:.1f} dB")
    mc = [centroid(run([f"muffler={k}"])) for k in range(3)]
    check("muffler audible", mc[1] < 0.8 * mc[0] and mc[2] < 0.85 * mc[1], " ".join(f"{c:.0f}Hz" for c in mc))
    soft = note(0.05, vel=0.2, dur=0.4)
    st = lambda sets: centroid(seg(run(sets + ["env_mod=0"], soft, 0.5), 0.07))
    t0, t1 = st([]), st(["tap=1"])
    check("tap before a note: accented", t1 > 1.3 * t0, f"{t0:.0f} -> {t1:.0f} Hz")
    # v13: Tap Slide: the next note glides in from the last pitch (here the start, 60) and no new MEG
    m0 = run(["env_mod=0"], note(0.05, key=36, vel=0.2, dur=0.4), 0.5)
    m1 = run(["env_mod=0", "tap_slide=1", "slide=0.5"], note(0.05, key=36, vel=0.2, dur=0.4), 0.5)
    p0, p1 = pitch(seg(m0, 0.06, 0.04)), pitch(seg(m1, 0.06, 0.04))
    check("tap slide: the next note glides", abs(p0 - 36) < 0.5 and p1 > 38, f"{p0:.1f} vs {p1:.1f}")


def test_defaults_line():
    m = run(["vel_amp=0.5"])
    l = wavio.kweight_lufs(m, SR)
    check("default line loudness", -17 < l < -11 and np.abs(m).max() < 2, f"{l:.1f} LUFS peak {np.abs(m).max():.2f}")


def test_post():
    """v13c: the auto-gain (distortion mix and drives don't change the loudness, the cutoff still does)
    and the output limiter."""
    lu = lambda m: wavio.kweight_lufs(m, SR)
    allb = lambda k, v: [f"{k}_{b}={v}" for b in ("lo", "lm", "hm", "hi")]
    diffs = []
    for cut in (0.28, 0.7):
        l0 = lu(run(["limiter=0", f"cutoff={cut}"]))
        for t in (0, 2, 5):
            for dv in (0.4, 1.0):
                diffs.append(lu(run(["limiter=0", "dist=1", f"cutoff={cut}"] + allb("type", t) + allb("drv", dv))) - l0)
    check("auto-gain: dist mix level", max(abs(d) for d in diffs) < 1.5, " ".join(f"{d:+.1f}" for d in diffs))
    lc = [lu(run(["limiter=0", "dist=1", f"cutoff={c}"] + allb("drv", 1.0))) for c in (0.1, 0.8)]
    lc0 = [lu(run(["limiter=0", f"cutoff={c}"])) for c in (0.1, 0.8)]
    check("auto-gain: cutoff level kept", abs((lc[1] - lc[0]) - (lc0[1] - lc0[0])) < 1.5,
          f"dry {lc0[1] - lc0[0]:+.1f} dB, wet {lc[1] - lc[0]:+.1f} dB")
    hot = ["volume=12", "overdrive=1", "acc_vol=1"]
    p = [float(np.abs(run([f"limiter={k}"] + hot)).max()) for k in (0, 1)]
    check("limiter holds the peaks", p[0] > 1.5 and p[1] < 0.92, f"{p[0]:.2f} -> {p[1]:.2f}")
    q = [lu(run([f"limiter={k}"])) for k in (0, 1)]
    check("limiter transparent below", abs(q[1] - q[0]) < 0.3, f"{q[0]:.2f} / {q[1]:.2f} LUFS")


TESTS = [test_cutoff, test_res, test_env_mod, test_decay, test_accent, test_overdrive, test_meg_decays,
         test_soft_attack, test_slide_tune, test_tracking, test_filter_fm, test_levels,
         test_velocity_accent, test_vel_amp, test_mods, test_bands, test_switches, test_post, test_defaults_line]

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import io
    import contextlib

    def one(t):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            t()
        return buf.getvalue()
    for t in TESTS:
        t()
    print("ALL OK" if not FAIL else f"FAILED: {FAIL}")
    sys.exit(1 if FAIL else 0)
