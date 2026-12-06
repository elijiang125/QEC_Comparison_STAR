# Appendix C figures: simulated vs paper

Simulated with `qec_star.magic_states.appendix_c_figures` (Fig. 10 estimator, noisy TMR and
projection, BP+OSD decoder). Curves on the figures are the paper's formulas (Eqs. C6-C9).

## C(M) fitted at the fixed exponent 2(1 - 1/M), on θ/π ≤ 1/16 (as the paper does)

| M | C(M) ours | C(M) paper (Eq. C9) | ratio |
|---|---|---|---|
| 1 | 0.45 | 0.47 | 0.95 |
| 2 | 0.53 | 0.50 | 1.05 |
| 3 | 0.84 | 0.68 | 1.24 |
| 4 | 2.06 | 1.66 | 1.24 |
| 5 | 4.03 | 2.95 | 1.37 |
| 6 | 6.17 | 5.28 | 1.17 |
| 7 | 8.47 | 6.79 | 1.25 |

## p_init from Fig. 15 (shot-weighted acceptance / p_TMR)

| ℓ | p_init ours | p_init paper (Eq. C7, γ = 0.93) | ratio |
|---|---|---|---|
| 3 | 0.5251 | 0.5289 | 0.993 |
| 4 | 0.4253 | 0.4294 | 0.991 |
| 5 | 0.3444 | 0.3486 | 0.988 |
| 6 | 0.2788 | 0.2831 | 0.985 |

Not made: FIG. 16 (atom loss needs loss in the circuit), FIGS. 18-19 (need the surface-code
TMR circuit and the repeat-until-success ladder).
