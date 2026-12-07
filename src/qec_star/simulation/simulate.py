"""Noisy memory sweeps: logical-error-rate curves for both codes.

This is the step the other modules hand off to. `circuits.py` (bicycle chain)
and `surface.py` (rotated surface code) build noiseless memory experiments,
and `hardware/noise.py` adds the paper's circuit-level noise. This module
decodes the noisy circuits with sinter and turns the counts into the numbers
the proposal plots: the surface-code curves (proposal item 2c), the
bicycle-chain curves (3d), and logical error against physical qubits (5a).

Benchmark conventions (proposal item 1). They are all set in this file:

  noise      NoiseProfile.paper(p): uniform circuit-level depolarizing noise,
             identical for both codes (items 1a, 1e). The circuits are byte for
             byte the ones behind the records in results/udaya/.
  rounds     3 x code distance, as in the paper (18 rounds for d = 6).
  bases      X and Z memory, reported separately.
  failure    a shot fails if ANY logical observable is decoded wrongly.
  per round  failure rate / (k x rounds): the paper's "LER/(N r)" (Fig. 8),
             i.e. error per logical qubit per round. To first order in the
             rate it equals the exact per-round rate, and it assumes nothing
             about how the k logical qubits of one block are correlated.
  decoders   PyMatching for the surface code. For the bicycle chain, BP+OSD
             (item 3c) with the settings that passed the low-weight fault
             check in docs/udaya/VALIDATION.md (BP+OSD-0 failed it), or, with
             --bicycle-decoder tesseract, Tesseract with the settings validated
             there. On the 18-round [[42,6,6]] circuit at p = 1e-3, BP+OSD at
             these settings takes ~40 s per shot on one core and Tesseract
             ~1.3 s, so Tesseract is the practical choice for sweeps. It needs
             `pip install tesseract-decoder`, which has no Windows build. The
             decoder is recorded in every result row and named in the figures
             (item 1d).
  atoms      data qubits + one ancilla per check, in whole blocks (item 1c).

Usage
-----
    python -m qec_star.simulation.simulate run --surface --p 7e-4 1e-3 1.8e-3 3.2e-3 5e-3 --out results/memory/surface.csv
    python -m qec_star.simulation.simulate run --bicycle 3x7 --bicycle-decoder tesseract \
        --p 1.8e-3 3.2e-3 --max-errors 20 --workers 12 --out results/memory/bicycle.csv
    python -m qec_star.simulation.simulate summary results/memory/surface.csv results/memory/bicycle.csv
    python -m qec_star.simulation.simulate plot results/memory/surface.csv results/memory/bicycle.csv --out docs/sim

results/memory/ holds the team's memory results; simulation/objectives.py
reads results/memory/surface.csv (and still uses the paper's value for the
bicycle chain). Its rate function, magic_states/measure.memory_rate, uses a p
only when both bases have at least 20 failures there, and fits A p^b through
the sampled p values when p = 1e-3 itself was not sampled.

`--surface` and `--bicycle` take optional sizes (`--surface 3 5 7`,
`--bicycle 3x7 3x11`); without sizes they use the defaults below.

Each point stops at --max-errors failures or --max-shots shots, whichever
comes first. Stopping on a failure count biases the estimate upward by about
1% at 100 failures and makes the Wilson interval nominal
(results/udaya/README.md); --fixed-shots samples exactly --max-shots instead.
The CSV is sinter's own format. Rerunning with the same --out resumes from it,
and the new shots are fresh random samples, so the counts add up honestly.
"""
import argparse
import math
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from ..hardware.experiments import DECODERS, Cell, dem_logical_collisions, wilson_interval
from ..hardware.models import NoiseProfile
from ..hardware.resources import bicycle_block, surface_block

# Code distances stated by the paper (Table 1 and App. B.1). The distance of
# [[42,6,6]] is also checked by brute force in tests/test_codes.py (pytest -m slow).
BICYCLE_DISTANCE = {(3, 7): 6, (4, 7): 6, (3, 11): 8, (3, 13): 10}

DEFAULT_SURFACE = (3, 5, 7)               # proposal item 2a
DEFAULT_BICYCLE = ((3, 7), (3, 11))       # item 3d: [[42,6,6]] and [[66,6,8]], d = 6 and 8
ROUNDS_PER_DISTANCE = 3
BASES = ("Z", "X")

# BP+OSD with literature-strength settings: min-sum BP for up to 10,000
# iterations, then OSD-CS of order 10. These are the settings that corrected
# all sampled double faults on the bicycle circuit (docs/udaya/VALIDATION.md).
BPOSD = "bposd_osdcs10"
BPOSD_SETTINGS = {"max_iter": 10_000, "bp_method": "ms", "ms_scaling_factor": 0.625,
                  "schedule": "parallel", "osd_method": "osd_cs", "osd_order": 10}

# Tesseract with the settings of the validated runs (hardware/experiments.py,
# docs/udaya/VALIDATION.md): beam 5, a heuristic. Optional dependency.
TESSERACT_SETTINGS = {k: v for k, v in DECODERS["tesseract"].items() if k != "name"}
TESSERACT = f"tesseract_beam{TESSERACT_SETTINGS['det_beam']}"

BICYCLE_DECODERS = {"bposd": BPOSD, "tesseract": TESSERACT}     # --bicycle-decoder choices
DECODER_LABEL = {"pymatching": "PyMatching", BPOSD: "BP+OSD", TESSERACT: "Tesseract"}


# ---------------------------------------------------------------------------
# The codes being compared
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Code:
    """One code of the comparison: Code("surface", (d,)) or Code("bicycle", (l, m))."""
    family: str
    params: tuple

    def __post_init__(self):
        object.__setattr__(self, "params", tuple(self.params))
        if self.family == "surface":
            if len(self.params) != 1:
                raise ValueError("a surface code is given by its distance: Code('surface', (d,))")
            surface_block(*self.params)       # rejects even or too-small distances
        elif self.family == "bicycle":
            if self.params not in BICYCLE_DISTANCE:
                raise ValueError(f"no known distance for bicycle chain {self.params}; "
                                 f"known sizes (l, m): {sorted(BICYCLE_DISTANCE)}")
        else:
            raise ValueError(f"family must be 'surface' or 'bicycle', got {self.family!r}")

    @classmethod
    def parse(cls, family: str, text: str) -> "Code":
        """'5' -> surface d = 5; '3x7' -> bicycle chain with l = 3, m = 7."""
        return cls(family, tuple(int(v) for v in text.lower().split("x")))

    @cached_property
    def block(self):
        """Atom accounting from the team's resource module (k from the parity-check matrices)."""
        return surface_block(*self.params) if self.family == "surface" else bicycle_block(*self.params)

    @property
    def distance(self) -> int:
        return self.params[0] if self.family == "surface" else BICYCLE_DISTANCE[self.params]

    @property
    def k(self) -> int:
        return self.block.logical

    @property
    def atoms(self) -> int:
        return self.block.physical

    @property
    def name(self) -> str:
        if self.family == "surface":
            return f"surface d={self.distance}"
        return f"bicycle [[{self.block.data},{self.k},{self.distance}]]"

    @property
    def short_name(self) -> str:
        return f"d={self.distance}" if self.family == "surface" else self.name.split(" ", 1)[1]

    @property
    def default_rounds(self) -> int:
        return ROUNDS_PER_DISTANCE * self.distance

    @property
    def decoder(self) -> str:
        return "pymatching" if self.family == "surface" else BPOSD


# ---------------------------------------------------------------------------
# Circuits and sinter tasks
# ---------------------------------------------------------------------------

def noisy_memory(code: Code, basis: str, p: float, rounds: int = None):
    """The team's memory circuit for `code` with the paper's noise at strength p."""
    rounds = code.default_rounds if rounds is None else rounds
    cell = Cell("sim", code.family, code.params, basis, rounds, NoiseProfile.paper(p), f"uniform/p{p:g}")
    return cell.noisy_circuit()


def metadata(code: Code, basis: str, p: float, rounds: int) -> dict:
    """What is stored with every result row (sinter keeps it in the CSV)."""
    return {"family": code.family, "code": code.name, "params": list(code.params),
            "distance": code.distance, "k": code.k, "atoms": code.atoms,
            "basis": basis, "rounds": rounds, "p": p, "noise": "paper uniform depolarizing"}


def make_task(code: Code, basis: str, p: float, rounds: int = None, decoder: str = None):
    """One sinter task: noisy circuit, its error model, and the decoder (default: the code's)."""
    import sinter
    if not 0 < p < 1:
        raise ValueError("p must be strictly between 0 and 1")
    decoder = code.decoder if decoder is None else decoder
    if decoder not in DECODER_LABEL:
        raise ValueError(f"unknown decoder {decoder!r}; known: {sorted(DECODER_LABEL)}")
    rounds = code.default_rounds if rounds is None else rounds
    circuit = noisy_memory(code, basis, p, rounds)
    # PyMatching needs each error split into graph edges; BP+OSD and Tesseract take hyperedges whole.
    dem = circuit.detector_error_model(decompose_errors=decoder == "pymatching")
    if dem_logical_collisions(dem):
        raise ValueError(f"{code.name}, {basis} basis: error mechanisms with the same detectors have "
                         "different logical effects, and the decoder would merge them")
    return sinter.Task(circuit=circuit, detector_error_model=dem, decoder=decoder,
                       json_metadata=metadata(code, basis, p, rounds))


def make_tasks(codes, ps, bases=BASES, rounds: int = None, bicycle_decoder: str = BPOSD) -> list:
    """Every code x basis x p. Surface codes use PyMatching; bicycle chains use `bicycle_decoder`."""
    return [make_task(code, basis, p, rounds, bicycle_decoder if code.family == "bicycle" else None)
            for code in codes for basis in bases for p in ps]


def collect(tasks, out_csv, *, workers: int, max_shots: int, max_errors, print_progress=False):
    """Sample and decode; results are appended to (and resumed from) the sinter CSV at out_csv."""
    import sinter
    from ldpc.sinter_decoders import SinterBpOsdDecoder
    from .tesseract_sinter import TesseractDecoder, require_tesseract
    if any(task.decoder == TESSERACT for task in tasks):
        require_tesseract()                   # fail here, not inside every worker process
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    return sinter.collect(num_workers=workers, tasks=tasks, max_shots=max_shots, max_errors=max_errors,
                          custom_decoders={BPOSD: SinterBpOsdDecoder(**BPOSD_SETTINGS),
                                           TESSERACT: TesseractDecoder(**TESSERACT_SETTINGS)},
                          save_resume_filepath=out_csv, print_progress=print_progress)


# ---------------------------------------------------------------------------
# From counts to the proposal's numbers
# ---------------------------------------------------------------------------

def per_logical_per_round(shot_rate: float, k: int, rounds: int) -> float:
    """The paper's normalization LER / (k * rounds): error per logical qubit per round."""
    if not 0 <= shot_rate <= 1 or k < 1 or rounds < 1:
        raise ValueError("need 0 <= shot_rate <= 1, k >= 1 and rounds >= 1")
    return shot_rate / (k * rounds)


@dataclass(frozen=True)
class Point:
    """One sampled configuration."""
    family: str
    code: str
    short_name: str
    distance: int
    k: int
    atoms: int
    basis: str
    rounds: int
    p: float
    decoder: str
    shots: int
    errors: int
    seconds: float

    @property
    def shot_rate(self) -> float:
        return self.errors / self.shots

    @property
    def shot_interval(self) -> tuple:
        return wilson_interval(self.errors, self.shots)

    @property
    def per_round(self) -> float:
        return per_logical_per_round(self.shot_rate, self.k, self.rounds)

    @property
    def per_round_interval(self) -> tuple:
        return tuple(per_logical_per_round(x, self.k, self.rounds) for x in self.shot_interval)

    @property
    def atoms_per_logical(self) -> float:
        return self.atoms / self.k


def summarize(stats) -> list:
    """sinter TaskStats -> Points: surface codes first, then by distance, basis and p."""
    points = []
    for s in stats:
        shots = s.shots - s.discards
        if shots <= 0:
            continue
        m = s.json_metadata
        code = Code(m["family"], tuple(m["params"]))
        points.append(Point(m["family"], m["code"], code.short_name, m["distance"], m["k"], m["atoms"],
                            m["basis"], m["rounds"], m["p"], s.decoder, shots, s.errors, s.seconds))
    return sorted(points, key=lambda q: (q.family != "surface", q.distance, q.code, q.basis, q.p))


def load(paths) -> list:
    import sinter
    return summarize(sinter.read_stats_from_csv_files(*paths))


def table(points) -> str:
    """Markdown table of every point (the table view behind the figures)."""
    rows = ["| code | basis | p | rounds | decoder | failures / shots | per shot (95%) | "
            "per logical per round (95%) |", "|---|---|---|---|---|---|---|---|"]
    for q in points:
        (lo, hi), (rlo, rhi) = q.shot_interval, q.per_round_interval
        rows.append(f"| {q.code} | {q.basis} | {q.p:g} | {q.rounds} | {q.decoder} | {q.errors:,} / {q.shots:,} "
                    f"| {q.shot_rate:.2e} ({lo:.1e} to {hi:.1e}) | {q.per_round:.2e} ({rlo:.1e} to {rhi:.1e}) |")
    return "\n".join(rows)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

# Categorical slots 1 and 2 of the palette in hardware/figures.py, one per code
# family (validated for colour-vision deficiency). Codes within a family are
# told apart by direct labels, so identity never rests on colour alone.
FAMILY_STYLE = {"surface": ("#257de0", "o", "-", "surface code"),
                "bicycle": ("#f47230", "s", "--", "bicycle chain")}
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
NOTE = ("Rounds = 3 x distance. Bars: 95% Wilson intervals. "
        "Hollow triangles: no failures seen (95% upper bound).")


def _style(ax, xlabel, ylabel, title):
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.set_title(title, color=INK, loc="left", fontsize=10)
    ax.grid(True, which="major", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, which="both")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)


def _draw(ax, x, q, family):
    """One point: an error bar where failures were seen, an upper-bound triangle where not."""
    colour, marker, _, _ = FAMILY_STYLE[family]
    lo, hi = q.per_round_interval
    if q.errors:
        ax.errorbar([x], [q.per_round], yerr=[[q.per_round - lo], [hi - q.per_round]], color=colour,
                    marker=marker, markersize=6, capsize=2, elinewidth=1, linestyle="none")
    else:
        ax.scatter([x], [hi], marker="v", s=40, facecolors="none", edgecolors=colour, linewidths=1.5)


def legend_label(family: str, decoders) -> str:
    """'bicycle chain (Tesseract)': the family and the decoder(s) its points were decoded with."""
    names = ", ".join(sorted({DECODER_LABEL.get(d, d) for d in decoders}))
    return f"{FAMILY_STYLE[family][3]} ({names})"


def _point_label(q, points) -> str:
    """The code's short name, plus its decoder when the same code was decoded more than one way."""
    if len({r.decoder for r in points if r.code == q.code}) > 1:
        return f"{q.short_name} ({DECODER_LABEL.get(q.decoder, q.decoder)})"
    return q.short_name


def _legend(ax, points):
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=FAMILY_STYLE[f][0], marker=FAMILY_STYLE[f][1], linestyle=FAMILY_STYLE[f][2],
                      linewidth=2, label=legend_label(f, [q.decoder for q in points if q.family == f]))
               for f in ("surface", "bicycle") if any(q.family == f for q in points)]
    ax.legend(handles=handles, frameon=False, labelcolor=INK, fontsize=8, loc="best")


def _x_ticks_at(ax, values):
    """Label the log x-axis at exactly the sampled values (log ticks alone collide or say too little)."""
    from matplotlib.ticker import NullFormatter
    values = sorted(set(values))
    if values:
        ax.set_xticks(values, [f"{v:g}" for v in values], fontsize=8)
    ax.xaxis.set_minor_formatter(NullFormatter())


def plot_curves(points, path):
    """Error per logical qubit per round against p, one line per code (items 2c, 3d)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3), sharey=True)
    for ax, basis in zip(axes, BASES):
        mine = [q for q in points if q.basis == basis]
        for code, decoder in dict.fromkeys((q.code, q.decoder) for q in mine):
            series = sorted((q for q in mine if q.code == code and q.decoder == decoder), key=lambda q: q.p)
            colour, _, linestyle, _ = FAMILY_STYLE[series[0].family]
            seen = [q for q in series if q.errors]
            ax.plot([q.p for q in seen], [q.per_round for q in seen], color=colour, linestyle=linestyle, linewidth=2)
            for q in series:
                _draw(ax, q.p, q, q.family)
            if seen:
                ax.annotate(_point_label(seen[0], mine), (seen[0].p, seen[0].per_round), xytext=(-9, 0),
                            textcoords="offset points", ha="right", va="center", fontsize=11, color=INK)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.margins(x=0.25)
        _x_ticks_at(ax, [q.p for q in mine])
        _style(ax, "physical error rate p", "logical error per logical qubit per round" if basis == BASES[0] else "",
               f"{basis}-basis memory" + ("" if mine else " (no data)"))
        ax.tick_params(labelsize=11)
        ax.xaxis.label.set_size(13)
        ax.yaxis.label.set_size(13)
        ax.title.set_size(14)
        _legend(ax, mine)
        if ax.get_legend():
            for label in ax.get_legend().get_texts():
                label.set_fontsize(10)
    fig.suptitle(NOTE, fontsize=10, color=MUTED, x=0.01, ha="left")
    return _save(fig, path)


def plot_vs_atoms(points, p, path):
    """Error per logical qubit per round against physical qubits per logical qubit, at one p (item 5a)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    at_p = [q for q in points if math.isclose(q.p, p, rel_tol=1e-9)]
    if not at_p:
        return None
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, basis in zip(axes, BASES):
        mine = [q for q in at_p if q.basis == basis]
        for q in mine:
            _draw(ax, q.atoms_per_logical, q, q.family)
            y = q.per_round if q.errors else q.per_round_interval[1]
            ax.annotate(_point_label(q, mine), (q.atoms_per_logical, y), xytext=(7, 5), textcoords="offset points",
                        fontsize=8, color=INK)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.margins(x=0.25, y=0.15)
        _x_ticks_at(ax, [q.atoms_per_logical for q in mine])
        _style(ax, "physical qubits per logical qubit (data + check ancillas)",
               "logical error per logical qubit per round" if basis == BASES[0] else "",
               f"{basis}-basis memory at p = {p:g}" + ("" if mine else " (no data)"))
        _legend(ax, mine)
    fig.suptitle(NOTE + " Lower and further left is better.", fontsize=8, color=MUTED, x=0.01, ha="left")
    return _save(fig, path)


def _save(fig, path):
    import matplotlib.pyplot as plt
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _codes(args, parser) -> list:
    if args.surface is None and args.bicycle is None:
        parser.error("choose codes with --surface and/or --bicycle")
    codes = []
    if args.surface is not None:
        sizes = args.surface or [str(d) for d in DEFAULT_SURFACE]
        codes += [Code.parse("surface", s) for s in sizes]
    if args.bicycle is not None:
        sizes = args.bicycle or [f"{l}x{m}" for l, m in DEFAULT_BICYCLE]
        codes += [Code.parse("bicycle", s) for s in sizes]
    return codes


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m qec_star.simulation.simulate", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="sample and decode; results go to a sinter CSV")
    run.add_argument("--surface", nargs="*", metavar="D", help=f"surface distances (default {DEFAULT_SURFACE})")
    run.add_argument("--bicycle", nargs="*", metavar="LxM", help="bicycle-chain sizes (default 3x7 3x11)")
    run.add_argument("--bicycle-decoder", choices=sorted(BICYCLE_DECODERS), default="bposd",
                     help="decoder for the bicycle chain (default bposd; tesseract needs "
                          "`pip install tesseract-decoder`, macOS or Linux only, and is ~30x faster)")
    run.add_argument("--p", nargs="+", type=float, required=True, help="physical error rates")
    run.add_argument("--bases", nargs="+", choices=BASES, default=list(BASES))
    run.add_argument("--rounds", type=int, help="override the 3 x distance rule (for quick checks only)")
    run.add_argument("--out", required=True, help="sinter CSV to append to and resume from")
    run.add_argument("--workers", type=int, default=4)
    run.add_argument("--max-shots", type=int, default=1_000_000)
    run.add_argument("--max-errors", type=int, default=100)
    run.add_argument("--fixed-shots", action="store_true", help="ignore --max-errors; take exactly --max-shots")
    summary = sub.add_parser("summary", help="print a table of recorded results")
    summary.add_argument("csv", nargs="+")
    plot = sub.add_parser("plot", help="figures and a summary table from recorded results")
    plot.add_argument("csv", nargs="+")
    plot.add_argument("--out", required=True, help="directory for the figures")
    plot.add_argument("--atoms-p", type=float,
                      help="p for the error-vs-qubits figure (default: 1e-3 if sampled, else the smallest p)")
    args = parser.parse_args(argv)

    if args.command == "run":
        tasks = make_tasks(_codes(args, parser), args.p, args.bases, args.rounds,
                           bicycle_decoder=BICYCLE_DECODERS[args.bicycle_decoder])
        collect(tasks, args.out, workers=args.workers, max_shots=args.max_shots,
                max_errors=None if args.fixed_shots else args.max_errors, print_progress=True)
    elif args.command == "summary":
        print(table(load(args.csv)))
    else:
        points = load(args.csv)
        if not points:
            parser.error("no results in the given files")
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        ps = sorted({q.p for q in points})
        p_atoms = args.atoms_p or (1e-3 if any(math.isclose(p, 1e-3) for p in ps) else ps[0])
        (out / "summary.md").write_text(table(points) + "\n")
        for path in (plot_curves(points, out / "curves.png"),
                     plot_vs_atoms(points, p_atoms, out / "error_vs_qubits.png"), out / "summary.md"):
            if path:
                print(path)


if __name__ == "__main__":
    main()
