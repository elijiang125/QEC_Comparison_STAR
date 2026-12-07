# Adrian's surface-code memory sweep

An independent run of the memory pipeline (`qec_star.simulation.simulate`) on the surface code,
kept as a cross-check and backup of Elizabeth's run.

**The analysis does not use these results.** `simulation/objectives.py` reads only `results/memory/`,
which holds Elizabeth's run. This folder is kept apart on purpose, so it cannot change her numbers.

| | This folder (Adrian) | `results/memory/surface.csv` (Elizabeth, commit `d2ac475`) |
|---|---|---|
| Distances | 3, 5, 7 | 3, 5, 7, 9 |
| p | 1e-3, 2e-3, 3e-3, 5e-3, 7e-3 | 7e-4, 1e-3, 1.8e-3, 3.2e-3, 5e-3 (d = 9 from 1.8e-3) |
| Bases | X and Z | X and Z |
| Decoder | PyMatching | PyMatching |
| Points | 30 | 36 |

## Agreement

Both runs sampled 12 of the same points (d = 3, 5, 7; p = 1e-3 and 5e-3; X and Z). At all 12 the
95% Wilson intervals of the two runs overlap. The ratio of the two estimates ranges from 0.87 to 1.36;
with about 100 failures per point, each estimate is uncertain by about ±20%, so a spread of this size
is expected.

## How it was made

- 2026-12-06, Windows 11, 4 worker processes.
- Code: `main` at `ecd3f0e`. Later commits do not change the surface-code circuits or tasks.
- Packages: stim 1.16.0, sinter 1.16.0, PyMatching 2.4.0.
- Command (originally written to `results/sim/surface.csv`, then moved here):

  ```
  python -m qec_star.simulation.simulate run --surface 3 5 7 --p 1e-3 2e-3 3e-3 5e-3 7e-3 \
      --max-shots 10000000 --max-errors 100 --workers 4 --out results/adrian/surface.csv
  ```

- Each point stopped at 100 failures or 10,000,000 shots, whichever came first. All 30 points reached
  100 failures.

## Figures

`docs/adrian/curves.png`, `docs/adrian/error_vs_qubits.png` and the table `docs/adrian/summary.md`.
To regenerate them:

```
python -m qec_star.simulation.simulate plot results/adrian/surface.csv --out docs/adrian
```
