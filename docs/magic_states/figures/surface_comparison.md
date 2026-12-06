# Surface code (d = 9) vs bicycle-chain code (ℓ = 4, m = 7): STAR resource states

Both codes go through the same Fig. 10 estimator: noisy TMR ladder, noisy codespace projection,
noiseless ideal block and readout, BP+OSD decoding. Surface: `qec_star.magic_states.surface_comparison`;
bicycle: `qec_star.magic_states.appendix_c_figures`.

## C(M): ε = C(M) · p · θ^{2(1−1/M)}, fitted on θ/π ≤ 1/16

| M | surface ours | surface paper | bicycle ours | bicycle paper |
|---|---|---|---|---|
| 1 | 0.64 | – | 0.45 | 0.47 |
| 2 | 0.93 | – | 0.53 | 0.50 |
| 3 | 0.92 | 0.79 | 0.84 | 0.68 |
| 4 | 2.26 | – | 2.06 | 1.66 |
| 5 | 1.98 | – | 4.03 | 2.95 |
| 6 | 5.86 | – | 6.17 | 5.28 |
| 7 | 5.52 | – | 8.47 | 6.79 |

![](compare_eps.png)

![](surface_fig12.png)

## p_init (acceptance / p_TMR, M = 3, θ/π ∈ {1/8, 1/16, 1/32})

| code | p | ours | paper | ratio |
|---|---|---|---|---|
| surface d = 9 | 0.0007 | 0.4566 | 0.4272 | 1.07 |
| surface d = 9 | 0.001 | 0.3264 | 0.2967 | 1.10 |
| surface d = 9 | 0.002 | 0.1064 | 0.0880 | 1.21 |
| surface d = 9 | 0.003 | 0.0348 | 0.0261 | 1.33 |
| surface d = 9 | 0.005 | 0.0037 | 0.0023 | 1.62 |
| bicycle ℓ = 4 | 0.0007 | 0.5497 | 0.5534 | 0.99 |
| bicycle ℓ = 4 | 0.001 | 0.4257 | 0.4294 | 0.99 |
| bicycle ℓ = 4 | 0.002 | 0.1806 | 0.1844 | 0.98 |
| bicycle ℓ = 4 | 0.003 | 0.0770 | 0.0792 | 0.97 |
| bicycle ℓ = 4 | 0.005 | 0.0140 | 0.0146 | 0.96 |

![](compare_pinit.png)

## Surface code vs distance (M = 3, p = 10⁻³)

| d | atoms | C(3) ours | errors / kept | p_init ours | p_init paper |
|---|---|---|---|---|---|
| 5 | 49 | 1.45 | 219/1561865 | 0.7240 | 0.6873 |
| 7 | 97 | 1.09 | 202/1899967 | 0.5157 | 0.4795 |
| 9 | 161 | 0.92 | 366/14095690 | 0.3262 | 0.2967 |
| 11 | 241 | 0.81 | 166/2229996 | 0.1834 | 0.1628 |

## Per-attempt yield at θ = π/16, M = 3, p = 10⁻³

N = logicals rotated per attempt; success = p_init · p_TMR^N (p_init simulated);
yield = N · success / SE cycles per attempt (accepted resource states per syndrome cycle,
before the Fig. 10 cancel branch). ε: from our fitted C(3), paper value in brackets.

| code | atoms | k | N | cycles | p_init | success | states / cycle | per 1000 atoms | ε |
|---|---|---|---|---|---|---|---|---|---|
| surface d = 9 | 161 | 1 | 1 | 3 | 0.326 | 0.185 | 0.062 | 0.38 | 1.0e-04 (9.0e-05) |
| bicycle ℓ = 4 | 112 | 8 | 1 | 2 | 0.426 | 0.241 | 0.120 | 1.07 | 9.6e-05 (7.8e-05) |
| bicycle ℓ = 4 | 112 | 8 | 2 | 2 | 0.426 | 0.136 | 0.136 | 1.21 | 9.6e-05 (7.8e-05) |
| bicycle ℓ = 4 | 112 | 8 | 8 | 2 | 0.426 | 0.004 | 0.018 | 0.16 | 9.6e-05 (7.8e-05) |
