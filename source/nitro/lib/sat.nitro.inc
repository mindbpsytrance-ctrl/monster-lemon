    // tanh (Nitro has none), 2e-7 relative: Lambert's continued fraction near 0, the exp form outside
    f32 sat(f32 x)
    {
        if (fabs(x) < 1.0)
        {
            f32 x2 = x * x;
            return x * (135135.0 + x2 * (17325.0 + x2 * (378.0 + x2)))
                / (135135.0 + x2 * (62370.0 + x2 * (3150.0 + x2 * 28.0)));
        }
        f32 c = fmax(-9.0, fmin(9.0, x));
        f32 e = exp(2.0 * c);
        return 1.0 - 2.0 / (e + 1.0);
    }

    // tanh(x) / x, the gain of a saturating element at x (1 near 0): Mystran's linearisation,
    // each nonlinearity becomes this gain taken at the previous sample, the loop stays linear
    f32 sat_gain(f32 x)
    {
        f32 x2 = x * x;
        if (x2 < 1.0)
            return (135135.0 + x2 * (17325.0 + x2 * (378.0 + x2)))
                / (135135.0 + x2 * (62370.0 + x2 * (3150.0 + x2 * 28.0)));
        return sat(x) / x;
    }
