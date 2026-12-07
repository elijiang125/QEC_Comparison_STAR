# Fast and Parallel High-Rate STAR Architecture for Megaquop Quantum Simulation
# https://arxiv.org/html/2606.25011v1

# we're replacing the paper's Clifford errors for our measured ones
#   simulation/simulate.py   memory sweeps -> sinter CSVs (results/memory/*.csv)
#   this file                CSV -> per-round memory error -> CliffordRates / RusCode
#   error_budget.py          eps_gate (step 2e) with whatever rates it is given
#   end_to_end.py            Figure 5 sweep (step 2f) with whatever RusCode it is given

# 1. Memory error per logical qubit per round
# simulate.py stores X- and Z-basis memory separately. A logical qubit holding an unknown
# state fails if EITHER flips, so per_round = rate_X + rate_Z (each already divided by k * rounds)
# Ref: Section 3.A "LER/(N r)" with r = 3d, N = k; Figure 8

# 2. Getting to the p we need (usually p = 1e-3)
# if the CSV has that p, use it. If not (d = 9 at 1e-3 takes hours), fit
#   per_round(p) = A * p^b       (a straight line on the log-log plot of Figure 8)
# through every p that saw at least min_errors failures, and read it off at p
# the fit is reported with the points it used, so an extrapolation is never hidden

# 3. From memory to Clifford errors: a PROXY until the CNOT gadget is simulated
# a transversal CNOT is one gate layer + one SE round on two blocks (Section 3 intro, algorithmic FT)
#   p_CNOT ~ cnot_rounds * 2 * per_round      (2 logical qubits, cnot_rounds = 1 SE round each)
#   p_H    ~ h_rounds * per_round
# this ignores the extra faults of the CNOT layer itself, so it UNDERESTIMATES p_CNOT;
# the subtraction-method gadget (todo sections 3-4) replaces it. Every result built on it says "proxy"
# Ref: Section 3.A and Equations 1-2 of 2509.18294 for the subtraction method

# 4. Idle error (our extension, the paper doesn't charge it)
# logicals waiting for magic states still sit through SE rounds:
#   idle = 1 - (1 - per_round)^(n_logical * cycles)
# reported next to eps_gate, never folded into it silently

import math
from dataclasses import dataclass, replace
from ..hardware.models import nonnegative, probability
from . import rus
from .error_budget import CliffordRates, ErrorBudget, error_budget, paper_clifford_rates
from .tfim import TFIMCounts, paper_counts

P0 = 1e-3


@dataclass(frozen=True)
class MemoryRate:
    # One code's measured memory error at one p

    # family is a String: "surface" or "bicycle"
    # distance is an Integer
    # p is a Float: the physical error rate it is quoted at
    # per_round is a Float: per logical qubit per round, X + Z
    # source is a String: "measured" (p was sampled) or "fit A p^b over p = ..." (extrapolated)
    family: str
    distance: int
    p: float
    per_round: float
    source: str


def load_points(paths) -> list:
    # load_points: List of paths -> List of simulate.Point
    from ..simulation.simulate import load
    return load([str(x) for x in paths])

def _per_round_by_p(points, family: str, distance: int, min_errors: int) -> dict:
    # per_round_by_p: -> Dictionary from p to (X + Z per-round rate)
    by_p: dict = {}
    for q in points:
        if q.family != family or q.distance != distance:
            continue
        by_p.setdefault(q.p, {})[q.basis] = q
    out = {}
    for p, bases in by_p.items():
        if set(bases) != {"X", "Z"} or any(b.errors < min_errors for b in bases.values()):
            continue
        out[p] = sum(b.per_round for b in bases.values())
    return out

def memory_rate(points, family: str, distance: int, p: float = P0, min_errors: int = 20) -> MemoryRate:
    # memory_rate: List of Points + String + Integer (+ Float + Integer) -> MemoryRate
    # measured value at p if it is there, otherwise the A p^b fit (header sections 1-2)
    probability(p, "p")
    rates = _per_round_by_p(points, family, distance, min_errors)
    for q, r in rates.items():
        if math.isclose(q, p, rel_tol=1e-9):
            return MemoryRate(family, distance, p, r, "measured")
    if len(rates) < 2:
        raise ValueError(f"{family} d = {distance}: need p = {p:g} or two p values with "
                         f">= {min_errors} failures in both bases, have {sorted(rates)}")
    xs = [math.log(q) for q in rates]
    ys = [math.log(r) for r in rates.values()]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    log_a = my - b * mx
    ps = ", ".join(f"{q:g}" for q in sorted(rates))
    return MemoryRate(family, distance, p, math.exp(log_a + b * math.log(p)),
                      f"fit A p^{b:.2f} over p = {ps}")


def proxy_clifford_rates(rate: MemoryRate, cnot_rounds: float = 1.0, h_rounds: float = 1.0) -> CliffordRates:
    # proxy_clifford_rates: MemoryRate (+ Float + Float) -> CliffordRates
    # header section 3, a LOWER estimate until the CNOT gadget exists
    nonnegative(cnot_rounds, "cnot_rounds")
    nonnegative(h_rounds, "h_rounds")
    cnot = 1 - (1 - rate.per_round) ** (2 * cnot_rounds)
    h = 1 - (1 - rate.per_round) ** h_rounds
    return CliffordRates(f"{rate.family} d = {rate.distance} (memory proxy)", cnot=cnot, h=h)

def with_cnot_error(code: rus.RusCode, cnot_error: float) -> rus.RusCode:
    # with_cnot_error: RusCode + Float -> RusCode
    # same injection fits, our teleportation-CNOT error instead of the paper's
    probability(cnot_error, "cnot_error")
    return replace(code, cnot_error=cnot_error)

def idle_error(rate: MemoryRate, n_logical: int, cycles: float) -> float:
    # idle_error: MemoryRate + Integer + Float -> Float
    # header section 4
    nonnegative(cycles, "cycles")
    if type(n_logical) is not int or n_logical < 1:
        raise ValueError("n_logical must be a positive integer")
    return -math.expm1(n_logical * cycles * math.log1p(-rate.per_round))


def measured_budget(rate: MemoryRate, counts: TFIMCounts | None = None,
                    codes: dict | None = None) -> ErrorBudget:
    # measured_budget: MemoryRate (+ TFIMCounts + Dictionary) -> ErrorBudget
    # eps_gate with our proxy Clifford rates, used for the gates AND the teleportation CNOT
    counts = counts or paper_counts()
    codes = codes or rus.paper_codes()
    rates = proxy_clifford_rates(rate)
    code = with_cnot_error(codes[rate.family], rates.cnot)
    return error_budget(counts, code, rates)


def summary(paths, p: float = P0) -> str:
    # summary: List of paths (+ Float) -> String
    points = load_points(paths)
    paper = paper_clifford_rates()
    out = ["| code | per logical per round | source | proxy p_CNOT | paper p_CNOT | eps_gate (proxy) | eps_gate (paper rates) |",
           "|---|---|---|---|---|---|---|"]
    for family, d in (("surface", 9), ("bicycle", 6)):
        try:
            r = memory_rate(points, family, d, p)
        except ValueError as err:
            out.append(f"| {family} d = {d} | - | {err} | - | {paper[family].cnot:.1e} | - | - |")
            continue
        mine = measured_budget(r)
        theirs = error_budget(paper_counts(), rus.paper_codes()[family], paper[family])
        out.append(f"| {family} d = {d} | {r.per_round:.2e} | {r.source} | {proxy_clifford_rates(r).cnot:.1e} | "
                   f"{paper[family].cnot:.1e} | {mine.eps_gate:.3f} | {theirs.eps_gate:.3f} |")
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    print(summary(sys.argv[1:] or ["results/memory/surface.csv"]))