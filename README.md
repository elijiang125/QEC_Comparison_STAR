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
| Logical error at equal atoms (memory) | not run yet | not run yet | `qec_star.simulation.simulate` |

Bicycle results are for ℓ = 4, m = 7 ([[56, 8, 6]]); surface results for d = 9. The R_Z gate
uses the paper's teleportation-CNOT errors (10⁻⁷ and 4×10⁻⁶), which we do not simulate.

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
results/            raw sweep records (.jsonl), appended and resumed by the `run` commands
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

`clifft` simulates the non-Clifford magic-state circuits; `tesseract-decoder` is only needed
for `hardware validate`.

## Reproduce

| What | Command | Time (8 workers) |
|---|---|---|
| Figs. 12-15, 17 (bicycle chain) | `python -m qec_star.magic_states.appendix_c_figures run` then `... plot` | ~30 min |
| Surface vs bicycle magic states | `python -m qec_star.magic_states.surface_comparison run` then `... plot` | ~12 min |
| BP+OSD vs MLE | `python -m qec_star.magic_states.decoder_comparison run` then `... plot` | ~40 min |
| Figs. 18-19, RUS gate | `python -m qec_star.magic_states.c4_figures` | seconds |
| Atom and timing accounting | `python -m qec_star.hardware --logical-count 64` | seconds |
| Memory curves, surface (proposal Q1) | `python -m qec_star.simulation.simulate run --surface --p ... --out results/memory/surface.csv` | minutes; Elizabeth's run is in `results/memory/surface.csv` (used by the analysis), Adrian's independent check in `results/adrian/` |
| Memory curves, bicycle (proposal Q1) | `python -m qec_star.simulation.simulate run --bicycle 3x7 --bicycle-decoder tesseract --p 1.8e-3 3.2e-3 --max-errors 20 --workers 12 --out results/memory/bicycle.csv` | hours; see below |

Results are already in `results/`, so the `plot` commands work without rerunning.

## Open items

- **Memory sweep.** The surface code is done: Elizabeth's run in `results/memory/surface.csv`, which
  Adrian's independent run in `results/adrian/` agrees with (`results/adrian/README.md`). The bicycle codes need
  `--bicycle-decoder tesseract` (macOS/Linux; `pip install -e '.[tesseract]'`): BP+OSD (order 10)
  takes ~40 s per shot for [[42,6,6]] at p = 10⁻³ and ~3 min for [[66,6,8]], against ~1.3 s with
  Tesseract, and failures there are ~1 in 10⁴ shots. The command above samples p = 1.8×10⁻³ and
  3.2×10⁻³, where failures are more common; `magic_states/measure.memory_rate` can fit through them
  to p = 10⁻³, as `simulation/objectives.py` does for surface d = 9 (objectives.py still uses the
  paper's value for the bicycle chain). Adding `--p 1e-3` measures that point directly but takes
  much longer. Results save as they come in; rerunning the same command resumes.
- **Surface C(3)** is 13% above the paper with every decoder, so the gap is in the circuit
  (likely the TMR ladder construction), not the decoder.
- C(4)-C(7) for the bicycle chain were fitted with BP+OSD; rerunning with `decoder="mle_joint"`
  should bring them toward the paper, as it did for C(3).

## Team

Bicycle-chain codes and circuits, magic-state comparison: Epameinondas Douros.
Surface code: Harman. STAR injection model and Fig. 11 preparation: Elizabeth Jiang.
Hardware noise, timing and resources: Udaya Tejas. Simulation pipeline: pumaelliot.
