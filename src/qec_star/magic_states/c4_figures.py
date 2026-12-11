"""Figs. 18 and 19 of Appendix C.4: surface code vs bicycle chain, from a single injection to the full RUS gate.

    python -m qec_star.magic_states.c4_figures

Fig. 18 is drawn from the two sweeps already on disk (appendix_c.jsonl for the
bicycle chain l = 4, surface.jsonl for the surface code d = 9; both BP+OSD,
p = 1e-3). Fig. 19 is the RUS model of rus.py, with our fits (solid: joint-MLE
C(1), C(3) and simulated p_init) and the paper's fits (thin dashed). Writes
fig18.png, fig19.png and rus_summary.md to docs/magic_states/figures/.
"""
import argparse
import math
from pathlib import Path

import numpy as np

from ..hardware.experiments import wilson_interval
from . import rus
from .appendix_c_figures import FIGURES, load as load_bicycle
from .surface_comparison import BICYCLE, SURFACE, _bicycle, load as load_surface
from .surface_star import p_tmr

MARK = {1: "o", 3: "s", 5: "^"}


def _points(ax, rows, color, marker, filled, label):
    xs, ys, lo, hi, ub = [], [], [], [], []
    for r in rows:
        x = r["frac"] * math.pi
        if r["errors"]:
            a, b = wilson_interval(r["errors"], r["kept"])
            e = r["errors"] / r["kept"]
            xs.append(x), ys.append(e), lo.append(e - a), hi.append(b - e)
        elif r["kept"]:
            ub.append((x, wilson_interval(0, r["kept"])[1]))
    face = color if filled else "none"
    ax.errorbar(xs, ys, yerr=[lo, hi], fmt=marker, color=color, mfc=face, ms=5, capsize=2, lw=1, label=label)
    if ub:
        ax.plot(*zip(*ub), "v", color=color, mfc="none", ms=5)


def plot(figures: Path = FIGURES) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    surf = [r for r in load_surface().values() if r["d"] == 9 and r["p"] == rus.P0]
    bike = [r for r in _bicycle(load_bicycle().values()) if r["p"] == rus.P0]
    ours, paper = rus.our_codes(), rus.paper_codes()
    th = np.geomspace(1e-3, math.pi / 2, 240)
    figures.mkdir(parents=True, exist_ok=True)

    # FIG. 18
    fig, (a, b) = plt.subplots(2, 1, figsize=(6, 8), sharex=True)
    for M in (1, 3, 5):
        for name, recs, color, filled in (("surface d = 9", surf, SURFACE, True),
                                          ("bicycle chain d = 6", bike, BICYCLE, False)):
            rows = sorted((r for r in recs if r["M"] == M), key=lambda r: r["frac"])
            _points(a, rows, color, MARK[M], filled, f"{name}, M = {M}")
            b.plot([r["frac"] * math.pi for r in rows], [r["accepted"] / r["shots"] for r in rows], MARK[M],
                   color=color, mfc=color if filled else "none", ms=5)
            code = ours["surface" if filled else "bicycle"]
            b.plot(th, [code.p_init(rus.P0) * p_tmr(t, M) for t in th], color=color, lw=0.8, alpha=0.6)
    for ax in (a, b):
        ax.set_xscale("log")
        ax.grid(True, alpha=0.25)
    a.set_yscale("log")
    a.set_ylabel("TMR infidelity")
    b.set_ylabel("success rate")
    b.set_xlabel("θ (rad)")
    a.legend(fontsize=7, ncol=2)
    a.set_title("(a)", loc="left")
    b.set_title("(b)  lines: simulated p_init × p_TMR", loc="left", fontsize=9)
    fig.suptitle("FIG. 18 (simulated): surface d = 9 (filled) vs bicycle chain d = 6 (open), p = 10⁻³, BP+OSD",
                 fontsize=9)
    fig.tight_layout()
    fig.savefig(figures / "fig18.png", dpi=160)
    plt.close(fig)

    # FIG. 19: errors (left column) and cycles (right column), single injection (top) and full RUS gate (bottom)
    th19 = np.geomspace(1e-3, 1.2, 240)
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex=True)
    mc_th = [1e-3, 1e-2, 1e-1, 1.0]
    for i, full in enumerate((False, True)):
        err_ax, cyc_ax = axes[i]
        for key, color in (("bicycle", BICYCLE), ("surface", SURFACE)):
            for codes, style, lw in ((ours, "-", 1.6), (paper, "--", 0.9)):
                c = codes[key]
                cost = [rus.expected_cost(c, t) if full else rus.single_injection(c, t) for t in th19]
                label = f"{c.name} ({'ours' if codes is ours else 'paper fits'})"
                err_ax.plot(th19, [x["error"] for x in cost], style, color=color, lw=lw, label=label)
                cyc_ax.plot(th19, [x["cycles"] for x in cost], style, color=color, lw=lw, label=label)
            if full:
                mc = [rus.monte_carlo(ours[key], t, shots=50_000, seed=7) for t in mc_th]
                err_ax.plot(mc_th, [x["error"] for x in mc], "x", color=color, ms=7)
                cyc_ax.plot(mc_th, [x["cycles"] for x in mc], "x", color=color, ms=7)
        for ax in (err_ax, cyc_ax):
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.grid(True, which="both", alpha=0.2)
        err_ax.set_ylabel("per-R_Z logical error rate" if full else "single-injection infidelity ε (M = 3)")
        cyc_ax.set_ylabel("expected SE cycles per R_Z" if full else "expected cycles per injection")
    for ax in axes[1]:
        ax.set_xlabel("θ (rad)")
    axes[0][0].legend(fontsize=7)
    axes[0][0].set_title("(a) one injection: error", loc="left", fontsize=10)
    axes[0][1].set_title("(a) one injection: cycles", loc="left", fontsize=10)
    axes[1][0].set_title("(b) full RUS gate: error   ×: stochastic samples", loc="left", fontsize=10)
    axes[1][1].set_title("(b) full RUS gate: cycles", loc="left", fontsize=10)
    fig.suptitle("FIG. 19 (model): R_Z via RUS teleportation, p = 10⁻³. Steps in (b) come from the angle doubling.",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(figures / "fig19.png", dpi=160)
    plt.close(fig)

    # summary
    out = ["# Appendix C.4: RUS gate, surface d = 9 vs bicycle chain d = 6 (p = 10⁻³)", "",
           "Model: `qec_star.magic_states.rus` (exact expectation over the ladder; the stochastic samples on",
           "Fig. 19 agree). Teleportation CNOT errors are the paper's (10⁻⁷ bicycle, 4×10⁻⁶ surface; S = 10⁻⁶);",
           "one extra cycle per teleportation is our assumption.", "",
           "## Inputs", "", "| code | fits | C(1) | C(3) | p_init(10⁻³) | cycles / attempt |", "|---|---|---|---|---|---|"]
    for key in ("bicycle", "surface"):
        for tag, codes in (("ours (joint MLE)", ours), ("paper", paper)):
            c = codes[key]
            out.append(f"| {c.name} | {tag} | {c.C[1]:.2f} | {c.C[3]:.2f} | {c.p_init(rus.P0):.3f} | "
                       f"{c.cycles_per_attempt} |")
    out += ["", "## Cost per logical Z rotation", "",
            "α is the rotation error divided by θp. Cycles include preparation and teleportation.", "",
            "| θ (rad) | Code | Fit | Error | α | Expected syndrome cycles |",
            "|---:|---|---|---:|---:|---:|"]
    for theta in (1e-3, 1e-2, 1e-1, 1.0):
        for key in ("bicycle", "surface"):
            for label, codes in (("Team", ours), ("Paper", paper)):
                estimate = rus.expected_cost(codes[key], theta)
                error = estimate["error"]
                out.append(f"| {theta:g} | {key} | {label} | {error:.2e} | "
                           f"{error / (theta * rus.P0):.2f} | {estimate['cycles']:.1f} |")
    floor = {k: rus.expected_cost(ours[k], 1e-7)["error"] for k in ("bicycle", "surface")}
    out += ["", f"Paper (Fig. 4): α ≈ 3.1 (bicycle) and 3.8 (surface) in the Trotter regime θ ~ 10⁻².",
            f"Floors as θ → 0: bicycle {floor['bicycle']:.1e}, surface {floor['surface']:.1e} "
            "(paper: ~10⁻⁷ vs ~10⁻⁵).",
            f"Parallel ladders on one bicycle block (Eq. C2): expected depth for k = 8 is "
            f"{rus.block_depth(8):.2f} levels (paper 4.42), vs 2 per logical on average.", "",
            "![](fig18.png)", "", "![](fig19.png)", ""]
    (figures / "rus_summary.md").write_text("\n".join(out))
    print("\n".join(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild the rotation-cost figures and table.")
    parser.add_argument("--out", type=Path, default=FIGURES, help="output directory")
    plot(parser.parse_args().out)
