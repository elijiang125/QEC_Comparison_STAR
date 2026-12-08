# QEC_Comparison_STAR

Surface code vs bicycle-chain qLDPC codes on the STAR architecture for neutral atoms.
We rebuild the codes, circuits and magic-state layer of *Fast and Parallel High-Rate STAR
Architecture for Megaquop Quantum Simulation* (arXiv:2606.25011) and compare the two codes
with the same noise model.

## Results so far (p = 10⁻³)

| Question | Bicycle chain | Surface code | Where |
|---|---|---|---|
| Atoms for 64 logical qubits | **896** | 10,304 | `docs/udaya/RESULTS.md` |
| Magic-state error, C(3) in ε = C p θ^{4/3} (ours / paper) | 0.67 / 0.68 | 0.89 / 0.79 | `docs/magic_states/figures/decoder_comparison.md` |
| Preparation success p_init (ours / paper) | 0.426 / 0.429 | 0.326 / 0.297 | `docs/magic_states/figures/surface_comparison.md` |
| Full R_Z gate at θ = 10⁻²: error, syndrome cycles | 2.9×10⁻⁵, **13** | 4.2×10⁻⁵, 24 | `docs/magic_states/figures/rus_summary.md` |
| Lowest R_Z error at small θ | **~10⁻⁷** | ~10⁻⁵ | same |

Bicycle results are for ℓ = 4, m = 7 ([[56, 8, 6]]); surface results for d = 9. The R_Z gate
uses the paper's teleportation-CNOT errors (10⁻⁷ and 4×10⁻⁶), which we do not simulate.

## Completed memory sweep

Udaya sampled X and Z memory for the [[42,6,6]] bicycle block at two physical error probabilities.
The entries below give failures per million logical-qubit rounds. Each failed shot counts once if any
logical readout is wrong. The surface reference uses the team’s distance-7 patch and PyMatching.

| Physical noise | Bicycle X | Surface X | Bicycle Z | Surface Z |
|---|---:|---:|---:|---:|
| 0.18% | 7.70 | 17.80 | 5.39 | 15.59 |
| 0.32% | 158.01 | 175.67 | 163.44 | 153.64 |

At 0.32% the nominal 95% intervals overlap in each basis. At 0.18% both bicycle point estimates
are lower. Each bicycle configuration stopped after reaching 20 failures, with up to 23 observed
as parallel batches finished. Matched reliability for the larger [[56,8,6]] STAR block remains open.
[Counts, intervals and figures](docs/udaya/presentation/memory/README.md) · [Raw bicycle CSV](results/memory/bicycle.csv)

## Layout

```
src/qec_star/
  gf2.py            linear algebra over GF(2)
  qec_codes/        the two codes: codes, layout, circuits (bicycle chain), surface (rotated surface code)
  magic_states/     the STAR layer
    star.py                       injection model (Eqs. C4-C9)
    resource_state_preparation.py Fig. 11 preparation, bicycle chain
    surface_star.py               the same preparation for the surface code
    noisy_tmr.py                  noise on the TMR rotation and the codespace projection
    fidelity_estimator.py         Fig. 10 estimator, bicycle chain
    surface_fidelity_estimator.py Fig. 10 estimator, surface code
    decoders.py                   BP+OSD, exact MLE and joint MLE readout decoders
    rus.py                        repeat-until-success R_Z gate model (App. C.4)
    appendix_c_figures.py, surface_comparison.py, decoder_comparison.py, c4_figures.py
                                  sweeps and figures (each has `run` and/or `plot`)
  hardware/         noise profiles, timing, scenarios, atom accounting, validation runs
  simulation/       simulate.py: noisy memory sweeps for both codes
tests/              pytest suite (one file per module)
results/            raw sweep records (.jsonl and sinter .csv), appended and resumed by the `run` commands
docs/               figures and write-ups: magic_states/figures, udaya/
```

The old flat imports (`qec_star.codes`, `qec_star.star`, `qec_star.surface_star`, ...) still
work: each is a stub that points to the module's new home.

## Install and test

```
python -m pip install -e '.[all]'     # or '.[dev,nonclifford]' for the minimum to run the tests
python -m pytest -q                   # fast suite
python -m pytest -q -m slow           # brute-force distance checks
```

`clifft` simulates the non-Clifford magic-state circuits; `tesseract-decoder` is needed
for Tesseract validation and bicycle memory sampling. The saved results can be plotted without it.

## Reproduce

| What | Command | Time (8 workers) |
|---|---|---|
| Figs. 12-15, 17 (bicycle chain) | `python -m qec_star.magic_states.appendix_c_figures run` then `... plot` | ~30 min |
| Surface vs bicycle magic states | `python -m qec_star.magic_states.surface_comparison run` then `... plot` | ~12 min |
| BP+OSD vs MLE | `python -m qec_star.magic_states.decoder_comparison run` then `... plot` | ~40 min |
| Figs. 18-19, RUS gate | `python -m qec_star.magic_states.c4_figures` | seconds |
| Atom and timing accounting | `python -m qec_star.hardware --logical-count 64` | seconds |
| Memory curves, surface (proposal Q1) | `python -m qec_star.simulation.simulate run --surface --p ... --out results/memory/surface.csv` | minutes; Elizabeth's run is in `results/memory/surface.csv` (used by the analysis), Adrian's independent check in `results/adrian/` |
| Memory curves, bicycle (proposal Q1) | `python -m qec_star.simulation.simulate run --bicycle 3x7 --bicycle-decoder tesseract --p 1.8e-3 3.2e-3 --max-errors 20 --workers 12 --out results/memory/bicycle.csv` | ~8½ hours for the recorded 12-worker run |

To regenerate the combined [memory table](docs/sim/summary.md) and plots from the saved samples:

```sh
python -m qec_star.simulation.simulate plot results/memory/surface.csv results/memory/bicycle.csv --atoms-p 0.0018 --out docs/sim
```

## Open items

- **Memory at the STAR operating point.** The completed two-noise sweep uses [[42,6,6]].
  A comparison at matched reliability still needs data for the [[56,8,6]] architecture.
  The team’s separate fixed-shot pilot covers [[42,6,6]] at p = 0.001. [Pilot measurements](results/udaya/validation_tesseract.jsonl)
- **Surface C(3)** is 13% above the paper with every decoder, so the gap is in the circuit
  (likely the TMR ladder construction), not the decoder.
- C(4)-C(7) for the bicycle chain were fitted with BP+OSD; rerunning with `decoder="mle_joint"`
  should bring them toward the paper, as it did for C(3).

## Team

Bicycle-chain codes and circuits, magic-state comparison: Epameinondas Douros.
Surface code: Harman. STAR injection model and Fig. 11 preparation: Elizabeth Jiang.
Hardware noise, timing and resources: Udaya Tejas. Simulation pipeline: pumaelliot.
