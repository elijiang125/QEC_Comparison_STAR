# Fast and Parallel High-Rate STAR Architecture for Megaquop Quantum Simulation
# https://arxiv.org/html/2606.25011v1

# gate-level error budget for the TFIM run (Eqs D11-D12)
# lives in magic_states/ next to the rest of the STAR cost layer:
#   tfim.py      the logical circuit: n_cliff Cliffords, M_R rotations and their angles (step 2d)
#   rus.py       the error of ONE R_Z(theta) through the repeat-until-success ladder (steps 2b, 2c)
#   this file    adds every gate up into the circuit error eps_gate

# 1. How errors combine (Eq D11)
# every logical gate i fails independently with probability p_i, so
#   p_total = 1 - prod_i (1 - p_i)
# computed with log1p so 14,000 tiny p_i don't lose precision
# Ref: App D.3 Eq D11 "errors compose under independent failure"

# 2. The two kinds of gates (App D.3)
# Clifford gates: H, S, CNOT. Per-gate error depends on the code
#   p_Clifford = 1 - prod over Cliffords (1 - p_gate)        (the "summing the Clifford gate errors")
# R_Z(theta): per-gate error from the RUS ladder, rus.expected_cost(code, theta)["error"]
#   eps_RZ = 1 - prod over rotations (1 - p_RZ(theta))
# eps_gate = 1 - (1 - p_Clifford)(1 - eps_RZ)
# Ref: App D.3, and Sec III.B "circuit errors eps_gate = 0.43 ... composed of logical Clifford errors
# and rotation resource state errors"

# 3. Eq D12 the other way round
# the paper also uses D11 backwards: fix eps_gate, then eps_RZ = eps_gate - p_Clifford is what's
# left for the rotations. rz_budget() does that, it's what the T-count architectures need (D4, D13)
# Ref: Eq D12

# 4. Per-gate Clifford errors (CliffordRates)
# cnot is the logical error of one logical CNOT. The paper quotes it "per logical qubit"
#   (Fig 4a normalises by N = 2k), and we charge it ONCE per CNOT gate (ASSUMPTION: charging it
#   twice moves bicycle eps_gate by 0.002 and surface by ~0.04)
# bicycle d = 6:  CNOT ~1e-7  (App C.4 p. 24, "simulated, k = 8 MLE, d = 6, p = 1e-3")
# surface d = 9:  CNOT ~4e-6  (App C.4 p. 24),  transversal H / S ~1e-6 (App C.4 p. 25)
# bicycle H: the paper gives no number, we use the CNOT value (ASSUMPTION, it's 1e-7 either way
#   and moves eps_gate by < 0.001)
# these are the same numbers rus.paper_codes() uses for the teleportation CNOT

# 5. Targets (Sec III.B)
#   bicycle chain STAR: eps_gate = 0.43 for the TFIM
#   surface STAR:       eps_gate = 0.46 for the TFIM
#   NOTE the Fig 5 caption puts surface STAR at 0.32 instead (flagged in docs/udaya/RESEARCH.md),
#   and our surface number lands ABOVE both, see summary()

import math
from dataclasses import dataclass
from ..hardware.models import probability
from . import rus
from .tfim import TFIMCounts, paper_counts

P0 = 1e-3 # physical error rate, Sec III intro
PAPER_EPS_GATE = {"bicycle": 0.43, "surface": 0.46} # Sec III.B, TFIM


def total_error(errors: dict) -> float:
    # total_error: Dictionary -> Float
    # errors maps a per-gate error p_i to how many gates have it, returns 1 - prod (1 - p_i)^count
    # Ref: Eq D11
    log_ok = 0.0
    for p, count in errors.items():
        probability(p, "per-gate error")
        if type(count) is not int or count < 0:
            raise ValueError("gate counts must be nonnegative integers")
        if p == 1 and count:
            return 1.0
        log_ok += count * math.log1p(-p)
    return -math.expm1(log_ok)

def combine(*errors: float) -> float:
    # combine: Float... -> Float
    # 1 - prod (1 - e) for a handful of already-combined errors, e.g. p_Clifford and eps_RZ
    for e in errors:
        probability(e, "error")
    if any(e == 1 for e in errors):
        return 1.0
    return -math.expm1(sum(math.log1p(-e) for e in errors))

def rz_budget(eps_gate: float, p_clifford: float) -> float:
    # rz_budget: Float + Float -> Float
    # what's left for the rotations once the Cliffords have taken their share
    # Ref: Eq D12, eps_RZ = eps_gate - p_Clifford
    probability(eps_gate, "eps_gate")
    probability(p_clifford, "p_clifford")
    if p_clifford > eps_gate:
        raise ValueError("the Cliffords alone already use more than eps_gate")
    return eps_gate - p_clifford


@dataclass(frozen=True)
class CliffordRates:
    # Logical error of one Clifford gate on one code

    # name is a String for tables
    # cnot is a Float: one logical CNOT (Eq 3 uses 2 per ZZ rotation)
    # h is a Float: one logical H (2 per X rotation)
    name: str
    cnot: float
    h: float

    def __post_init__(self):
        probability(self.cnot, "cnot")
        probability(self.h, "h")


def paper_clifford_rates() -> dict:
    # paper_clifford_rates: () -> Dictionary
    # Ref: App C.4 pp. 24-25 (see header section 4)
    return {"bicycle": CliffordRates("bicycle chain d = 6", cnot=1e-7, h=1e-7),
            "surface": CliffordRates("surface d = 9", cnot=4e-6, h=1e-6)}


@dataclass(frozen=True)
class ErrorBudget:
    # The TFIM circuit error for one architecture

    # name is a String
    # p_rz is a Dictionary from angle (rad) to the per-R_Z error at that angle (from rus.py)
    # p_clifford is a Float: all Cliffords together (Eq D11 over n_cliff gates)
    # eps_rz is a Float: all rotations together (Eq D11 over M_R gates)
    # eps_gate is a Float: everything, 1 - (1 - p_clifford)(1 - eps_rz)
    # n_rz, n_cliff are Integers copied from the TFIMCounts, for the tables
    name: str
    p_rz: dict
    p_clifford: float
    eps_rz: float
    eps_gate: float
    n_rz: int
    n_cliff: int

    def mean_p_rz(self) -> float:
        # the average per-R_Z error, a quick number to compare with alpha * theta * p
        return -math.log1p(-self.eps_rz) / self.n_rz

    def rz_share(self) -> float:
        # fraction of eps_gate that comes from the rotations, on the log scale (they add there)
        if self.eps_gate == 0:
            return 0.0
        return math.log1p(-self.eps_rz) / math.log1p(-self.eps_gate)


def error_budget(counts: TFIMCounts, code: rus.RusCode, rates: CliffordRates,
                 p: float = P0, teleport_cycles: float = 1.0) -> ErrorBudget:
    # error_budget: TFIMCounts + RusCode + CliffordRates (+ Float + Float) -> ErrorBudget
    # combines the 2d counts with the 2c per-R_Z error and the per-Clifford errors
    # Ref: Eqs D11-D12
    probability(p, "p")
    p_rz = {theta: rus.expected_cost(code, theta, p, teleport_cycles)["error"] for theta in counts.angles}
    rz_errors: dict = {}
    for theta, n in counts.angles.items():
        rz_errors[p_rz[theta]] = rz_errors.get(p_rz[theta], 0) + n
    cliff_errors: dict = {}
    for p_gate, n in ((rates.cnot, counts.n_cnot), (rates.h, counts.n_h)):
        cliff_errors[p_gate] = cliff_errors.get(p_gate, 0) + n
    eps_rz = total_error(rz_errors)
    p_clifford = total_error(cliff_errors)
    eps_gate = combine(eps_rz, p_clifford)
    return ErrorBudget(name=rates.name, p_rz=p_rz, p_clifford=p_clifford, eps_rz=eps_rz,
                       eps_gate=eps_gate, n_rz=counts.n_rz, n_cliff=counts.n_cliff)


def tfim_budgets(fits: str = "paper", counts: TFIMCounts | None = None) -> dict:
    # tfim_budgets: (String + TFIMCounts) -> Dictionary
    # both architectures at the paper's TFIM point
    # fits = "paper" uses rus.paper_codes() (C(M), p_init from the paper)
    # fits = "ours" uses rus.our_codes() (our joint-MLE fits, needs results/magic_states/*.jsonl)
    # either way the Clifford errors are the paper's, we haven't simulated the CNOT gadgets yet
    if fits not in ("paper", "ours"):
        raise ValueError("fits must be 'paper' or 'ours'")
    counts = counts or paper_counts()
    codes = rus.paper_codes() if fits == "paper" else rus.our_codes()
    rates = paper_clifford_rates()
    return {k: error_budget(counts, codes[k], rates[k]) for k in ("bicycle", "surface")}


def summary(budgets: dict, title: str) -> str:
    # summary: Dictionary + String -> String
    out = [f"### {title}", "",
           "| | M_R | p_RZ at each angle | eps_RZ | n_Cliff | p_Clifford | eps_gate | paper eps_gate |",
           "|---|---|---|---|---|---|---|---|"]
    for k, b in budgets.items():
        angles = ", ".join(f"{e:.2e} @ {t:.4f}" for t, e in sorted(b.p_rz.items()))
        out.append(f"| {b.name} | {b.n_rz:,} | {angles} | {b.eps_rz:.3f} | {b.n_cliff:,} | "
                   f"{b.p_clifford:.4f} | **{b.eps_gate:.3f}** | {PAPER_EPS_GATE[k]} |")
    return "\n".join(out)


if __name__ == "__main__":
    print(summary(tfim_budgets("paper"), "Paper's fits (rus.paper_codes), paper's TFIM point (73 steps)"))
    print()
    try:
        print(summary(tfim_budgets("ours"), "Our joint-MLE fits (rus.our_codes), paper's TFIM point"))
    except Exception as err: # our fits need the result files and the plotting extras
        print(f"(our fits skipped: {err})")