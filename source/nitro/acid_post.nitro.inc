    // ---- v12: the output section, at 4x: the 4-band distortion (a Devastator-like split, the types
    // modded 303s and their pedals use), the accent's volume (a pure gain after it: the user, the accent
    // hit the distortion), the output ceiling, the decimator. Shared by the device's post core and the
    // bench's single voice. Needs tan_w, flush (fast.nitro.inc).
    const f32 P_A_DT = 1.0 - exp(-6.2831853 * 1200.0 / (4.0 * EC.samplerate));   // the tone's pivot, 1.2 kHz
    const f32 P_DC = 1.0 - 6.2831853 * 5.0 / (4.0 * EC.samplerate);              // 5 Hz DC blocker
    const f32 P_PI_FS = 3.14159265 / (4.0 * EC.samplerate);
    const f32 P_CEIL = 1.0 / 0.9;        // v9: the output ceiling (before Volume)
    const f32 P_REF = 0.15;              // a band's level when saturated (calibrated: the line's loudness kept)
    const f32 P_LN_DRV = 4.6051702;      // ln 100: the bands' drive range
    const f32 P_SM = 1.0 - exp(-1.0 / (0.01 * EC.samplerate));       // v13: the controls' smoothing, 10 ms (per frame)
    const f32 P_XF = 1.0 - exp(-1.0 / (0.005 * 4.0 * EC.samplerate)); // v13: the distortion's way in / out, 5 ms (per sub-sample)
    const f32 P_TF = 1.0 / (0.008 * 4.0 * EC.samplerate);              // v13: a band's type change, an 8 ms crossfade
    // v13c (the user: the distortion's mix changed the level too much): its auto-gain, two RMS followers
    // (dry, distorted; 200 ms), the distorted path brought to the dry one's level (-12 .. +12 dB)
    const f32 P_AG = 1.0 - exp(-1.0 / (0.2 * 4.0 * EC.samplerate));
    const f32 P_AGS = 1.0 - exp(-1.0 / (0.05 * EC.samplerate));   // the gain's smoothing, per frame
    // v13c: the output limiter (host rate, after Volume): -1 dBFS, a 64-frame look-ahead, 80 ms release
    const f32 L_T = 0.8912509;
    const i32 L_N = 64;
    const f32 L_ATT = 1.0 - exp(-1.0 / 12.0);
    const f32 L_REL = 1.0 - exp(-1.0 / (0.08 * EC.samplerate));
    const f32 P_FOLD = 0.15;            // Fold's swing (a folded wave's level is lower than a clipped one's)

    // the crossovers: Linkwitz-Riley 4-pole (two Butterworth SVFs each way), the lower bands through
    // the higher crossovers' allpasses: the bands sum back to an allpass of the input, flat
    const f32 XO_K = 1.4142136;         // the SVFs' damping (Butterworth)
    f32[3] xo_a1;           // per crossover, the SVF's coefficients
    f32[3] xo_a2;
    f32[3] xo_a3;
    f32[12] sv_s1;          // 12 SVFs' states: 3 per crossover (a split stage, then low / high), 3 allpasses
    f32[12] sv_s2;
    f32 sv_lp = 0.0;        // the last SVF tick's outputs
    f32 sv_bp = 0.0;
    f32 sv_hp = 0.0;
    i32[4] bd_t;            // per band: type, drive gain, makeup, level
    f32[4] bd_g;
    f32[4] bd_mk;
    f32[4] bd_lv;
    f32[4] bd_q;            // Crush: levels per unit, hold length (sub-samples), its counter and held value
    i32[4] bd_hn;
    i32[4] bd_hc;
    f32[4] bd_hold;
    i32[4] bd_to;           // v13: a band's previous type, its makeup, and the crossfade from it (1: done)
    f32[4] bd_mko;
    f32[4] bd_tf;
    f32[16] psm;            // v13: the controls smoothed
    bool psm_ok = false;
    f32 ag_d = 0.0;         // v13c: the auto-gain's power followers (dry, distorted) and its gain
    f32 ag_w = 0.0;
    f32 ag_g = 1.0;
    f32[64] lim_buf;        // v13c: the limiter's look-ahead line, its gain, its switch (smoothed)
    i32 lim_pos = 0;
    f32 lim_g = 1.0;
    f32 lim_on = 1.0;
    i32 lim_sw = 1;
    f32 p_xf = 0.0;         // v13: the distortion's presence (0 bypassed .. 1 in), ramped
    f32 p_xt = 0.0;         // its target
    f32 p_t = 0.0;          // the tone's low-pass
    f32 p_x = 0.0;          // the DC blocker
    f32 p_y = 0.0;
    bool p_on = false;
    f32 p_mix = 0.0;
    f32 p_tilt = 1.0;
    f32 p_gain = 1.0;
    f32 p_fuzz_c = 0.0;
    f32[128] fir;
    f32[256] hist;
    i32 hpos = 0;

    void post_reset()
    {
        for (i32 k = 0; k < 12; ++k)
        {
            sv_s1[k] = 0.0;
            sv_s2[k] = 0.0;
        }
        for (i32 k = 0; k < 4; ++k)
        {
            bd_hc[k] = 0;
            bd_hold[k] = 0.0;
            bd_t[k] = -1;
            bd_tf[k] = 1.0;
        }
        psm_ok = false;
        ag_d = 0.0; ag_w = 0.0; ag_g = 1.0; lim_pos = 0; lim_g = 1.0;
        for (i32 j = 0; j < 64; ++j)
            lim_buf[j] = 0.0;
        p_xf = 0.0;
        p_xt = 0.0;
        p_t = 0.0; p_x = 0.0; p_y = 0.0; hpos = 0;
        for (i32 j = 0; j < 256; ++j)
            hist[j] = 0.0;
        p_fuzz_c = dclip_ds(0.25);
    }

    f32 psmooth(i32 k, f32 x)
    {
        if (!psm_ok)
            psm[k] = x;
        psm[k] = psm[k] + P_SM * (x - psm[k]);
        return psm[k];
    }

    f32 pclamp(f32 x)
    {
        return fmax(0.0, fmin(1.0, x));
    }

    // the clips: hard diodes (x / (1 + x^4)^(1/4)), a soft asymmetric pair, a triode
    f32 dclip_ds(f32 x)
    {
        f32 x2 = x * x;
        return x / sqrt(sqrt(1.0 + x2 * x2));
    }
    f32 dclip_od(f32 x)
    {
        return x >= 0.0 ? x / sqrt(1.0 + x * x) : x / sqrt(1.0 + 0.36 * x * x);
    }
    f32 ptube(f32 x)
    {
        return x >= 0.0 ? x / (1.0 + x) : x / sqrt(1.0 + 0.25 * x * x);
    }

    // the types (Crush apart): slope about 1 at 0
    //  0 Tube   a triode's soft asymmetric bend (even harmonics)
    //  1 Drive  an overdrive pedal's soft clip, asymmetric (TB-03's OD-2 type)
    //  2 Dist   hard silicon diodes (TD-3's DS-1-type distortion)
    //  3 Grit   an op-amp's hard clip, nearly square (the RAT type)
    //  4 Fuzz   two biased stages, gated and woolly (the Big Muff type)
    //  5 Metal  very high gain, two hard stages (the MT-2 type)
    //  6 Fold   a wavefolder: the louder, the more it folds back
    f32 shp(i32 t, f32 x)
    {
        if (t == 0)
            return ptube(x);
        if (t == 1)
            return dclip_od(x);
        if (t == 2)
            return dclip_ds(x);
        if (t == 3)
        {
            // an op-amp driven into its rails, the lower one nearer: nearly square, asymmetric
            f32 u = x >= 0.0 ? x : 1.6 * x;
            f32 u2 = u * u;
            f32 u4 = u2 * u2;
            f32 h = u / exp(0.125 * log(1.0 + u4 * u4));
            return x >= 0.0 ? h : 0.625 * h;
        }
        if (t == 4)
        {
            f32 a = x / (1.0 + fabs(x));
            return (dclip_ds(4.0 * a + 0.25) - p_fuzz_c) * 0.25;
        }
        if (t == 5)
            return dclip_ds(6.0 * dclip_od(2.0 * x)) * 0.0833333;
        return sin(1.5707963 * x);
    }

    void xo_set(i32 k, f32 f)
    {
        f32 g = tan_w(fmin(1.4, f * P_PI_FS));
        f32 a1 = 1.0 / (1.0 + g * (g + XO_K));
        xo_a1[k] = a1;
        xo_a2[k] = g * a1;
        xo_a3[k] = g * g * a1;
    }

    // one tick of SVF j (Simper's TPT) with crossover c's coefficients: sv_lp, sv_bp, sv_hp
    void svf(i32 j, i32 c, f32 x)
    {
        f32 v3 = x - sv_s2[j];
        f32 v1 = xo_a1[c] * sv_s1[j] + xo_a2[c] * v3;
        f32 v2 = sv_s2[j] + xo_a2[c] * sv_s1[j] + xo_a3[c] * v3;
        sv_s1[j] = 2.0 * v1 - sv_s1[j];
        sv_s2[j] = 2.0 * v2 - sv_s2[j];
        sv_lp = v2;
        sv_bp = v1;
        sv_hp = x - XO_K * v1 - v2;
    }

    // crossover c on x (SVFs j, j+1, j+2): xo_low, xo_high
    f32 xo_low = 0.0;
    f32 xo_high = 0.0;
    void xover(i32 j, i32 c, f32 x)
    {
        svf(j, c, x);
        f32 a = sv_lp;
        f32 b = sv_hp;
        svf(j + 1, c, a);
        xo_low = sv_lp;
        svf(j + 2, c, b);
        xo_high = sv_hp;
    }

    // SVF j as crossover c's allpass (LP^2 + HP^2 of the crossover)
    f32 allpass(i32 j, i32 c, f32 x)
    {
        svf(j, c, x);
        return x - 2.0 * XO_K * sv_bp;
    }

    void band_set(i32 k, i32 t, f32 drive, f32 level)
    {
        f32 d = pclamp(drive);
        i32 tt = t < 0 ? 0 : (t > 7 ? 7 : t);
        if (tt != bd_t[k])
        {
            // v13: a new type fades in over the old one (no click); the first frame: no fade
            bd_to[k] = bd_t[k] < 0 ? tt : bd_t[k];
            bd_mko[k] = bd_mk[k];
            bd_tf[k] = bd_t[k] < 0 ? 1.0 : 0.0;
            bd_t[k] = tt;
        }
        f32 l = pclamp(level);
        bd_lv[k] = 2.0 * l * l;
        f32 g = exp(d * P_LN_DRV);
        bd_g[k] = g;
        if (tt == 7)
        {
            // Crush: the resolution from 2048 steps per P_REF down to 1.5, the rate held down to 1/24
            bd_q[k] = 1.5 * exp((1.0 - d) * 7.2218358) / P_REF;
            bd_hn[k] = 1 + cast(d * d * 23.0, i32);
            bd_mk[k] = 1.0;
        }
        else if (tt == 6)
            bd_mk[k] = fmax(1.0 / (1.5707963 * g), P_FOLD);  // Fold: unity when soft, its swing P_FOLD when folding
        else
        {
            // the makeup: a P_REF swing (both halves' mean) comes out at P_REF, whatever the drive
            f32 r = g * P_REF;
            bd_mk[k] = 2.0 * P_REF / fmax(0.0001, shp(tt, r) - shp(tt, -r));
        }
    }

    // this frame's settings
    void post_frame(f32 mix, f32 tone, f32 d0, f32 d1, f32 d2, f32 d3, f32 l0, f32 l1, f32 l2, f32 l3,
                    f32 x1, f32 x2, f32 x3, i32 t0, i32 t1, i32 t2, i32 t3, f32 vol, i32 lim)
    {
        lim_sw = lim;
        // v13 (the user: the mix clicked): every control smoothed; the distortion faded in and out
        f32 mx = pclamp(mix);
        p_xt = mx > 0.0 ? 1.0 : 0.0;
        p_mix = psmooth(0, mx);
        p_on = p_xt > 0.0 || p_xf > 0.0;
        p_tilt = 2.0 * psmooth(1, pclamp(tone));
        f32 f1 = 40.0 * exp(psmooth(2, pclamp(x1)) * 2.3025851);
        f32 f2 = fmax(1.25 * f1, 200.0 * exp(psmooth(3, pclamp(x2)) * 2.3025851));
        f32 f3 = fmax(1.25 * f2, 1000.0 * exp(psmooth(4, pclamp(x3)) * 2.3025851));
        xo_set(0, f1);
        xo_set(1, f2);
        xo_set(2, f3);
        f32 s0 = psmooth(5, pclamp(d0));
        f32 s1 = psmooth(6, pclamp(d1));
        f32 s2 = psmooth(7, pclamp(d2));
        f32 s3 = psmooth(8, pclamp(d3));
        f32 v0 = psmooth(9, pclamp(l0));
        f32 v1 = psmooth(10, pclamp(l1));
        f32 v2 = psmooth(11, pclamp(l2));
        f32 v3 = psmooth(12, pclamp(l3));
        f32 vl = psmooth(14, psmooth(13, fmax(-60.0, fmin(12.0, vol))));   // v17d: two poles (an S-curve: no slope step)
        psm_ok = true;
        band_set(0, t0, s0, v0);
        band_set(1, t1, s1, v1);
        band_set(2, t2, s2, v2);
        band_set(3, t3, s3, v3);
        p_gain = exp(vl * 0.11512925);
    }
    f32 band(i32 k, f32 x)
    {
        i32 t = bd_t[k];
        f32 y = 0.0;
        if (t == 7)
        {
            bd_hc[k] = bd_hc[k] + 1;
            if (bd_hc[k] >= bd_hn[k])
            {
                bd_hc[k] = 0;
                bd_hold[k] = floor(x * bd_q[k] + 0.5) / bd_q[k];
            }
            y = bd_hold[k];
        }
        else
            y = shp(t, bd_g[k] * x) * bd_mk[k];
        if (bd_tf[k] < 1.0)
        {
            i32 to = bd_to[k];
            f32 yo = to == 7 ? bd_hold[k] : shp(to, bd_g[k] * x) * bd_mko[k];
            y = yo + bd_tf[k] * (y - yo);
            bd_tf[k] = fmin(1.0, bd_tf[k] + P_TF);
        }
        return y * bd_lv[k];
    }

    // one sub-sample: y the voice (after the Muffler), ag the accent's volume
    void post_tick(f32 y_in, f32 ag)
    {
        f32 y = y_in;
        if (p_on)
        {
            if (p_xf <= 0.0)
            {
                // coming in from bypass: the filters start from rest, not from old audio
                for (i32 k = 0; k < 12; ++k)
                {
                    sv_s1[k] = 0.0;
                    sv_s2[k] = 0.0;
                }
                p_t = 0.0; p_x = 0.0; p_y = 0.0;
                ag_d = 0.0; ag_w = 0.0; ag_g = 1.0;
            }
            xover(0, 0, y);
            f32 lo = xo_low;
            xover(3, 1, xo_high);
            f32 lm = xo_low;
            xover(6, 2, xo_high);
            f32 hm = xo_low;
            f32 hi = xo_high;
            lo = allpass(10, 2, allpass(9, 1, lo));
            lm = allpass(11, 2, lm);
            f32 clean = lo + lm + hm + hi;
            f32 yd = band(0, lo) + band(1, lm) + band(2, hm) + band(3, hi);
            p_t = p_t + P_A_DT * (yd - p_t);
            yd = p_t + p_tilt * (yd - p_t);
            // the distortion's change only through the DC blocker (the dry part keeps its bass's phase)
            f32 dv = yd - clean;
            f32 yb = dv - p_x + P_DC * p_y;
            p_x = dv;
            p_y = yb;
            // v13: faded in from the dry voice (and out to it): the crossover's allpass phase and the
            // distortion both arrive smoothly
            p_xf = p_xt > 0.0 ? p_xf + P_XF * (1.02 - p_xf) : p_xf - P_XF * 1.02 * p_xf - 0.00001;
            p_xf = fmax(0.0, fmin(1.0, p_xf));
            f32 wet = clean + p_mix * yb;
            ag_d = ag_d + P_AG * (clean * clean - ag_d);
            ag_w = ag_w + P_AG * (wet * wet - ag_w);
            y = y + p_xf * (wet * ag_g - y);
        }
        y = y * ag;
        // v9: the output stage's ceiling, with a short knee
        f32 cr = fabs(y) * P_CEIL;
        f32 cr2 = cr * cr;
        f32 cr4 = cr2 * cr2;
        f32 dc = y / exp(0.125 * log(1.0 + cr4 * cr4));
        hist[hpos] = dc;
        hist[hpos + 128] = dc;
        hpos = hpos + 1;
        if (hpos >= 128)
            hpos = 0;
    }

    // the frame's output: the decimator, then Volume
    f32 post_out()
    {
        f32 acc_out = 0.0;
        for (i32 k = 0; k < 128; ++k)
            acc_out = acc_out + fir[k] * hist[hpos + k];
        for (i32 k = 0; k < 12; ++k)
        {
            sv_s1[k] = flush(sv_s1[k]);
            sv_s2[k] = flush(sv_s2[k]);
        }
        p_t = flush(p_t); p_x = flush(p_x); p_y = flush(p_y);
        ag_d = flush(ag_d); ag_w = flush(ag_w);
        // the auto-gain, once a frame
        f32 agt = sqrt((ag_d + 0.0000001) / (ag_w + 0.0000001));
        agt = fmax(0.25, fmin(4.0, agt));
        ag_g = ag_g + P_AGS * (agt - ag_g);
        f32 o = acc_out * p_gain;
        // the limiter: the gain falls ahead of a peak (look-ahead), rises back slowly; off: crossfaded out
        lim_on = lim_on + P_SM * ((lim_sw == 1 ? 1.0 : 0.0) - lim_on);
        f32 od = lim_buf[lim_pos];
        lim_buf[lim_pos] = o;
        lim_pos = lim_pos + 1;
        if (lim_pos >= L_N)
            lim_pos = 0;
        f32 pk = 0.0;
        for (i32 j = 0; j < L_N; ++j)
            pk = fmax(pk, fabs(lim_buf[j]));      // the window's peak: held while it is on its way
        f32 need = pk > L_T ? L_T / pk : 1.0;
        lim_g = need < lim_g ? lim_g + L_ATT * (need - lim_g) : lim_g + L_REL * (1.0 - lim_g);
        // then a soft knee above the threshold for what the attack did not catch
        f32 lo = od * (1.0 + lim_on * (lim_g - 1.0));
        f32 lc = fabs(lo) > L_T ? L_T + (fabs(lo) - L_T) / (1.0 + 8.0 * (fabs(lo) - L_T)) : fabs(lo);
        lc = lo < 0.0 ? -lc : lc;
        return lo + lim_on * (lc - lo);
    }
