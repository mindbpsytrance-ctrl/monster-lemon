import sys; sys.path.insert(0, __import__("os").path.dirname(__file__))
import numpy as np, wavio
def stats(path):
    x, sr = wavio.read(path); m = x[:,0].astype(float)
    return dict(peak=float(abs(m).max()), lufs=float(wavio.kweight_lufs(m, sr)), nan=bool(np.isnan(m).any()))
if __name__ == "__main__":
    for p in sys.argv[1:]: print(p, stats(p))
