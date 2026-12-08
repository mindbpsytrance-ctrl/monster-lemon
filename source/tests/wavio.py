import struct, numpy as np
def read(path):
    data = open(path, "rb").read(); pos = 12; ch = 1; rate = 0; out = None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos+4], struct.unpack("<I", data[pos+4:pos+8])[0]
        body = data[pos+8:pos+8+size]
        if cid == b"fmt ": _, ch, rate = struct.unpack("<HHI", body[:8])
        elif cid == b"data": out = np.frombuffer(body, "<f4").reshape(-1, ch)
        pos += 8 + size + (size & 1)
    return out, rate
def write16(path, x, rate):
    import wave
    n = int((np.abs(x) > 1).sum())
    if n:   # v9: the demos v3-v8 were clipped here unnoticed (heard as part of the sound)
        print(f"WARNING write16 {path}: {n} samples clipped at 0 dBFS", flush=True)
    y = np.clip(x, -1, 1); y = (y * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(y.shape[1] if y.ndim > 1 else 1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(y.tobytes())
def kweight_lufs(x, sr):
    from math import pi, tan, sqrt
    # BS.1770 K-weighting (two biquads), mono
    def biquad(x, b, a):
        y = np.zeros(len(x)); x1=x2=y1=y2=0.0
        b0,b1,b2 = b; a1,a2 = a[1],a[2]
        for i,v in enumerate(x.tolist()):
            o=b0*v+b1*x1+b2*x2-a1*y1-a2*y2; x2=x1; x1=v; y2=y1; y1=o; y[i]=o
        return y
    f0=1681.974450955533; G=3.999843853973347; Q=0.7071752369554196
    K=tan(pi*f0/sr); Vh=10**(G/20); Vb=Vh**0.4996667741545416
    a0=1+K/Q+K*K; b=[(Vh+Vb*K/Q+K*K)/a0, 2*(K*K-Vh)/a0, (Vh-Vb*K/Q+K*K)/a0]; a=[1,2*(K*K-1)/a0,(1-K/Q+K*K)/a0]
    y = biquad(x, b, a)
    f0=38.13547087602444; Q=0.5003270373238773; K=tan(pi*f0/sr)
    a=[1, 2*(K*K-1)/(1+K/Q+K*K), (1-K/Q+K*K)/(1+K/Q+K*K)]; b=[1,-2,1]
    y = biquad(y, b, a)
    return -0.691 + 10*np.log10(np.mean(y**2) + 1e-20)
