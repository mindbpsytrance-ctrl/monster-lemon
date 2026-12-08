    // ---- v12: the output section's controls (the post core's in the device, the voice's on the bench).
    // Order must match build_device.py's POST_PARAMS, then POST_SWITCHES.
    audio_inport f32 dist = 0.0;          // 0..1: the 4-band distortion's mix (0 off: the dry voice; v11: the pedal's amount)
    audio_inport f32 dist_tone = 0.5;     // 0..1: its tone, dark .. flat (50 %) .. bright
    audio_inport f32 drv_lo = 0.3;        // 0..1: each band's drive, 1 .. 100x (0: clean)
    audio_inport f32 drv_lm = 0.5;
    audio_inport f32 drv_hm = 0.5;
    audio_inport f32 drv_hi = 0.3;
    audio_inport f32 lvl_lo = 0.7071;     // 0..1: each band's level, 2 x^2 (70.7 %: unity, 0 muted, 100 %: +6 dB)
    audio_inport f32 lvl_lm = 0.7071;
    audio_inport f32 lvl_hm = 0.7071;
    audio_inport f32 lvl_hi = 0.7071;
    audio_inport f32 xo_1 = 0.574;        // 0..1: the crossovers, 40 .. 400 Hz (150), 200 Hz .. 2 kHz (800), 1 .. 10 kHz (3.5 k)
    audio_inport f32 xo_2 = 0.602;
    audio_inport f32 xo_3 = 0.544;
    audio_inport f32 volume = 0.0;        // dB
    value_inport i32 type_lo = 0;         // 0 Tube, 1 Drive, 2 Dist, 3 Grit, 4 Fuzz, 5 Metal, 6 Fold, 7 Crush
    value_inport i32 type_lm = 1;
    value_inport i32 type_hm = 2;
    value_inport i32 type_hi = 3;
