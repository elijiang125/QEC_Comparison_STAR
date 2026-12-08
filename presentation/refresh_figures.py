"""Refresh the presentation plots and bicycle checkpoint from this checkout."""
import hashlib
import json
import math
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.ticker import FuncFormatter, NullFormatter
from qec_star.magic_states.end_to_end import bicycle_architecture, surface_architecture, sweep
from qec_star.simulation.simulate import load
from qec_star.hardware.experiments import wilson_interval
from scipy.stats import chi2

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
    ax.tick_params(colors="#435071", labelsize=12)
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    return fig, ax

def save(fig, ax, name):
    ax.legend(frameon=False, prop=SERIF)
    path = HERE / "assets" / name
    with matplotlib.rc_context({"svg.hashsalt": "star-talk"}):
        fig.savefig(path, format="svg", transparent=True, metadata={"Date": None})
    path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines())+"\n")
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

def scenario_plot():
    data = json.loads((ROOT / "docs/udaya/figures/analytic.json").read_text())
    scenarios = ["asym/two_qubit_x2", "asym/idle_x4", "lit/rb87_mixed"]
    fig, ax = axes("", "Faults relative to baseline")
    fig.set_size_inches(9, 3.2)
    for architecture, name, offset, color in (
        ("surface d=9", "Surface", -.18, LIGHT),
        ("bicycle [[56,8,6]]", "Bicycle", .18, INK),
    ):
        ratios = data["relative_expected_faults"][architecture]
        values = [1.0] + [ratios[key] for key in scenarios]
        bars = ax.bar([i + offset for i in range(4)], values, width=.34, color=color, label=name)
        ax.bar_label(bars, fmt="%.2f", padding=2, fontsize=12)
    ax.set_xticks(range(4), ["Baseline", "2× gate noise", "4× idle noise", "Rb-87 profile"])
    ax.set_ylim(0, 2.35)
    ax.set_axisbelow(True)
    save(fig, ax, "noise-scenarios.svg")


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
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_: f"{x/1000:g}k"))
    ax.set_yticks([10,30,100,300])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y,_: f"{y:g}"))
    save(fig, ax, "factory-sweep.svg")

def fidelity_plot():
    raw = ROOT / "results/magic_states/decoders.jsonl"
    records = {(r["code"],r["M"],r["p"],r["frac"]):r
               for r in map(json.loads,raw.read_text().splitlines())}.values()
    fig, ax = axes("Rotation angle θ / π", "Conditional resource-state infidelity")
    summaries = {}
    for code, color, marker in (("bicycle", INK, "o"), ("surface", "#995124", "s")):
        rows = sorted((r for r in records if r["M"] == 3 and r["code"] == code), key=lambda r:r["frac"])
        x = [r["frac"] for r in rows]
        counts = [(r["errors_mle_joint"], r["kept_mle_joint"]) for r in rows]
        y = [e/n for e,n in counts]
        bounds = [wilson_interval(e,n) for e,n in counts]
        errors = [[v-lo for v,(lo,hi) in zip(y,bounds)], [hi-v for v,(lo,hi) in zip(y,bounds)]]
        events = sum(e for e,n in counts)
        # Same fixed-exponent fit as decoder_comparison.fit_C for M = 3.
        exposure = sum(r["kept_mle_joint"]*r["p"]*(math.pi*r["frac"])**(4/3) for r in rows)
        coefficient = events / exposure
        # Conditional Poisson count interval with fixed exponent and retained exposures.
        interval = chi2.ppf([0.025,0.975], [2*events,2*(events+1)])/(2*exposure)
        summaries[code] = [round(coefficient,2), *[round(v,2) for v in interval]]
        ax.errorbar(x,y,yerr=errors,fmt=marker,capsize=3,color=color,label=code.capitalize())
        ax.plot(x,[coefficient*.001*(math.pi*v)**(4/3) for v in x],color=color,linewidth=1.2)
    ax.set_xscale("log",base=2)
    ax.set_yscale("log")
    ax.set_xticks(x, [f"1/{round(1/v)}" for v in x])
    save(fig,ax,"joint-fidelity.svg")
    return summaries


def chart_traces():
    """Export just the plotted data paths. Axes, labels and error bars stay visible."""
    from qec_star.simulation.objectives import goal1_rows, goal2_rows, plot_goal1, plot_goal2
    from qec_star.simulation.simulate import plot_curves

    surface = [ROOT / "results/memory/surface.csv"]
    assets = HERE / "assets"
    sources = {"sensitivity": assets / "noise-scenarios.svg", "factory": assets / "factory-sweep.svg",
               "crossCheck": assets / "surface-memory.svg", "fits": assets / "joint-fidelity.svg"}
    traces = {}
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        sources.update({name: directory / (name + ".svg") for name in ("curves", "costCurve", "encoding")})
        # The three PNGs on these slides use these same plots and axes.
        plot_curves(load(surface), sources["curves"])
        plot_goal1(goal1_rows(surface), sources["costCurve"])
        plot_goal2(goal2_rows(), sources["encoding"])
        for scene, source in sources.items():
            root = ElementTree.parse(source).getroot()
            panels = []
            for axes_group in root.findall(".//{*}g"):
                if not axes_group.get("id", "").startswith("axes_"):
                    continue
                paths = []
                for artist in axes_group:
                    prefix = "patch_" if scene == "sensitivity" else "line2d_"
                    if artist.get("id", "").startswith(prefix):
                        paths.extend(" ".join(path.attrib["d"].split()) for path in artist.findall("{*}path")
                                     if path.get("clip-path"))
                if not paths:
                    raise ValueError(f"No data paths found in {source.name}")
                panels.append(paths)
            traces[scene] = {"viewBox": root.attrib["viewBox"], "panels": panels}
    (HERE / "chart-traces.js").write_text("const chartTraces = " + json.dumps(traces, indent=2) + ";\n")


def snapshot(fits):
    source = max((HERE/"data").glob("bicycle-*.csv"))
    points = load([source])
    expected = {(b,p) for b in ("X","Z") for p in (.0018,.0032)}
    assert len(points)==4 and {(r.basis,r.p) for r in points} == expected
    assert all(r.k==6 and r.rounds==18 and r.decoder=="tesseract_beam5" for r in points)
    filename = source.relative_to(ROOT).as_posix()
    revision = subprocess.check_output(["git","log","-1","--format=%H","--",filename],cwd=ROOT,text=True).strip()
    committed = subprocess.check_output(["git","show",f"{revision}:{filename}"],cwd=ROOT)
    if committed != source.read_bytes():
        raise ValueError("Commit the raw snapshot before generating its permalink")
    capture = datetime.strptime(source.stem.removeprefix("bicycle-"),"%Y%m%dT%H%M%S%z")
    record = dict(stamp=capture.strftime("%d %b %Y · %H:%M UTC%z"),
                  source=f"https://github.com/elijiang125/QEC_Comparison_STAR/blob/{revision}/{filename}",
                  sha256=hashlib.sha256(committed).hexdigest(), fits=fits,
                  complete=all(r.errors>=20 or r.shots>=1000000 for r in points),
                  rows=[[r.basis,f"{100*r.p:.2f}%",r.errors,r.shots,r.per_round,*r.per_round_interval] for r in points])
    baseline = load([ROOT / "results/memory/surface.csv"])
    record["surfaceD7"] = [[r.basis, f"{100*r.p:.2f}%", r.per_round, *r.per_round_interval]
                           for r in baseline if r.distance == 7 and (r.basis, r.p) in expected]
    assert len(record["surfaceD7"]) == len(expected)
    (HERE/"checkpoint.js").write_text("const checkpoint = "+json.dumps(record,indent=2)+";\n")


if __name__ == "__main__":
    scenario_plot()
    memory_plot()
    factory_plot()
    snapshot(fidelity_plot())
    chart_traces()
