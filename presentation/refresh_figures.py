"""Refresh the presentation plots and bicycle checkpoint from this checkout."""
import json
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.ticker import FuncFormatter
from qec_star.magic_states.end_to_end import bicycle_architecture, surface_architecture, sweep
from qec_star.simulation.simulate import load

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INK = "#293cff"
LIGHT = "#7786b7"
SERIF = FontProperties(fname=HERE / "assets/EBGaramond.ttf", size=15)

def axes(xlabel, ylabel):
    fig, ax = plt.subplots(figsize=(6.2, 3.65), layout="constrained")
    fig.patch.set_alpha(0)
    ax.patch.set_alpha(0)
    ax.set_xlabel(xlabel, fontproperties=SERIF)
    ax.set_ylabel(ylabel, fontproperties=SERIF)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#95a1bd")
    ax.tick_params(colors="#435071")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    return fig, ax

def save(fig, ax, name):
    ax.legend(frameon=False, prop=SERIF)
    fig.savefig(HERE / "assets" / name, format="svg", transparent=True)
    plt.close(fig)

def memory_plot():
    fig, ax = axes("Surface code distance", "Errors per logical qubit per round")
    points = load([ROOT / "results/adrian/surface.csv"])
    ax.set_yscale("log")
    for basis, offset, color, marker in (("X", -.12, LIGHT, "s"), ("Z", .12, INK, "o")):
        rows = sorted((r for r in points if r.p == .001 and r.basis == basis), key=lambda r:r.distance)
        y = [r.per_round for r in rows]
        err = [[r.per_round-r.per_round_interval[0] for r in rows],
               [r.per_round_interval[1]-r.per_round for r in rows]]
        ax.errorbar([r.distance+offset for r in rows], y, yerr=err, capsize=4, marker=marker,
                    ls="--" if basis=="X" else "-", linewidth=1.6, color=color, label=basis+" memory")
    ax.set_xticks([3,5,7])
    ax.set_xlim(2.5,7.5)
    save(fig, ax, "surface-memory.svg")

def factory_plot():
    fig, ax = axes("Physical atoms", "Seconds per shot")
    for arch, label, color, marker in ((bicycle_architecture(), "Bicycle", INK, "o"),
                                        (surface_architecture(), "Surface", LIGHT, "s")):
        points = sweep(arch)
        ax.plot([r.physical_qubits for r in points], [r.seconds_per_shot for r in points],
                marker=marker, markersize=3.0, color=color, label=label, linewidth=1.5)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([2000,4000,10000,20000])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_: f"{x/1000:g}k"))
    ax.set_yticks([10,30,100,300])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y,_: f"{y:g}"))
    save(fig, ax, "factory-sweep.svg")

def snapshot():
    source = ROOT / "results/memory/bicycle.csv"
    if source.is_file():
        points = load([source])
        if len(points) == 4:
            record = dict(stamp=datetime.now().astimezone().strftime("%d %b %Y · %H:%M %Z"),
                          complete=all(r.errors>=20 or r.shots>=1000000 for r in points),
                          rows=[[r.basis,f"{100*r.p:.2f}%",r.errors,r.shots] for r in points])
            (HERE / "checkpoint.js").write_text("const checkpoint = "+json.dumps(record, indent=2)+";\n")

if __name__ == "__main__":
    memory_plot()
    factory_plot()
    snapshot()
