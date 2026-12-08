# The two questions of the project, as two figures (no sampling, reads results/memory/*.csv)
#   Goal 1: at a fixed number of physical qubits, which code has the lower logical error?
#   Goal 2: at a fixed code distance, how many logical qubits per physical qubit does each code give?

# Physical qubits = data + one ancilla per check (hardware/resources.py BlockFootprint.physical)
#   surface d:        2 d^2 - 1 for 1 logical
#   bicycle [[n,k,d]]: 2n for k logicals (n data + n check ancillas)
# Logical error = per logical qubit per round at p = 1e-3, X + Z (magic_states/measured.py)
#   surface d = 3, 5, 7: measured (simulation/simulate.py, PyMatching)
#   surface d = 9:       A p^b fit through p = 1.8e-3 .. 5e-3, marked hollow
# Only include memory measurements or fits to those measurements.
# The Appendix C.4 bicycle value is for a transversal CNOT gadget.

from pathlib import Path
from ..hardware.resources import bicycle_block, surface_block
from ..magic_states.measure import load_points, memory_rate

P0 = 1e-3
BICYCLE_CODES = {(3, 7): 6, (4, 7): 6, (3, 11): 8, (3, 13): 10} # (l, m): d, Table 1 / Appendix B.1
SURFACE_D = (3, 5, 7, 9, 11)
BLUE, ORANGE = "#257de0", "#f47230" # simulate.FAMILY_STYLE, the team's validated slots 1 and 2
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def goal1_rows(csv_paths, p: float = P0) -> list:
    # goal1_rows: List of paths (+ Float) -> List of Dictionaries
    points = load_points(csv_paths)
    rows = []
    for d in (3, 5, 7, 9):
        r = memory_rate(points, "surface", d, p)
        rows.append(dict(code=f"surface d = {d}", family="surface", qubits_per_logical=surface_block(d).physical,
                         per_round=r.per_round, source=r.source))
    return rows

def goal2_rows() -> list:
    # goal2_rows: () -> List of Dictionaries, exact counts, no simulation
    rows = [dict(code=f"surface d = {d}", family="surface", d=d, logical=1, physical=surface_block(d).physical)
            for d in SURFACE_D]
    for (l, m), d in BICYCLE_CODES.items():
        b = bicycle_block(l, m)
        rows.append(dict(code=f"bicycle [[{b.data},{b.logical},{d}]]", family="bicycle", d=d,
                         logical=b.logical, physical=b.physical))
    for r in rows:
        r["rate"] = r["logical"] / r["physical"]
    return rows


def _style(ax, xlabel, ylabel, title):
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.set_title(title, color=INK, loc="left", fontsize=11)
    ax.grid(True, which="major", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, which="both")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)

def plot_goal1(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = [r["qubits_per_logical"] for r in rows]
    y = [r["per_round"] for r in rows]
    ax.plot(x, y, color=BLUE, linewidth=2)
    for r in rows:
        measured = r["source"] == "measured"
        ax.scatter(r["qubits_per_logical"], r["per_round"], s=90, zorder=3,
                   facecolors=BLUE if measured else "white", edgecolors=BLUE, linewidths=2)
        label = r["code"].removeprefix("surface ") + ("" if measured else " (fit)")
        ax.annotate(label, (r["qubits_per_logical"], r["per_round"]), xytext=(7, 6),
                    textcoords="offset points", fontsize=13, color=INK)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(12, 300)
    ax.set_xticks([17, 49, 97, 161])
    ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    _style(ax, "Physical atoms per logical qubit", "X + Z memory error / logical / round",
           "Surface memory at p = 0.001")
    ax.tick_params(labelsize=12)
    return _save(fig, path)

def plot_goal2(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.6))
    for family, colour, marker, label in (("surface", BLUE, "o", "surface code"),
                                          ("bicycle", ORANGE, "s", "bicycle chain")):
        rs = sorted((r for r in rows if r["family"] == family), key=lambda r: (r["d"], -r["rate"]))
        ax.plot([r["d"] for r in rs], [r["rate"] for r in rs], color=colour, linewidth=2, marker=marker,
                markersize=8, label=label, markeredgecolor="white", markeredgewidth=1.5)
        seen = set()
        for r in rs:
            if family == "bicycle" and r["d"] == 6 and r["code"].startswith("bicycle [[42"):
                continue # same rate as [[56,8,6]], one label is enough
            ax.annotate(f"{r['logical']}/{r['physical']}", (r["d"], r["rate"]), xytext=(6, 6),
                        textcoords="offset points", fontsize=9, color=INK)
    ax.set_yscale("log")
    ax.set_xticks([3, 5, 6, 7, 8, 9, 10, 11])
    _style(ax, "code distance d", "logical qubits per physical qubit",
           "Goal 2: encoding rate at a given distance (exact counts)")
    ax.legend(frameon=False, fontsize=9, loc="upper right", labelcolor=INK)
    fig.text(0.01, 0.01, "Labels: logical / physical qubits per block (data + check ancillas). "
             "Bicycle d = 6 is [[42,6,6]] and [[56,8,6]], both 1/14.", fontsize=7.5, color=MUTED)
    return _save(fig, path)

def _save(fig, path):
    import matplotlib.pyplot as plt
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path

def tables(g1, g2) -> str:
    out = ["## Goal 1 (p = 10⁻³)", "", "| code | physical qubits per logical | per logical per round | source |",
           "|---|---|---|---|"]
    out += [f"| {r['code']} | {r['qubits_per_logical']:.0f} | {r['per_round']:.2e} | {r['source']} |" for r in g1]
    out += ["", "The completed [[42,6,6]] sweep sampled p = 0.0018 and 0.0032. "
            "See the [measured memory comparisons](../udaya/presentation/memory/README.md). "
            "The Appendix C.4 value for [[56,8,6]] describes a transversal CNOT.", ""]
    out += ["## Goal 2", "", "| code | d | logical | physical | logical per physical |", "|---|---|---|---|---|"]
    out += [f"| {r['code']} | {r['d']} | {r['logical']} | {r['physical']} | {r['rate']:.4f} |" for r in g2]
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    csv = sys.argv[1] if len(sys.argv) > 1 else "results/memory/surface.csv"
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "docs/goals")
    g1, g2 = goal1_rows([csv]), goal2_rows()
    print(plot_goal1(g1, out / "goal1_error_vs_qubits.png"))
    print(plot_goal2(g2, out / "goal2_rate_vs_distance.png"))
    (out / "goals.md").write_text(tables(g1, g2) + "\n", encoding="utf-8")
    print(out / "goals.md")