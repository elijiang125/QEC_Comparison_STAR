# Appendix C.4: RUS gate, surface d = 9 vs bicycle chain d = 6 (p = 10⁻³)

Model: `qec_star.magic_states.rus` (exact expectation over the ladder; the stochastic samples on
Fig. 19 agree). Teleportation CNOT errors are the paper's (10⁻⁷ bicycle, 4×10⁻⁶ surface; S = 10⁻⁶);
one extra cycle per teleportation is our assumption.

## Inputs

| code | fits | C(1) | C(3) | p_init(10⁻³) | cycles / attempt |
|---|---|---|---|---|---|
| bicycle chain d = 6 | ours (joint MLE) | 0.46 | 0.67 | 0.426 | 2 |
| bicycle chain d = 6 | paper | 0.47 | 0.68 | 0.429 | 2 |
| surface d = 9 | ours (joint MLE) | 0.55 | 0.89 | 0.326 | 3 |
| surface d = 9 | paper | 0.47 | 0.79 | 0.297 | 3 |

## Cost per logical Z rotation

α is the rotation error divided by θp. Cycles include preparation and teleportation.

| θ (rad) | Code | Fit | Error | α | Expected syndrome cycles |
|---:|---|---|---:|---:|---:|
| 0.001 | bicycle | Team | 3.44e-06 | 3.44 | 11.8 |
| 0.001 | bicycle | Paper | 3.48e-06 | 3.48 | 11.7 |
| 0.001 | surface | Team | 1.19e-05 | 11.86 | 21.2 |
| 0.001 | surface | Paper | 1.14e-05 | 11.41 | 23.1 |
| 0.01 | bicycle | Team | 2.93e-05 | 2.93 | 13.2 |
| 0.01 | bicycle | Paper | 2.96e-05 | 2.96 | 13.1 |
| 0.01 | surface | Team | 4.21e-05 | 4.21 | 24.0 |
| 0.01 | surface | Paper | 3.81e-05 | 3.81 | 26.2 |
| 0.1 | bicycle | Team | 2.11e-04 | 2.11 | 17.1 |
| 0.1 | bicycle | Paper | 2.14e-04 | 2.14 | 17.0 |
| 0.1 | surface | Team | 2.42e-04 | 2.42 | 31.7 |
| 0.1 | surface | Paper | 2.13e-04 | 2.13 | 34.7 |
| 1 | bicycle | Team | 8.88e-04 | 0.89 | 12.0 |
| 1 | bicycle | Paper | 9.13e-04 | 0.91 | 11.9 |
| 1 | surface | Team | 7.57e-04 | 0.76 | 45.1 |
| 1 | surface | Paper | 6.66e-04 | 0.67 | 49.4 |

Paper (Fig. 4): α ≈ 3.1 (bicycle) and 3.8 (surface) in the Trotter regime θ ~ 10⁻².
Floors as θ → 0: bicycle 2.0e-07, surface 8.0e-06 (paper: ~10⁻⁷ vs ~10⁻⁵).
Parallel ladders on one bicycle block (Eq. C2): expected depth for k = 8 is 4.42 levels (paper 4.42), vs 2 per logical on average.

![](fig18.png)

![](fig19.png)
