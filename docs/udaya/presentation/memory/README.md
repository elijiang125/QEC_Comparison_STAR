# Bicycle memory sweep on Udaya’s Mac

The merged memory pipeline at commit `79df6b4` ran the [[42,6,6]] code for 18 rounds in X and Z memory. Tesseract used beam 5 and a 200,000-entry priority queue limit. Each configuration requested 20 failures or one million shots. With parallel sampling, final counts can exceed the stopping target.

A shot fails when the decoder predicts any of the six logical observables incorrectly. The per-logical, per-round estimate is failures / (shots × 6 × 18). Wilson intervals are nominal under failure-count stopping. The main STAR comparison uses a larger [[56,8,6]] block. Its matched-reliability memory performance remains open.

| code | basis | p | rounds | decoder | failures / shots | per shot (95%) | per logical per round (95%) |
|---|---|---|---|---|---|---|---|
| bicycle [[42,6,6]] | X | 0.0018 | 18 | tesseract_beam5 | 20 / 24,036 | 8.32e-04 (5.4e-04 to 1.3e-03) | 7.70e-06 (5.0e-06 to 1.2e-05) |
| bicycle [[42,6,6]] | X | 0.0032 | 18 | tesseract_beam5 | 20 / 1,172 | 1.71e-02 (1.1e-02 to 2.6e-02) | 1.58e-04 (1.0e-04 to 2.4e-04) |
| bicycle [[42,6,6]] | Z | 0.0018 | 18 | tesseract_beam5 | 20 / 34,350 | 5.82e-04 (3.8e-04 to 9.0e-04) | 5.39e-06 (3.5e-06 to 8.3e-06) |
| bicycle [[42,6,6]] | Z | 0.0032 | 18 | tesseract_beam5 | 23 / 1,303 | 1.77e-02 (1.2e-02 to 2.6e-02) | 1.63e-04 (1.1e-04 to 2.4e-04) |

The comparison figures use the team’s [surface sweep](../../../../results/memory/surface.csv) with PyMatching at the same physical error probabilities. Each surface patch encodes one logical qubit and runs for three times its distance in rounds. Counts for the bicycle run are in [bicycle.csv](../../../../results/memory/bicycle.csv).

![Memory errors at two noise levels](memory_error_by_noise.png)

![Memory error against atoms per logical at p = 0.0018](memory_error_by_atoms_p0.0018.png)

![Memory error against atoms per logical at p = 0.0032](memory_error_by_atoms_p0.0032.png)

## Reproduce

Use a fresh output path for independent samples. Reusing the original path resumes the saved tasks.

```sh
python -m qec_star.simulation.simulate run --bicycle 3x7 --bicycle-decoder tesseract --p 1.8e-3 3.2e-3 --max-errors 20 --workers 12 --out results/memory/bicycle.csv
```

Software used: stim 1.16.0, sinter 1.16.0, tesseract-decoder 0.1.1.dev20261117025421.
