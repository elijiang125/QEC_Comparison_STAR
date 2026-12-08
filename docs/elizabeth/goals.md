## Goal 1 (p = 10⁻³)

| code | physical qubits per logical | per logical per round | source |
|---|---|---|---|
| surface d = 3 | 17 | 5.12e-04 | measured |
| surface d = 5 | 49 | 3.91e-05 | measured |
| surface d = 7 | 97 | 2.65e-06 | measured |
| surface d = 9 | 161 | 2.11e-07 | fit A p^5.12 over p = 0.0018, 0.0032, 0.005 |

The completed [[42,6,6]] sweep sampled p = 0.0018 and 0.0032. See the [measured memory comparisons](../udaya/presentation/memory/README.md). The Appendix C.4 value for [[56,8,6]] describes a transversal CNOT.

## Goal 2

| code | d | logical | physical | logical per physical |
|---|---|---|---|---|
| surface d = 3 | 3 | 1 | 17 | 0.0588 |
| surface d = 5 | 5 | 1 | 49 | 0.0204 |
| surface d = 7 | 7 | 1 | 97 | 0.0103 |
| surface d = 9 | 9 | 1 | 161 | 0.0062 |
| surface d = 11 | 11 | 1 | 241 | 0.0041 |
| bicycle [[42,6,6]] | 6 | 6 | 84 | 0.0714 |
| bicycle [[56,8,6]] | 6 | 8 | 112 | 0.0714 |
| bicycle [[66,6,8]] | 8 | 6 | 132 | 0.0455 |
| bicycle [[78,6,10]] | 10 | 6 | 156 | 0.0385 |
