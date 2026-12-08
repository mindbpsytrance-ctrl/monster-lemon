import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from render import render
from stats import stats
from concurrent.futures import ThreadPoolExecutor
CASES = {
 "default": [],
 "square": ["wave=1"],
 "res1": ["res=1"],
 "hires": ["hi_res=1", "res=1"],
 "hires_only": ["hi_res=1", "res=1"],
 "hires_od0": ["hi_res=1", "res=1", "overdrive=0"],
 "od_max": ["overdrive=1"],
 "od_max_res": ["overdrive=1", "res=1", "hi_res=1"],
 "fm_max": ["filter_fm=1"],
 "fm_od_max": ["filter_fm=1", "overdrive=1", "res=1", "hi_res=1"],
 "muff_soft": ["muffler=1", "overdrive=0.6"],
 "muff_hard": ["muffler=2", "overdrive=0.6"],
 "slow": ["sweep_speed=2", "res=1"],
 "fast": ["sweep_speed=0", "res=1"],
 "env_max": ["env_mod=1", "accent=1", "cutoff=5000", "res=1"],
 "env0": ["env_mod=0", "cutoff=60"],
 "track": ["tracking=1"],
 "sustain": ["decay=1"],
 "short": ["decay=0", "norm_decay=0.03", "acc_decay=0.03"],
 "acclock": ["accent_lock=1", "accent=1"],
 "sub_max": ["sub=1", "bass=1", "res=1"],
 "sub2_max": ["sub=1", "sub_oct=1", "overdrive=1"],
 "square": ["wave=1"],
 "square_res": ["wave=1", "res=1"],
 "dist_max": ["dist=1", "dist_tone=1", "res=1"] + [f"drv_{b}=1" for b in ("lo", "lm", "hm", "hi")],
 "drive_max": ["dist=1", "dist_tone=0", "sub=1"] + [f"drv_{b}=1" for b in ("lo", "lm", "hm", "hi")] + [f"type_{b}=1" for b in ("lo", "lm", "hm", "hi")],
 "metal_max": ["dist=1", "dist_tone=1", "acc_vol=1"] + [f"drv_{b}=1" for b in ("lo", "lm", "hm", "hi")] + [f"lvl_{b}=1" for b in ("lo", "lm", "hm", "hi")] + [f"type_{b}=5" for b in ("lo", "lm", "hm", "hi")],
 "fold_max": ["dist=1", "res=1", "hi_res=1"] + [f"drv_{b}=1" for b in ("lo", "lm", "hm", "hi")] + [f"type_{b}=6" for b in ("lo", "lm", "hm", "hi")],
 "fuzz_max": ["dist=1", "sub=1"] + [f"drv_{b}=1" for b in ("lo", "lm", "hm", "hi")] + [f"type_{b}=4" for b in ("lo", "lm", "hm", "hi")],
 "crush_max": ["dist=1"] + [f"drv_{b}=1" for b in ("lo", "lm", "hm", "hi")] + [f"type_{b}=7" for b in ("lo", "lm", "hm", "hi")],
 "xo_squeezed": ["dist=1", "xo_1=1", "xo_2=0", "xo_3=0", "drv_lm=1", "drv_hm=1"],
 "tap": ["tap=1", "accent_lock=1", "acc_vol=1"],
 "muff_hard_dist": ["muffler=2", "dist=1", "overdrive=1"],
 "rel_max": ["release=1", "decay=1"],
 "envatt_max": ["env_attack=1", "env_mod=1"],
 "fm_filter": ["fm_src=1", "filter_fm=1", "res=1", "hi_res=1"],
 "sweep_off": ["sweep_speed=3", "res=1", "accent=1", "acc_vol=1"],
}
def one(item):
    name, sets = item
    out = f"build/case_{name}.wav"; render(out, sets); return name, stats(out)
with ThreadPoolExecutor(8) as ex:
    for name, s in ex.map(one, CASES.items()):
        print(f"{name:12s} peak {s['peak']:7.3f}  lufs {s['lufs']:6.1f}  {'NAN' if s['nan'] else ''}")
