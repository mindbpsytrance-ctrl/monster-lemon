    // tan(w) for 0 < w < 0.8, the cutoffs' bilinear prewarp: Pade [5/4], 3e-7 relative at
    // w = 0.72 (0.23 of the Grid rate), 3e-5 at pi/4; one division instead of two sines
    f32 tan_w(f32 w)
    {
        f32 w2 = w * w;
        return w * (945.0 + w2 * (w2 - 105.0)) / (945.0 + w2 * (15.0 * w2 - 420.0));
    }

    // a decaying state below 1e-20 (-400 dB) set to 0: no denormals (x86 runs them ~100x
    // slower; we don't know whether Bitwig sets flush-to-zero for Nitro cores)
    f32 flush(f32 x)
    {
        return fabs(x) < 0.00000000000000000001 ? 0.0 : x;
    }
