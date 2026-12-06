"""Does the decoder explain our C(M) being above the paper's? BP+OSD vs exact MLE vs joint MLE.

    python -m qec_star.magic_states.decoder_comparison run  --workers 8
    python -m qec_star.magic_states.decoder_comparison plot

Every chunk is sampled once per decoder with the same seed, so all decoders
see the same shots. Points: both codes (bicycle l = 4, surface d = 9),
M = 1 and 3, p = 1e-3, theta/pi = 1/16 ... 1/256 (the range the paper fits
C(M) on). 1M-shot chunks until 50 BP+OSD errors or 30M shots.
Writes results/magic_states/decoders.jsonl and
docs/magic_states/figures/decoder_comparison.md.
"""
import argparse
import json
import math
import time
from functools import partial
from multiprocessing import Pool
from pathlib import Path

from . import fidelity_estimator as fe
from . import surface_fidelity_estimator as sfe
from .appendix_c_figures import FIGURES, P0
from .appendix_c_figures import MODEL as BICYCLE_MODEL
from .star import surface_model

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "magic_states" / "decoders.jsonl"
DECODERS = ("bposd", "mle", "mle_joint")
TARGET_ERRORS, MAX_SHOTS, CHUNK = 50, 30_000_000, 1_000_000
POINTS = [dict(code=code, M=M, p=P0, frac=2.0 ** -j)
          for code in ("bicycle", "surface") for M in (1, 3) for j in range(4, 9)]


def _key(pt):
    return (pt["code"], pt["M"], round(pt["p"], 12), round(pt["frac"], 12))


def _estimate(pt, seed, shots, decoder):
    theta = pt["frac"] * math.pi
    noise = dict(shots=shots, seed=seed, tmr_noise=True, projection_noise=True, decoder=decoder)
    if pt["code"] == "bicycle":
        return fe.estimate_infidelity(4, 7, pt["p"], theta, pt["M"], (0,), **noise)
    return sfe.estimate_infidelity(9, pt["p"], theta, pt["M"], **noise)


def run_point(pt: dict, target: int = TARGET_ERRORS, max_shots: int = MAX_SHOTS, chunk_shots: int = CHUNK) -> dict:
    t0 = time.time()
    tot = dict(shots=0, accepted=0, **{f"kept_{d}": 0 for d in DECODERS}, **{f"errors_{d}": 0 for d in DECODERS})
    chunk = 0
    while tot["errors_bposd"] < target and tot["shots"] < max_shots:
        seed = hash(_key(pt)) % 2 ** 31 + chunk
        for d in DECODERS:
            e = _estimate(pt, seed, chunk_shots, d)
            tot[f"kept_{d}"] += e.kept[0]
            tot[f"errors_{d}"] += e.errors[0]
        tot["shots"] += e.shots
        tot["accepted"] += e.accepted
        chunk += 1
    return {**pt, **tot, "seconds": round(time.time() - t0, 1)}


def load(path=RESULTS) -> dict:
    if not path.exists():
        return {}
    return {_key(r): r for r in map(json.loads, path.read_text().splitlines()) if r}


def run(workers: int, results: Path = RESULTS, target: int = TARGET_ERRORS, max_shots: int = MAX_SHOTS,
        chunk_shots: int = CHUNK) -> None:
    done = load(results)
    todo = sorted((pt for pt in POINTS if _key(pt) not in done), key=lambda pt: pt["frac"])
    print(f"{len(done)} points already done, {len(todo)} to run on {workers} workers")
    results.parent.mkdir(parents=True, exist_ok=True)
    job = partial(run_point, target=target, max_shots=max_shots, chunk_shots=chunk_shots)
    with Pool(workers) as pool, results.open("a") as out:
        for i, rec in enumerate(pool.imap_unordered(job, todo), 1):
            out.write(json.dumps(rec) + "\n")
            out.flush()
            counts = ", ".join(f"{d} {rec[f'errors_{d}']}" for d in DECODERS)
            print(f"[{i}/{len(todo)}] {rec['code']} M={rec['M']} theta=pi/{round(1 / rec['frac'])}: {counts} "
                  f"errors, {rec['shots']:,} shots, {rec['seconds']}s", flush=True)


def fit_C(rows, M, decoder):
    n = 2 * (1 - 1 / M)
    denom = sum(r[f"kept_{decoder}"] * r["p"] * (r["frac"] * math.pi) ** n for r in rows)
    return sum(r[f"errors_{decoder}"] for r in rows) / denom if denom else float("nan")


def plot(results: Path = RESULTS, figures: Path = FIGURES) -> None:
    recs = list(load(results).values())
    paper = {"bicycle": BICYCLE_MODEL().C, "surface": surface_model().C}
    out = ["# Decoder comparison: BP+OSD vs exact MLE vs joint MLE", "",
           "Same shots for every decoder (same seed per chunk). Noisy TMR and projection, p = 10⁻³,",
           "θ/π = 1/16 … 1/256. Bicycle: ℓ = 4, m = 7. Surface: d = 9.",
           "`mle` = most likely error on each readout separately; `mle_joint` = both readouts together",
           "(a Y counts as one error), as the paper does with Gurobi. Here: scipy HiGHS.", "",
           "## C(M) fitted at the fixed exponent 2(1 − 1/M)", "",
           "| code | M | BP+OSD | MLE | joint MLE | paper | errors (BP+OSD / MLE / joint) |",
           "|---|---|---|---|---|---|---|"]
    for code in ("bicycle", "surface"):
        for M in (1, 3):
            rows = [r for r in recs if r["code"] == code and r["M"] == M]
            if not rows:
                continue
            fits = [fit_C(rows, M, d) for d in DECODERS]
            errs = " / ".join(str(sum(r[f"errors_{d}"] for r in rows)) for d in DECODERS)
            ref = f"{paper[code][M]:.2f}" if M in paper[code] else "–"
            out.append(f"| {code} | {M} | " + " | ".join(f"{c:.2f}" for c in fits) + f" | {ref} | {errs} |")
    out += ["", "## Per point", "", "| code | M | θ/π | shots | BP+OSD | MLE | joint MLE |", "|---|---|---|---|---|---|---|"]
    for r in sorted(recs, key=lambda r: (r["code"], r["M"], -r["frac"])):
        out.append(f"| {r['code']} | {r['M']} | 1/{round(1 / r['frac'])} | {r['shots']:,} | "
                   + " | ".join(f"{r[f'errors_{d}']}/{r[f'kept_{d}']}" for d in DECODERS) + " |")
    figures.mkdir(parents=True, exist_ok=True)
    (figures / "decoder_comparison.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m qec_star.magic_states.decoder_comparison")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="simulate the points (resumes)")
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--max-shots", type=int, default=MAX_SHOTS)
    r.add_argument("--chunk", type=int, default=CHUNK)
    r.add_argument("--target-errors", type=int, default=TARGET_ERRORS)
    r.add_argument("--results", type=Path, default=RESULTS)
    q = sub.add_parser("plot", help="write the table")
    q.add_argument("--results", type=Path, default=RESULTS)
    q.add_argument("--out", type=Path, default=FIGURES)
    args = parser.parse_args(argv)
    if args.cmd == "run":
        run(args.workers, args.results, args.target_errors, args.max_shots, args.chunk)
    else:
        plot(args.results, args.out)


if __name__ == "__main__":
    main()
