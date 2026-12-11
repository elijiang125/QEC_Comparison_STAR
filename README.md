# Building STAR · Surface codes and bicycle-chain codes

[![CI](https://github.com/elijiang125/QEC_Comparison_STAR/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/elijiang125/QEC_Comparison_STAR/actions/workflows/ci.yml)
[Full presentation](https://app.udsy.com/building-star/) · [16-slide research brief](https://app.udsy.com/building-star/brief/) · [Primary paper](https://arxiv.org/abs/2606.25011)

How many neutral atoms does it take to simulate 64 interacting spins, and how reliably can those atoms store and rotate the encoded qubits? STAR (Space-Time efficient Analog Rotation) prepares a small rotation on a spare encoded block, checks the state, and teleports the rotation onto the data. We reproduce components of the architecture proposed by Ismail et al. and compare a rotated surface code with a bicycle-chain quantum low-density parity-check (qLDPC) code under a shared noise model.

For the selected codes, the bicycle chain stores the register in **896 atoms**, compared with **10,304** for the surface code. Its modeled serial rotation takes **26.4 ms**, close to the surface estimate of **24.0 ms**. Matching the two architectures at equal logical reliability remains an open measurement. [Hardware accounting](docs/udaya/RESULTS.md) · [Rotation model](docs/magic_states/figures/rus_summary.md)

## Results and evidence

The architecture comparison uses the bicycle `[[56,8,6]]` block and the distance-9 surface patch `[[81,1,9]]`. The three parameters count physical data qubits, encoded logical qubits, and code distance. Atom totals include the check ancillas.

| Quantity | Bicycle chain | Surface code | Evidence |
|---|---:|---:|---|
| Atoms for 64 logical qubits | 896 | 10,304 | [Exact block allocation](docs/udaya/RESULTS.md) |
| Atom-time for one syndrome round | 1,792 atom-ms | 10,304 atom-ms | [Assumed cycles of 2 ms and 1 ms](docs/udaya/ASSUMPTIONS.md) |
| Resource-state initialization probability | 42.6% | 32.6% | [Circuit simulation](docs/magic_states/figures/surface_comparison.md) |
| Magic-state error coefficient C(3), team / paper | 0.67 / 0.68 | 0.89 / 0.79 | [Joint maximum-likelihood fits](docs/magic_states/figures/decoder_comparison.md) |
| Modeled rotation error at θ = 0.01 rad | 2.93 × 10⁻⁵ | 4.21 × 10⁻⁵ | [Repeat-until-success model](docs/magic_states/figures/rus_summary.md) |
| Expected cycles for that rotation | 13.2 | 24.0 | [Repeat-until-success model](docs/magic_states/figures/rus_summary.md) |

The preparation and rotation results use physical noise probability *p* = 0.001. For three rotation groups, the fitted infidelity scales as ε ≈ C(3) p |θ|⁴ᐟ³. Both published coefficients fall inside the team's estimated counting intervals. The gate model imports the paper's logical teleportation-CNOT errors. Transport, atom loss, and a full noisy Ising trajectory are outside this comparison. [Fits and assumptions](docs/magic_states/figures/rus_summary.md) · [Fidelity comparison in the presentation](https://app.udsy.com/building-star/#22)

### Measured memory performance

The completed sweep compares the **six-logical bicycle block** `[[42,6,6]]` with a distance-7 surface patch. The table reports failed shots per million logical-qubit rounds. A shot fails if any logical readout is wrong. We divide the failed-shot fraction by the number of logicals and syndrome rounds.

| Physical noise | Bicycle X | Surface X | Bicycle Z | Surface Z |
|---|---:|---:|---:|---:|
| 0.18% | 7.70 | 17.80 | 5.39 | 15.59 |
| 0.32% | 158.01 | 175.67 | 163.44 | 153.64 |

The bicycle point estimates are lower in both bases at 0.18% noise. At 0.32%, the nominal 95% intervals overlap in both bases. Bicycle sampling stopped at a target of 20 failures per configuration, with up to 23 failures recorded as parallel batches finished. [Counts, intervals, and decoder settings](docs/udaya/presentation/memory/README.md) · [Bicycle CSV](results/memory/bicycle.csv) · [Surface CSV](results/memory/surface.csv)

![Measured X and Z memory errors across physical noise levels and surface-code distances](docs/udaya/presentation/memory/memory_error_by_noise.png)

## Quick start

From a fresh checkout on macOS or Linux, use Python 3.12 and the pinned research environment. The examples below run from the repository root.

```sh
git clone https://github.com/elijiang125/QEC_Comparison_STAR.git
cd QEC_Comparison_STAR
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints-py312.txt -e '.[all]'
python -m qec_star.hardware memory --logical-count 64
```

The hardware command prints a JSON report. Its surface-to-bicycle ratios are **11.5** for memory atoms and **5.75** for atom-time per round at the assumed cycle durations. For core code construction and hardware accounting alone, install with `python -m pip install -c constraints-py312.txt -e .`. The optional extras are `plots` for figures, `nonclifford` for rotation-state circuits, `tesseract` for bicycle memory decoding, and `dev` for pytest.

## Reproduce the analysis

Rebuild the memory table and figures directly from the committed samples. The output goes in a separate directory so the published records remain available for comparison.

```sh
python -m qec_star.simulation.simulate plot \
  results/memory/surface.csv results/memory/bicycle.csv \
  --atoms-p 0.0018 --out build/memory
```

| Analysis | Command |
|---|---|
| Bicycle preparation figures from saved samples | `python -m qec_star.magic_states.appendix_c_figures plot --out build/preparation` |
| Surface and bicycle preparation comparison | `python -m qec_star.magic_states.surface_comparison plot --out build/comparison` |
| Decoder-fit table from saved samples | `python -m qec_star.magic_states.decoder_comparison plot --out build/decoders` |
| Repeat-until-success rotation figures and cost table | `python -m qec_star.magic_states.c4_figures --out build/rotations` |
| Hardware sensitivity figures | `python -m qec_star.hardware figures --out build/hardware` |

To collect independent bicycle samples at the published noise levels, use a fresh CSV. Repeating this command with the same path resumes the run. The recorded sweep took about 8½ hours with 12 workers.

```sh
mkdir -p runs
python -m qec_star.simulation.simulate run \
  --bicycle 3x7 --bicycle-decoder tesseract --p 0.0018 0.0032 \
  --max-errors 20 --workers 12 --out runs/bicycle.csv
```

For a surface sweep, use `--surface 3 5 7` in place of the two bicycle options and choose a separate CSV. The preparation and decoder modules also accept a `run` subcommand for fresh sampling. [Independent surface cross-check](results/adrian/README.md) · [Archived magic-state samples](results/magic_states/)

## Development

```sh
python -m pytest -q           # default suite
python -m pytest -q -m slow   # distance enumeration and sampled suppression checks
```

CI runs both sets of tests on Python 3.12, rebuilds the memory summary from the CSVs, builds the source distribution and wheel, and runs the installed wheel's hardware command. For changes to a numerical claim, include the code configuration, decoder, noise assumptions, and corresponding results file in the pull request. [CI runs](https://github.com/elijiang125/QEC_Comparison_STAR/actions/workflows/ci.yml)

| Location | Contents |
|---|---|
| [qec_codes](src/qec_star/qec_codes/) | Code construction, logical operators, layouts, and syndrome circuits |
| [hardware](src/qec_star/hardware/) | Atom allocation, timing, noise profiles, and decoder validation |
| [simulation](src/qec_star/simulation/) | Surface and bicycle memory sampling and plotting |
| [magic_states](src/qec_star/magic_states/) | State preparation, fidelity estimation, gate teleportation costs, and workload models |
| [results](results/) and [docs](docs/) | Raw samples, scientific figures, and analysis |
| [Full deck source](https://github.com/elijiang125/QEC_Comparison_STAR/tree/slide/presentation) and [brief source](https://github.com/udsy19/building-star/tree/main/brief) | Editable sources for the two published presentations |

## Team and citation

EE6887, Columbia University. Epameinondas Douros developed the bicycle codes and circuits and compared magic states. Harman developed the surface-code circuits. Elizabeth Jiang developed the STAR injection and preparation models. Udaya Tejas analyzed hardware noise, timing, and resources and ran the final bicycle memory sweep. Adrian (pumaelliot) developed the simulation pipeline and independently sampled surface memory.

The architecture and paper reference values come from Refaat Ismail et al., *Fast and Parallel High-Rate STAR Architecture for Megaquop Quantum Simulation* (2026). When citing a team result, include the repository commit and the linked data or report for that result. [Primary paper, arXiv:2606.25011v1](https://arxiv.org/abs/2606.25011v1)
