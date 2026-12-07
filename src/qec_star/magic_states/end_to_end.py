# Transversal architecture for megaquop-scale quantum simulation with neutral atoms
# https://arxiv.org/html/2509.18294v2

# we're going to focus on end-to-end (physical qubits, per-shot runtime) for the 8x8 TFIM,
# swept over the number of magic-state factories, for the two STAR architectures of Figure 5
#   tfim.py              logical circuit (step 2d)
#   rus.py               one R_Z through the RUS ladder (steps 2b, 2c)
#   error_budget.py      eps_gate (step 2e), not needed here but printed next to the sweep
#   hardware/resources.py   star_data_qubits, star_resources = Equations D14-D15, REUSED not rewritten

# 1. The two equations (Appendix D.5)
# Q_phys = 2 (Q_data + Q_magic)                                   Equation D14
# t_run  = (V_RZ / Q_magic + V_Cliff / Q_data) * t_cycle           Equation D15
#   Q_data  = n_logical * n/k                      (star_data_qubits)
#   Q_magic = n_factories * n_factory
#   the 2 in D14 stands in for the syndrome ancillas
# bicycle chain only: two algorithm instances run on the left/right halves of every block, so the
# hardware holds 2 * Q_phys and the per-shot time is t_run / 2 (star_resources(parallel_shots=2))
# Ref: Appendix D.5, and Section 3.B "we report its total per-shot runtime ... divided by two"

# 2. What the paper does NOT write down, and what we use (ALL ASSUMPTIONS, see the tests)
# a) factory size n_factory and how many R_Z one factory makes at once (slots)
#    surface d = 9:   one patch, d^2 = 81 data qubits, 1 slot           (2509.18294 STAR)
#    bicycle [[56,8,6]]: one block, 56 data, 8 logical slots, SHARED by the two instances,
#                     so per instance n_factory = 28 data and 4 slots
#    this is the only split that reproduces both ends of the paper's range:
#    Q_hw = 2 * 2 * (448 + 28 f) = 1,904 at f = 1 and 3,584 at f = 16 (= 64 logicals / 4 slots)
# b) V_RZ, the rotation volume in qubit-cycles
#    one factory runs its slots as PARALLEL RUS ladders (Section 2.B, Appendix C): at level j every
#    logical still alive injects together, an attempt is kept with s = p_init * p_TMR(alpha_j)^n
#    for n alive logicals, and each logical goes on to the next level with probability 1/2
#    expected cycles of one batch = sum_j sum_n P(n alive at level j) * (cycles_per_attempt / s + teleport)
#      P(n alive at level j) = Binomial(slots, 2^-j)
#    V_RZ = sum over angles (count / slots) * n_factory * cycles_per_batch
#    with 1 slot this is exactly rus.expected_cost()["cycles"]
# c) V_Cliff = Q_data * (Clifford layers), one SE cycle per transversal Clifford layer
#    (algorithmic fault tolerance: 1 SE round per gate, Section 3 intro); the cyclic shifts cost
#    shift_cycles each (default 0: an automorphism is a relabel / AOD move, not an SE round)

# 3. Targets (Section 3.B, Figure 5, TFIM, f = 0)
#   bicycle chain STAR: 1,904-3,584 physical qubits, 8-116 s per shot
#   surface STAR:       ~5.5x the qubits

import math
from dataclasses import dataclass
from ..hardware.models import nonnegative
from ..hardware.resources import bicycle_block, star_data_qubits, star_resources, surface_block
from . import rus
from .surface_star import p_tmr
from .tfim import TFIMCounts, paper_counts

P0 = 1e-3
PAPER_BICYCLE_QUBITS = (1904, 3584) # Section 3.B
PAPER_BICYCLE_SECONDS = (8.0, 116.0) # Section 3.B, per shot, (most factories, one factory)
PAPER_QUBIT_RATIO = 5.5 # Section 3.B, surface / bicycle


@dataclass(frozen=True)
class Architecture:
    # One STAR architecture

    # name is a String
    # code is a RusCode from rus.py (C(M), p_init, cycles per attempt, teleport CNOT error, fold period)
    # block is a BlockFootprint from hardware/resources.py, used for Q_data = n_logical * n/k
    # n_factory is an Integer: data qubits of ONE factory, per algorithm instance
    # slots is an Integer: R_Z one factory prepares in parallel, per instance
    # cycle_ms is a Float: one syndrome-extraction cycle (1 ms surface, 2 ms bicycle, Section 3.B)
    # parallel_shots is an Integer: 2 for the bicycle chain (left/right halves), 1 for surface
    name: str
    code: rus.RusCode
    block: object
    n_factory: int
    slots: int
    cycle_ms: float
    parallel_shots: int

    def __post_init__(self):
        if type(self.n_factory) is not int or self.n_factory < 1:
            raise ValueError("n_factory must be a positive integer")
        if type(self.slots) is not int or self.slots < 1:
            raise ValueError("slots must be a positive integer")
        nonnegative(self.cycle_ms, "cycle_ms")


def bicycle_architecture(code: rus.RusCode | None = None) -> Architecture:
    # bicycle chain STAR, [[56,8,6]] blocks, 2 ms cycle, two instances
    block = bicycle_block(4, 7)
    return Architecture("bicycle chain STAR d = 6", code or rus.paper_codes()["bicycle"], block,
                        n_factory=block.data // 2, slots=block.logical // 2, cycle_ms=2.0,
                        parallel_shots=2)

def surface_architecture(code: rus.RusCode | None = None, d: int = 9) -> Architecture:
    # surface STAR, one d x d patch per factory, 1 ms cycle, one instance
    block = surface_block(d)
    return Architecture(f"surface STAR d = {d}", code or rus.paper_codes()["surface"], block,
                        n_factory=block.data, slots=1, cycle_ms=1.0, parallel_shots=1)


def batch_cycles(code: rus.RusCode, theta: float, slots: int, p: float = P0,
                 teleport_cycles: float = 1.0) -> float:
    # batch_cycles: RusCode + Float + Integer (+ Float + Float) -> Float
    # expected SE cycles for one factory to finish `slots` R_Z(theta) ladders run in parallel
    # see header 2b. Ref: Equation C2 (the depth), Equation C6 (s = p_init * p_TMR^N)
    if type(slots) is not int or slots < 1:
        raise ValueError("slots must be a positive integer")
    total = 0.0
    for lv in rus.ladder(code, theta, p):
        if lv["M"] is None: # ladder reached a free Clifford: nothing left to inject
            break
        q = 2.0 ** -lv["level"] # chance one logical is still alive at this level
        p_one = p_tmr(abs(lv["alpha"]), lv["M"])
        for n in range(1, slots + 1):
            alive = math.comb(slots, n) * q ** n * (1 - q) ** (slots - n)
            s = code.p_init(p) * p_one ** n
            total += alive * (code.cycles_per_attempt / s + teleport_cycles)
    return total

def rotation_volume(counts: TFIMCounts, arch: Architecture, p: float = P0) -> float:
    # rotation_volume: TFIMCounts + Architecture (+ Float) -> Float
    # V_RZ in qubit-cycles, header 2b
    return sum(n / arch.slots * arch.n_factory * batch_cycles(arch.code, theta, arch.slots, p)
               for theta, n in counts.angles.items())

def clifford_cycles(counts: TFIMCounts, shift_cycles: float = 0.0) -> float:
    # clifford_cycles: TFIMCounts (+ Float) -> Float
    # SE cycles of Clifford layers, header 2c
    nonnegative(shift_cycles, "shift_cycles")
    return counts.cnot_layers + counts.h_layers + shift_cycles * counts.shift_layers


@dataclass(frozen=True)
class Point:
    # One point on a Figure 5 curve
    n_factories: int
    physical_qubits: int # whole hardware, both instances for the bicycle chain
    seconds_per_shot: float
    q_data: float
    q_magic: float


def sweep(arch: Architecture, counts: TFIMCounts | None = None, p: float = P0,
          shift_cycles: float = 0.0, factories=None) -> list:
    # sweep: Architecture (+ TFIMCounts + Float + Float + range) -> List of Points
    # n_factories from 1 until every logical has its own slot (n_logical / slots)
    # Ref: Appendix D.5 "We sweep n_factories from 1 to n_logical"
    counts = counts or paper_counts()
    q_data = star_data_qubits(counts.n_logical, arch.block)
    v_rz = rotation_volume(counts, arch, p)
    v_cliff = q_data * clifford_cycles(counts, shift_cycles)
    top = math.ceil(counts.n_logical / arch.slots)
    out = []
    for f in (factories or range(1, top + 1)):
        q_magic = f * arch.n_factory
        r = star_resources(q_data=q_data, q_magic=q_magic, v_rz=v_rz, v_cliff=v_cliff,
                           cycle_ms=arch.cycle_ms, parallel_shots=arch.parallel_shots)
        out.append(Point(f, r.physical_qubits, r.seconds_per_shot, q_data, q_magic))
    return out


def summary(counts: TFIMCounts | None = None) -> str:
    # summary: (TFIMCounts) -> String
    counts = counts or paper_counts()
    bike, surf = sweep(bicycle_architecture(), counts), sweep(surface_architecture(), counts)
    def row(name, pts, paper_q, paper_t):
        return (f"| {name} | {pts[0].physical_qubits:,}-{pts[-1].physical_qubits:,} | {paper_q} | "
                f"{pts[-1].seconds_per_shot:.1f}-{pts[0].seconds_per_shot:.1f} | {paper_t} |")
    ratio_lo = surf[0].physical_qubits / bike[0].physical_qubits
    ratio_hi = surf[-1].physical_qubits / bike[-1].physical_qubits
    out = ["| architecture | physical qubits | paper | seconds per shot | paper |", "|---|---|---|---|---|",
           row("bicycle chain STAR d = 6", bike, "1,904-3,584", "8-116"),
           row("surface STAR d = 9", surf, "~5.5x bicycle", "-"),
           "", f"surface / bicycle qubits: {ratio_lo:.2f}x (1 factory) to {ratio_hi:.2f}x (all factories), paper ~5.5x",
           "", "| factories | bicycle qubits | bicycle s/shot | surface factories | surface qubits | surface s/shot |",
           "|---|---|---|---|---|---|"]
    for f in (1, 2, 4, 8, 16):
        b = bike[f - 1]
        s = surf[min(len(surf), f * 4) - 1] # same number of magic slots: 4 surface patches per bicycle factory
        out.append(f"| {f} | {b.physical_qubits:,} | {b.seconds_per_shot:.1f} | {s.n_factories} | "
                   f"{s.physical_qubits:,} | {s.seconds_per_shot:.1f} |")
    return "\n".join(out)


if __name__ == "__main__":
    print(summary())