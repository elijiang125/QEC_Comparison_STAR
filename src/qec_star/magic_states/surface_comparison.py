"""Surface code vs bicycle-chain code: STAR resource-state preparation, measured the same way.

    python -m qec_star.magic_states.surface_comparison run  --workers 8
    python -m qec_star.magic_states.surface_comparison plot

`run` simulates the surface-code points with the Fig. 10 estimator
(surface_fidelity_estimator.py, noisy TMR and projection, BP+OSD) and appends
one JSON line per point to results/magic_states/surface.jsonl (resumes).
`plot` reads that file and the bicycle-chain sweep (appendix_c.jsonl, made by
appendix_c_figures.py) and writes to docs/magic_states/figures/:

    surface_fig12.png        surface version of Fig. 12 (eps and success vs theta, M = 1..7)
    compare_eps.png          eps vs theta, both codes, M = 1 and M = 3, with the paper's fits
    compare_pinit.png        p_init vs p, both codes, with Eq. C7 (bicycle) and the C.4 fit (surface)
    surface_comparison.md    fitted C(M), p_init, eps vs d, and a per-attempt yield table

Surface settings (Appendix C.4): d = 9, p = 1e-3, M = 3 unless swept. Same
chunking as the bicycle sweep: 1M-shot chunks until 50 errors or 30M shots.
"""
import argparse
import json
import math
import time
from functools import partial
from multiprocessing import Pool
from pathlib import Path

from ..qec_codes import surface as sc
from ..qec_codes.layout import Layout
from .appendix_c_figures import FIGURES, FRACS, P0, RESULTS as BICYCLE_RESULTS, _err, _style
from .appendix_c_figures import MODEL as BICYCLE_MODEL
from .star import surface_model
from .surface_fidelity_estimator import estimate_infidelity
from .surface_star import p_tmr

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "magic_states" / "surface.jsonl"
TARGET_ERRORS, MAX_SHOTS, CHUNK = 50, 30_000_000, 1_000_000
D0 = 9
PS = (7e-4, 1e-3, 2e-3, 3e-3, 5e-3)
FEW = (1 / 8, 1 / 16, 1 / 32)


def _point(d=D0, M=3, p=P0, frac=1 / 16):
    return dict(d=d, M=M, p=p, frac=frac)


POINTS = {
    "theta": [_point(M=M, frac=f) for M in range(1, 8) for f in FRACS],
    "p": [_point(p=p, frac=f) for p in PS for f in FEW],
    "d": [_point(d=d, frac=f) for d in (5, 7, 9, 11) for f in FEW],
}


def _key(pt):
    return (pt["d"], pt["M"], round(pt["p"], 12), round(pt["frac"], 12))


def run_point(pt: dict, target: int = TARGET_ERRORS, max_shots: int = MAX_SHOTS, chunk_shots: int = CHUNK) -> dict:
    """Simulate one point in chunks until enough errors are seen, and return its counts."""
    t0, theta = time.time(), pt["frac"] * math.pi
    tot = dict(shots=0, accepted=0, kept=0, errors=0)
    chunk = 0
    while tot["errors"] < target and tot["shots"] < max_shots:
        e = estimate_infidelity(pt["d"], pt["p"], theta, pt["M"], shots=chunk_shots,
                                seed=hash(_key(pt)) % 2 ** 31 + chunk, tmr_noise=True, projection_noise=True)
        tot["shots"] += e.shots
        tot["accepted"] += e.accepted
        tot["kept"] += e.kept[0]
        tot["errors"] += e.errors[0]
        chunk += 1
    return {**pt, **tot, "seconds": round(time.time() - t0, 1), "decoder": "bposd",
            "tmr_noise": True, "projection_noise": True}


def load(path=RESULTS) -> dict:
    if not path.exists():
        return {}
    return {_key(r): r for r in map(json.loads, path.read_text().splitlines()) if r}


def run(workers: int, groups, results: Path = RESULTS, target: int = TARGET_ERRORS, max_shots: int = MAX_SHOTS,
        chunk_shots: int = CHUNK) -> None:
    done = load(results)
    todo, seen = [], set(done)
    for group in groups:
        for pt in POINTS[group]:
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
            print(f"[{i}/{len(todo)}] d={rec['d']} M={rec['M']} p={rec['p']:g} theta=pi/{round(1 / rec['frac'])}: "
                  f"{rec['errors']} errors in {rec['kept']} kept, {rec['shots']:,} shots, {rec['seconds']}s",
                  flush=True)


# ---------------------------------------------------------------- analysis

SURFACE, BICYCLE = "#c4452b", "#1f5fbf"          # vermilion / blue, as in the post-selection page


def _rows(recs, **match):
    return sorted((r for r in recs if all(r[k] == v for k, v in match.items())), key=lambda r: r["frac"])


def fit_C(rows, M):
    """C(M) at the fixed exponent 2(1 - 1/M), on theta/pi <= 1/16 (as the paper fits)."""
    small = [r for r in rows if r["frac"] <= 1 / 16]
    n = 2 * (1 - 1 / M)
    denom = sum(r["kept"] * r["p"] * (r["frac"] * math.pi) ** n for r in small)
    return sum(r["errors"] for r in small) / denom if denom else float("nan")


def p_init_sim(rows):
    """Shot-weighted acceptance divided by the noiseless TMR acceptance."""
    den = sum(r["shots"] * p_tmr(r["frac"] * math.pi, r["M"]) for r in rows)
    return sum(r["accepted"] for r in rows) / den if den else float("nan")


def _bicycle(recs):
    """Bicycle records (l = 4, N = 1) in the surface record shape: one logical, flat counts."""
    return [{**r, "kept": r["kept"][0], "errors": r["errors"][0]}
            for r in recs if r["l"] == 4 and r["m"] == 7 and r["N"] == 1]


def plot(results: Path = RESULTS, bicycle_results: Path = BICYCLE_RESULTS, figures: Path = FIGURES) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    from .appendix_c_figures import load as load_bicycle
    surf = list(load(results).values())
    bike = _bicycle(load_bicycle(bicycle_results).values())
    figures.mkdir(parents=True, exist_ok=True)
    th = np.geomspace(math.pi / 300, math.pi / 1.9, 200)
    sm, bm = surface_model(d=D0), BICYCLE_MODEL()
    base = dict(d=D0, p=P0)
    out = ["# Surface code (d = 9) vs bicycle-chain code (ℓ = 4, m = 7): STAR resource states", "",
           "Both codes go through the same Fig. 10 estimator: noisy TMR ladder, noisy codespace projection,",
           "noiseless ideal block and readout, BP+OSD decoding. Surface: "
           "`qec_star.magic_states.surface_comparison`;", "bicycle: `qec_star.magic_states.appendix_c_figures`.", ""]

    # surface Fig. 12
    fig, (a, b) = plt.subplots(2, 1, figsize=(6, 8), sharex=True)
    colors = plt.cm.viridis(np.linspace(0, 0.9, 7))
    for M, c in zip(range(1, 8), colors):
        rows = _rows(surf, **base, M=M)
        if not rows:
            continue
        xs = [r["frac"] * math.pi for r in rows]
        _err(a, xs, [(r["errors"], r["kept"]) for r in rows], c, label=f"M = {M}")
        b.plot(xs, [r["accepted"] / r["shots"] for r in rows], "o", color=c, ms=5, label=f"M = {M}")
        b.plot(th, [sm.p_init(P0) * p_tmr(t, M) for t in th], color=c, lw=1, alpha=0.7)
    a.plot(th, [sm.infidelity(t, 3, P0) for t in th], "k--", lw=1, label="paper C.4: 0.79 pθ^{4/3}")
    _style(a, "", "infidelity")
    _style(b, "θ (rad)", "success rate")
    a.legend(fontsize=8, ncol=2)
    b.legend(fontsize=8, ncol=2)
    a.set_title("(a)", loc="left")
    b.set_title("(b)  lines: C.4 p_init × p_TMR", loc="left", fontsize=9)
    fig.suptitle("Surface code d = 9 (simulated): partition-count sweep, p = 10⁻³", fontsize=10)
    fig.tight_layout()
    fig.savefig(figures / "surface_fig12.png", dpi=160)
    plt.close(fig)

    # eps vs theta, both codes
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    for ax, M in zip(axes, (1, 3)):
        for name, rows, color, mk in (("surface d = 9", _rows(surf, **base, M=M), SURFACE, "o"),
                                      ("bicycle ℓ = 4", _rows(bike, M=M, p=P0), BICYCLE, "s")):
            _err(ax, [r["frac"] * math.pi for r in rows], [(r["errors"], r["kept"]) for r in rows], color, mk,
                 label=f"{name} (simulated)")
        ax.plot(th, [bm.infidelity(t, M, P0) for t in th], "--", color=BICYCLE, lw=1,
                label=f"bicycle paper: C({M}) = {bm.C[M]}")
        if M in sm.C:
            ax.plot(th, [sm.infidelity(t, M, P0) for t in th], "--", color=SURFACE, lw=1,
                    label=f"surface paper: C({M}) = {sm.C[M]}")
        _style(ax, "θ (rad)", "infidelity ε" if M == 1 else "")
        ax.set_title(f"M = {M}", fontsize=10)
        ax.legend(fontsize=8)
    fig.suptitle("Resource-state infidelity, p = 10⁻³ (surface: no C(1) in the paper)", fontsize=10)
    fig.tight_layout()
    fig.savefig(figures / "compare_eps.png", dpi=160)
    plt.close(fig)

    # p_init vs p, both codes
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ps = np.geomspace(6e-4, 6e-3, 100)
    pinit_rows = []
    for name, model, recs, color, mk, match in (
            ("surface d = 9", sm, surf, SURFACE, "o", dict(d=D0, M=3)),
            ("bicycle ℓ = 4", bm, bike, BICYCLE, "s", dict(M=3))):
        sims = []
        for p in PS:
            rows = [r for r in _rows(recs, **match, p=p) if r["frac"] in FEW]
            sims.append(p_init_sim(rows) if rows else float("nan"))
        ax.plot(PS, sims, mk, color=color, ms=6, label=f"{name} (simulated)")
        ax.plot(ps, [model.p_init(q) for q in ps], "--", color=color, lw=1,
                label=f"{name} paper: exp(−{model.gamma:g}·{model.locations()}·p)")
        pinit_rows += [f"| {name} | {p:g} | {s:.4f} | {model.p_init(p):.4f} | {s / model.p_init(p):.2f} |"
                       for p, s in zip(PS, sims) if not math.isnan(s)]
    _style(ax, "physical error rate p", "p_init")
    ax.legend(fontsize=7)
    ax.set_title("Preparation acceptance at θ = 0 (acceptance / p_TMR)", fontsize=10)
    fig.tight_layout()
    fig.savefig(figures / "compare_pinit.png", dpi=160)
    plt.close(fig)

    # tables
    c_rows = []
    for M in range(1, 8):
        s = fit_C(_rows(surf, **base, M=M), M)
        b_ = fit_C(_rows(bike, M=M, p=P0), M)
        paper_s = f"{sm.C[M]:.2f}" if M in sm.C else "–"
        c_rows.append(f"| {M} | {s:.2f} | {paper_s} | {b_:.2f} | {bm.C[M]:.2f} |")
    out += ["## C(M): ε = C(M) · p · θ^{2(1−1/M)}, fitted on θ/π ≤ 1/16", "",
            "| M | surface ours | surface paper | bicycle ours | bicycle paper |", "|---|---|---|---|---|",
            *c_rows, "", "![](compare_eps.png)", "", "![](surface_fig12.png)", ""]
    out += ["## p_init (acceptance / p_TMR, M = 3, θ/π ∈ {1/8, 1/16, 1/32})", "",
            "| code | p | ours | paper | ratio |", "|---|---|---|---|---|", *pinit_rows, "",
            "![](compare_pinit.png)", ""]
    d_rows = []
    for d in (5, 7, 9, 11):
        rows = _rows(surf, d=d, M=3, p=P0)
        if rows:
            e, k = sum(r["errors"] for r in rows), sum(r["kept"] for r in rows)
            d_rows.append(f"| {d} | {2 * d * d - 1} | {fit_C(rows, 3):.2f} | {e}/{k} | {p_init_sim(rows):.4f} | "
                          f"{surface_model(d=d).p_init(P0):.4f} |")
    out += ["## Surface code vs distance (M = 3, p = 10⁻³)", "",
            "| d | atoms | C(3) ours | errors / kept | p_init ours | p_init paper |", "|---|---|---|---|---|---|",
            *d_rows, ""]

    # per-attempt yield at theta = pi/16, M = 3, p = 1e-3
    theta = math.pi / 16
    y_rows = []
    for name, model, atoms, k, eps_rows in (
            ("surface d = 9", sm, sc.num_qubits(D0), 1, _rows(surf, **base, M=3)),
            ("bicycle ℓ = 4", bm, Layout(4, 7).num_qubits, 8, _rows(bike, M=3, p=P0))):
        pin = p_init_sim([r for r in eps_rows if r["frac"] in FEW])
        eps = model.C[3] * P0 * theta ** (4 / 3)
        sim_eps = fit_C(eps_rows, 3) * P0 * theta ** (4 / 3)
        for N in sorted({1, min(2, k), k}):
            success = pin * p_tmr(theta, 3) ** N
            per_cycle = N * success / model.se_cycles_per_attempt
            y_rows.append(f"| {name} | {atoms} | {k} | {N} | {model.se_cycles_per_attempt} | {pin:.3f} | "
                          f"{success:.3f} | {per_cycle:.3f} | {1000 * per_cycle / atoms:.2f} | "
                          f"{sim_eps:.1e} ({eps:.1e}) |")
    out += ["## Per-attempt yield at θ = π/16, M = 3, p = 10⁻³", "",
            "N = logicals rotated per attempt; success = p_init · p_TMR^N (p_init simulated);",
            "yield = N · success / SE cycles per attempt (accepted resource states per syndrome cycle,",
            "before the Fig. 10 cancel branch). ε: from our fitted C(3), paper value in brackets.", "",
            "| code | atoms | k | N | cycles | p_init | success | states / cycle | per 1000 atoms | ε |",
            "|---|---|---|---|---|---|---|---|---|---|", *y_rows, ""]
    (figures / "surface_comparison.md").write_text("\n".join(out))
    print("\n".join(out))
    print("figures in", figures)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m qec_star.magic_states.surface_comparison")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="simulate the surface-code points (resumes)")
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--groups", nargs="+", default=list(POINTS), choices=list(POINTS))
    r.add_argument("--max-shots", type=int, default=MAX_SHOTS)
    r.add_argument("--chunk", type=int, default=CHUNK)
    r.add_argument("--target-errors", type=int, default=TARGET_ERRORS)
    r.add_argument("--results", type=Path, default=RESULTS)
    q = sub.add_parser("plot", help="draw the comparison from both results files")
    q.add_argument("--results", type=Path, default=RESULTS)
    q.add_argument("--bicycle-results", type=Path, default=BICYCLE_RESULTS)
    q.add_argument("--out", type=Path, default=FIGURES)
    args = parser.parse_args(argv)
    if args.cmd == "run":
        run(args.workers, args.groups, args.results, args.target_errors, args.max_shots, args.chunk)
    else:
        plot(args.results, args.bicycle_results, args.out)


if __name__ == "__main__":
    main()
