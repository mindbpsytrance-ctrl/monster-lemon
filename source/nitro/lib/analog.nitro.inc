    // ---- Analog (the filters' v6): what makes one circuit differ from the next and from itself,
    // scaled by the core's ANALOG (a knob in v6-v7; since v8 a constant, 0.6: always on, the user's
    // "analogue par défaut"; 0 = no random part, the tests' ideal circuit, gb.ideal), plus since v7
    // each circuit's own fixed asymmetry set by an_bias:
    //   each voice its own cutoff (sigma AN_SPREAD st) and resonance (AN_RES) offset, as a polysynth's
    //   voice cards; a slow drift of the cutoff (sigma AN_DRIFT st, about 1.5 s correlation);
    //   stage gains mismatched (sigma AN_MIS, capacitor / OTA tolerances); an offset in every
    //   saturating element (sigma AN_OFF, transistor and diode mismatch): even harmonics; and a hiss
    //   floor at the input (AN_HISS: about -95 dB out of a low-pass at 1 kHz, -80 dB rung up
    //   by resonance), the noise a resonance rings up and self-oscillates from.
    // A voice draws its values once, from a counter all voices share (`mono`: one per device in a
    // Poly Grid) mixed with the module's own salt, so every voice and every module differs.
    const f32 AN_SPREAD = 0.25;
    const f32 AN_DRIFT = 0.08;
    const f32 AN_MIS = 0.04;
    const f32 AN_RES = 0.04;
    const f32 AN_OFF = 0.12;
    const f32 AN_HISS = 0.0003;
    const f32 AN_LEAK = 1.0 / (1.5 * EC.samplerate);       // drift: 1.5 s correlation, per host frame
    const i32 AN_MONO_READY = 1095649868;

    mono i32 an_mono_magic = 0;
    mono i32 an_next = 0;
    u32 an_rng = 0;
    f32 an_spread = 0.0;
    f32 an_res = 0.0;
    f32 an_drift = 0.0;
    f32[8] an_mis;
    f32[8] an_off;
    // this frame's values, from the knob (an_frame)
    f32 an_dn = 0.0;          // semitones added to the cutoff
    f32 an_kk = 1.0;          // resonance factor
    f32 an_hs = 0.0;          // hiss amplitude
    f32[8] an_m;              // stage gain factors
    f32[8] an_o;              // offsets
    f32[8] an_so;             // tanh(offset)
    f32[8] an_ns;             // 1 - tanh(offset)^2

    f32 an_u()   // 0..1
    {
        an_rng = an_rng * cast(1664525, u32) + cast(1013904223, u32);
        return cast(an_rng >>> 8, f32) * 0.000000059604645;
    }

    f32 an_n()   // about gaussian, sigma 1 (four uniforms)
    {
        return (an_u() + an_u() + an_u() + an_u() - 2.0) * 1.7320508;
    }

    void an_init(i32 salt)
    {
        if (an_mono_magic != AN_MONO_READY)
        {
            an_mono_magic = AN_MONO_READY;
            an_next = 0;
        }
        an_next = an_next + 1;
        // the memory's old contents (Bitwig doesn't zero a core's memory) mixed in too: a fresh draw per load
        an_rng = an_rng ^ (cast(an_next, u32) * cast(1640531527, u32) + cast(salt, u32));
        for (i32 j = 0; j < 8; ++j)
            an_u();
        an_spread = an_n();
        an_res = an_n();
        an_drift = an_n();
        for (i32 j = 0; j < 8; ++j)
        {
            an_mis[j] = an_n();
            an_off[j] = an_n();
        }
    }

    // once per host frame: the drift moves on (Ornstein-Uhlenbeck), this frame's values from the knob
    void an_frame(f32 knob)
    {
        f32 a = fmax(0.0, fmin(1.0, knob));
        an_drift = an_drift - AN_LEAK * an_drift + sqrt(AN_LEAK + AN_LEAK) * an_n();   // sigma stays 1
        an_dn = a * (AN_SPREAD * an_spread + AN_DRIFT * an_drift);
        an_kk = 1.0 + a * AN_RES * an_res;
        an_hs = a * AN_HISS;
        for (i32 j = 0; j < 8; ++j)
        {
            an_m[j] = 1.0 + a * AN_MIS * an_mis[j];
            f32 o = a * AN_OFF * an_off[j];
            an_o[j] = o;
            f32 so = sat(o);
            an_so[j] = so;
            an_ns[j] = 1.0 - so * so;
        }
    }

    // this sub-sample's hiss, -1..1 times its level (the same on both channels)
    f32 an_hiss()
    {
        return an_hs * (2.0 * an_u() - 1.0);
    }

    // the gain of an offset tanh at v, element j: (tanh(v + o) - tanh(o)) / (v (1 - tanh(o)^2)),
    // 1 near 0 (the small-signal gain kept); tanh(a) - tanh(b) = tanh(a - b) (1 - tanh a tanh b):
    // no cancellation at small v. With no offset, sat_gain itself (Analog 0 = v5 exactly).
    f32 asat_gain(f32 v, i32 j)
    {
        f32 o = an_o[j];
        if (o == 0.0)
            return sat_gain(v);
        return sat_gain(v) * (1.0 - sat(v + o) * an_so[j]) / an_ns[j];
    }

    // the circuit's own fixed offset on element j (its character, v7), added to this frame's Analog
    // draw: called after an_frame. It stays at Analog 0: the knob scales only the random part
    void an_bias(i32 j, f32 b)
    {
        f32 o = an_o[j] + b;
        an_o[j] = o;
        f32 so = sat(o);
        an_so[j] = so;
        an_ns[j] = 1.0 - so * so;
    }
