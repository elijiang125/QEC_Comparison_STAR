"""Sweeps and plots for Appendix C, Figs. 12-15 and 17, named as in the paper.

    python -m qec_star.magic_states.appendix_c_figures run  --workers 8
    python -m qec_star.magic_states.appendix_c_figures plot

`run` simulates every point of the five figures with the Fig. 10 estimator, with
noise on the TMR step and the codespace projection (both on, to match the
paper), and appends one JSON line per point to results/magic_states/appendix_c.jsonl.
Rerunning skips points already in the file. `plot` reads that file and writes
fig12.png, fig13.png, fig14.png, fig15.png, fig17.png and summary.md to
docs/magic_states/figures/. Fig. 16 (atom loss) needs loss in the circuit and is
not made.

Settings (Appendix C.3): m = 7, p = 1e-3, f = 0, l = 4, N = 1, M = 3 unless swept.
theta/pi runs over 1/2, 1/4, ..., 1/256. Each point adds 1M-shot chunks until 50
cancel-branch errors on L0 or 30M shots. Points with no error are drawn as a
95% upper bound. Decoder: BP+OSD (the paper uses a Gurobi MLE decoder).
"""
import argparse
import dataclasses
import json
import math
import time
from functools import partial
from multiprocessing import Pool
from pathlib import Path

from ..hardware.experiments import wilson_interval
from .fidelity_estimator import estimate_infidelity
from .star import bicycle_model

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "magic_states" / "appendix_c.jsonl"
FIGURES = ROOT / "docs" / "magic_states" / "figures"

P0 = 1e-3
FRACS = [2.0 ** -j for j in range(1, 9)]            # theta / pi = 1/2 ... 1/256
TARGET_ERRORS, MAX_SHOTS, CHUNK = 50, 30_000_000, 1_000_000


def _point(l=4, M=3, N=1, p=P0, frac=1 / 16):
    return dict(l=l, m=7, M=M, N=N, p=p, frac=frac)


POINTS = {
    "fig12": [_point(M=M, frac=f) for M in range(1, 8) for f in FRACS],
    "fig13": [_point(N=N, frac=f) for N in range(1, 7) for f in FRACS],      # fig14 uses the same points
    "fig15": [_point(l=l, frac=f) for l in (3, 4, 5, 6) for f in FRACS],
    "fig17": [_point(p=p, frac=f) for p in (7e-4, 1e-3, 2e-3, 3e-3, 5e-3) for f in (1 / 8, 1 / 16, 1 / 32)],
}


def _key(pt):
    return (pt["l"], pt["m"], pt["M"], pt["N"], round(pt["p"], 12), round(pt["frac"], 12))


def run_point(pt: dict, target: int = TARGET_ERRORS, max_shots: int = MAX_SHOTS, chunk_shots: int = CHUNK) -> dict:
    """Simulate one point in chunks until enough errors are seen, and return its counts."""
    t0, theta = time.time(), pt["frac"] * math.pi
    logicals = tuple(range(pt["N"]))
    tot = dict(shots=0, accepted=0, kept=[0] * pt["N"], errors=[0] * pt["N"], kept_all=0, errors_any=0)
    chunk = 0
    while tot["errors"][0] < target and tot["shots"] < max_shots:
        e = estimate_infidelity(pt["l"], pt["m"], pt["p"], theta, pt["M"], logicals, shots=chunk_shots,
                                seed=hash(_key(pt)) % 2 ** 31 + chunk, tmr_noise=True, projection_noise=True)
        tot["shots"] += e.shots
        tot["accepted"] += e.accepted
        tot["kept"] = [a + b for a, b in zip(tot["kept"], e.kept)]
        tot["errors"] = [a + b for a, b in zip(tot["errors"], e.errors)]
        tot["kept_all"] += e.kept_all
        tot["errors_any"] += e.errors_any
        chunk += 1
    return {**pt, **tot, "seconds": round(time.time() - t0, 1), "decoder": "bposd",
            "tmr_noise": True, "projection_noise": True}


def load(path=RESULTS) -> dict:
    if not path.exists():
        return {}
    return {_key(r): r for r in map(json.loads, path.read_text().splitlines()) if r}


def run(workers: int, figs, results: Path = RESULTS, target: int = TARGET_ERRORS, max_shots: int = MAX_SHOTS,
        chunk_shots: int = CHUNK) -> None:
    done = load(results)
    todo, seen = [], set(done)
    for fig in figs:
        for pt in POINTS[fig]:
            if _key(pt) not in seen:
                seen.add(_key(pt))
                todo.append(pt)
    todo.sort(key=lambda pt: pt["frac"])                 # slow small angles first
    print(f"{len(done)} points already done, {len(todo)} to run on {workers} workers")
    results.parent.mkdir(parents=True, exist_ok=True)
    job = partial(run_point, target=target, max_shots=max_shots, chunk_shots=chunk_shots)
    with Pool(workers) as pool, results.open("a") as out:
        for i, rec in enumerate(pool.imap_unordered(job, todo), 1):
            out.write(json.dumps(rec) + "\n")
            out.flush()
            print(f"[{i}/{len(todo)}] l={rec['l']} M={rec['M']} N={rec['N']} p={rec['p']:g} "
                  f"theta=pi/{round(1 / rec['frac'])}: {rec['errors'][0]} errors in {rec['kept'][0]} kept, "
                  f"{rec['shots']:,} shots, {rec['seconds']}s", flush=True)


# ---------------------------------------------------------------- plotting

ODD, EVEN = "#1f5fbf", "#e07b1a"
MODEL = lambda l=4: dataclasses.replace(bicycle_model(l, 7), allowed_M=tuple(range(1, 8)))


def _eps(x, k):
    """Point, lower and upper error bar; zero-error points become a 95% upper bound."""
    lo, hi = wilson_interval(x, k)
    return (x / k, x / k - lo, hi - x / k, False) if x else (hi, 0, 0, True)


def _err(ax, xs, counts, color, marker="o", label=None):
    pts = [(x, *_eps(e, k)) for x, (e, k) in zip(xs, counts) if k]
    hit = [q for q in pts if not q[4]]
    if hit:
        ax.errorbar([q[0] for q in hit], [q[1] for q in hit], yerr=[[q[2] for q in hit], [q[3] for q in hit]],
                    fmt=marker, color=color, ms=5, capsize=2, lw=1, label=label)
    ub = [q for q in pts if q[4]]
    if ub:
        ax.plot([q[0] for q in ub], [q[1] for q in ub], "v", color=color, ms=5, mfc="none",
                label=None if hit else label)


def _style(ax, xlabel, ylabel):
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, which="major", alpha=0.25)


def _series(recs, **match):
    rows = sorted((r for r in recs if all(r[k] == v for k, v in match.items())), key=lambda r: r["frac"])
    return rows, [r["frac"] * math.pi for r in rows]


def _curve():
    import numpy as np
    return np.geomspace(math.pi / 300, math.pi / 1.9, 200)


def plot(results: Path = RESULTS, figures: Path = FIGURES) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    recs = list(load(results).values())
    FIGURES = figures
    FIGURES.mkdir(parents=True, exist_ok=True)
    th = _curve()
    base = dict(l=4, M=3, N=1, p=P0)
    summary = ["# Appendix C figures: simulated vs paper", "",
               "Simulated with `qec_star.magic_states.appendix_c_figures` (Fig. 10 estimator, noisy TMR and",
               "projection, BP+OSD decoder). Curves on the figures are the paper's formulas (Eqs. C6-C9).", ""]

    # FIG. 12: partition count M
    fig, (a, b) = plt.subplots(2, 1, figsize=(6, 8), sharex=True)
    fit_rows = []
    for M in range(1, 8):
        rows, xs = _series(recs, **{**base, "M": M})
        if not rows:
            continue
        c = ODD if M % 2 else EVEN
        model = MODEL()
        _err(a, xs, [(r["errors"][0], r["kept"][0]) for r in rows], c, label=f"M = {M}")
        a.plot(th, [model.infidelity(t, M, P0) for t in th], color=c, lw=1, alpha=0.7)
        b.plot(xs, [r["accepted"] / r["shots"] for r in rows], "o", color=c, ms=5, label=f"M = {M}")
        b.plot(th, [model.acceptance(t, M, 1, P0) for t in th], color=c, lw=1, alpha=0.7)
        small = [r for r in rows if r["frac"] <= 1 / 16]                     # the paper fits theta/pi <= 1/16
        n = 2 * (1 - 1 / M)
        denom = sum(r["kept"][0] * P0 * (r["frac"] * math.pi) ** n for r in small)
        fit = sum(r["errors"][0] for r in small) / denom if denom else float("nan")
        fit_rows.append(f"| {M} | {fit:.2f} | {model.C[M]:.2f} | {fit / model.C[M]:.2f} |")
    b.axhline(MODEL().p_init(P0), ls=":", color="gray", label="p_init")
    _style(a, "", "infidelity")
    _style(b, "θ (rad)", "success rate")
    a.set_title("(a)", loc="left")
    b.set_title("(b)", loc="left")
    a.legend(fontsize=8, ncol=2)
    b.legend(fontsize=8, ncol=2)
    fig.suptitle("FIG. 12 (simulated): partition-count sweep, ℓ = 4, m = 7, N = 1, p = 10⁻³", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "fig12.png", dpi=160)
    plt.close(fig)
    summary += ["## C(M) fitted at the fixed exponent 2(1 - 1/M), on θ/π ≤ 1/16 (as the paper does)", "",
                "| M | C(M) ours | C(M) paper (Eq. C9) | ratio |", "|---|---|---|---|", *fit_rows, ""]

    # FIG. 13: per-logical infidelity vs N, and FIG. 14: success rate vs N
    model = MODEL()
    fig, axes = plt.subplots(2, 3, figsize=(11, 6.5), sharex=True, sharey=True)
    fig14, ax14 = plt.subplots(figsize=(6, 4.5))
    colors = plt.cm.viridis([i / 6 for i in range(6)])
    for N, ax in zip(range(1, 7), axes.flat):
        rows, xs = _series(recs, **{**base, "N": N})
        if not rows:
            continue
        for j in range(N):
            _err(ax, xs, [(r["errors"][j], r["kept"][j]) for r in rows], colors[j], label=f"L{j}")
        _err(ax, xs, [(r["errors_any"], r["kept_all"]) for r in rows], "#7b2d8e", marker="s", label="collective ε_any")
        e1 = [model.infidelity(t, 3, P0) for t in th]
        ax.plot(th, e1, "k-", lw=1, label="ε₁ = C(3)pθ^{4/3}")
        if N > 1:
            ax.plot(th, [1 - (1 - e) ** N for e in e1], "k--", lw=1, label=f"1 − (1 − ε₁)^{N}")
        ax.set_title(f"N = {N}", fontsize=10)
        _style(ax, "θ (rad)" if N > 3 else "", "infidelity" if N in (1, 4) else "")
        ax.legend(fontsize=6)
        ax14.plot(xs, [r["accepted"] / r["shots"] for r in rows], "o", color=colors[N - 1], ms=5, label=f"N = {N}")
        ax14.plot(th, [model.acceptance(t, 3, N, P0) for t in th], color=colors[N - 1], lw=1)
    fig.suptitle("FIG. 13 (simulated): per-logical infidelity vs N, ℓ = 4, m = 7, M = 3, f = 0", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "fig13.png", dpi=160)
    plt.close(fig)
    _style(ax14, "θ (rad)", "success rate")
    ax14.legend(fontsize=8)
    ax14.set_title("FIG. 14 (simulated): success rate vs N, ℓ = 4, m = 7, M = 3", fontsize=10)
    fig14.tight_layout()
    fig14.savefig(FIGURES / "fig14.png", dpi=160)
    plt.close(fig14)

    # FIG. 15: code dimensions
    fig, (a, b) = plt.subplots(2, 1, figsize=(6, 8), sharex=True)
    a.plot(th, [model.infidelity(t, 3, P0) for t in th], "k-", lw=1, label="C(3)pθ^{4/3}")
    acc_rows = []
    for l, c in zip((3, 4, 5, 6), plt.cm.plasma([0.1, 0.35, 0.6, 0.85])):
        rows, xs = _series(recs, **{**base, "l": l})
        if not rows:
            continue
        ml = MODEL(l)
        _err(a, xs, [(r["errors"][0], r["kept"][0]) for r in rows], c, label=f"ℓ = {l} (n_q = {7 * l})")
        b.plot(xs, [r["accepted"] / r["shots"] for r in rows], "o", color=c, ms=5, label=f"ℓ = {l}")
        b.plot(th, [ml.acceptance(t, 3, 1, P0) for t in th], color=c, lw=1)
        sim = sum(r["accepted"] for r in rows) / sum(r["shots"] * ml.p_tmr(r["frac"] * math.pi, 3) for r in rows)
        acc_rows.append(f"| {l} | {sim:.4f} | {ml.p_init(P0):.4f} | {sim / ml.p_init(P0):.3f} |")
    _style(a, "", "infidelity")
    _style(b, "θ (rad)", "success rate")
    a.set_title("(a)", loc="left")
    b.set_title("(b)", loc="left")
    a.legend(fontsize=8)
    b.legend(fontsize=8)
    fig.suptitle("FIG. 15 (simulated): code-size sweep, M = 3, N = 1, f = 0", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "fig15.png", dpi=160)
    plt.close(fig)
    summary += ["## p_init from Fig. 15 (shot-weighted acceptance / p_TMR)", "",
                "| ℓ | p_init ours | p_init paper (Eq. C7, γ = 0.93) | ratio |", "|---|---|---|---|", *acc_rows, ""]

    # FIG. 17: physical error rate
    import numpy as np
    fig, (a, b) = plt.subplots(2, 1, figsize=(6, 8), sharex=True)
    ps = np.geomspace(6e-4, 6e-3, 100)
    for frac, c in zip((1 / 8, 1 / 16, 1 / 32), (ODD, EVEN, "#2a9d55")):
        rows = sorted((r for r in recs if r["l"] == 4 and r["M"] == 3 and r["N"] == 1 and r["frac"] == frac),
                      key=lambda r: r["p"])
        if not rows:
            continue
        t = frac * math.pi
        xs = [r["p"] for r in rows]
        _err(a, xs, [(r["errors"][0], r["kept"][0]) for r in rows], c, label=f"θ/π = 1/{round(1 / frac)}")
        a.plot(ps, [model.C[3] * q * t ** (4 / 3) for q in ps], "--", color=c, lw=1)
        b.plot(xs, [r["accepted"] / r["shots"] for r in rows], "o", color=c, ms=5, label=f"θ/π = 1/{round(1 / frac)}")
        b.plot(ps, [math.exp(-model.gamma * model.locations() * q) * model.p_tmr(t, 3) for q in ps], "--", color=c, lw=1)
    _style(a, "", "infidelity")
    _style(b, "physical error rate p", "success rate")
    a.set_title("(a)", loc="left")
    b.set_title("(b)", loc="left")
    a.legend(fontsize=8)
    b.legend(fontsize=8)
    fig.suptitle("FIG. 17 (simulated): physical-error-rate sweep, M = 3, N = 1, ℓ = 4, m = 7", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "fig17.png", dpi=160)
    plt.close(fig)

    summary += ["Not made: FIG. 16 (atom loss needs loss in the circuit), FIGS. 18-19 (need the surface-code",
                "TMR circuit and the repeat-until-success ladder).", ""]
    (FIGURES / "summary.md").write_text("\n".join(summary))
    print("\n".join(summary))
    print("figures in", FIGURES)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m qec_star.magic_states.appendix_c_figures")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="simulate the points (resumes)")
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--figs", nargs="+", default=list(POINTS), choices=list(POINTS))
    r.add_argument("--max-shots", type=int, default=MAX_SHOTS)
    r.add_argument("--chunk", type=int, default=CHUNK)
    r.add_argument("--target-errors", type=int, default=TARGET_ERRORS)
    r.add_argument("--results", type=Path, default=RESULTS)
    q = sub.add_parser("plot", help="draw the figures from the results file")
    q.add_argument("--results", type=Path, default=RESULTS)
    q.add_argument("--out", type=Path, default=FIGURES)
    args = parser.parse_args(argv)
    if args.cmd == "run":
        run(args.workers, args.figs, args.results, args.target_errors, args.max_shots, args.chunk)
    else:
        plot(args.results, args.out)


if __name__ == "__main__":
    main()
