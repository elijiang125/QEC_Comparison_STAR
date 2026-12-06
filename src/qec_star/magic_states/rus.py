"""Repeat-until-success (RUS) R_Z gate cost, Appendix C.4 and Figs. 18-19.

A resource state |m_alpha> teleported onto data applies R_Z(+alpha) or, with
probability 1/2, R_Z(-alpha) (Fig. 9). A wrong sign is fixed by teleporting
2 alpha next, so one logical R_Z(theta) runs the ladder

    phi_0 = theta,  phi_{j+1} = 2 alpha_j

At every level the angle is folded onto the code's free Clifford rotations:
alpha_j = phi_j - n_j T with T = pi for the bicycle chain (R_Z(pi) = Z, a free
Pauli-frame update) and T = pi/2 for the surface code (R_Z(pi/2) = S, a
transversal Clifford with error ~1e-6). The ladder ends when alpha_j = 0.

Each injected level costs
    error   eps(alpha) + eps_CNOT        eps = min over M in {1, 3} of C(M) p |alpha|^{2(1-1/M)}
    cycles  cycles_per_attempt / s + teleport_cycles,   s = p_init p_TMR(alpha; M)
and is reached with probability 2^-j, which gives the expectations below. The
paper samples the ladder stochastically; monte_carlo() does the same and must
agree with expected_cost().

teleport_cycles (default 1, one syndrome cycle for the teleportation CNOT and
readout) is our assumption: the paper does not state it.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from .surface_star import p_tmr

P0 = 1e-3
MAX_LEVELS = 64


@dataclass(frozen=True)
class RusCode:
    """Everything the RUS ladder needs about one code at one set of fits."""
    name: str
    C: dict                         # {M: C(M)}, eps = C(M) p |alpha|^{2(1-1/M)}
    gamma_nloc: float               # p_init(p) = exp(-gamma_nloc p)
    cycles_per_attempt: int         # syndrome cycles per preparation attempt
    cnot_error: float               # logical error of one teleportation CNOT, per logical
    period: float                   # free Clifford rotation step: pi (Z) or pi/2 (S)
    clifford_error: float = 0.0     # error of R_Z(period) when it is not a Pauli (surface S)
    Ms: tuple = field(default=(1, 3))

    def p_init(self, p: float) -> float:
        return math.exp(-self.gamma_nloc * p)

    def injection(self, alpha: float, p: float) -> tuple:
        """(eps, M, success) for one injection at |alpha|, with the M of lowest eps."""
        a = abs(alpha)
        eps, M = min((self.C[M] * p * a ** (2 * (1 - 1 / M)), M) for M in self.Ms)
        return eps, M, self.p_init(p) * p_tmr(a, M)

    def fold(self, phi: float) -> tuple:
        """phi = n * period + alpha with |alpha| <= period / 2."""
        n = round(phi / self.period)
        alpha = phi - n * self.period
        return n, (0.0 if abs(alpha) < 1e-12 else alpha)

    def clifford_cost(self, n: int) -> float:
        # R_Z(n pi) is a Pauli (free); for period pi/2 an odd n leaves one S
        return self.clifford_error if self.period < math.pi and n % 2 else 0.0


def ladder(code: RusCode, theta: float, p: float = P0, levels: int = MAX_LEVELS) -> list:
    """The levels a ladder can reach: dicts with the folded angle, M, eps, success and reach probability."""
    out, phi, reach = [], theta, 1.0
    for j in range(levels):
        n, alpha = code.fold(phi)
        level = dict(level=j, phi=phi, alpha=alpha, reach=reach, clifford=code.clifford_cost(n))
        if alpha == 0.0:
            out.append({**level, "M": None, "eps": 0.0, "success": 1.0})
            break
        eps, M, s = code.injection(alpha, p)
        out.append({**level, "M": M, "eps": eps, "success": s})
        phi, reach = 2 * alpha, reach / 2
    return out


def expected_cost(code: RusCode, theta: float, p: float = P0, teleport_cycles: float = 1.0) -> dict:
    """Expected per-R_Z logical error, syndrome cycles and injections."""
    error = cycles = injections = 0.0
    for lv in ladder(code, theta, p):
        error += lv["reach"] * lv["clifford"]
        if lv["M"] is None:
            continue
        error += lv["reach"] * (lv["eps"] + code.cnot_error)
        cycles += lv["reach"] * (code.cycles_per_attempt / lv["success"] + teleport_cycles)
        injections += lv["reach"]
    return dict(error=error, cycles=cycles, injections=injections)


def single_injection(code: RusCode, theta: float, p: float = P0, M: int = 3) -> dict:
    """Fig. 19(a): one injection at theta with fixed M: eps and expected cycles to get one state."""
    s = code.p_init(p) * p_tmr(abs(theta), M)
    return dict(error=code.C[M] * p * abs(theta) ** (2 * (1 - 1 / M)), cycles=code.cycles_per_attempt / s)


def monte_carlo(code: RusCode, theta: float, p: float = P0, shots: int = 100_000, seed: int = 0,
                teleport_cycles: float = 1.0) -> dict:
    """Sample the ladder: random sign at each level, geometric number of preparation attempts."""
    rng = np.random.default_rng(seed)
    levels = ladder(code, theta, p)
    err = np.zeros(shots)
    cyc = np.zeros(shots)
    inj = np.zeros(shots)
    alive = np.ones(shots, bool)
    for lv in levels:
        err[alive] += lv["clifford"]
        if lv["M"] is None:
            break
        n = int(alive.sum())
        err[alive] += lv["eps"] + code.cnot_error
        cyc[alive] += code.cycles_per_attempt * rng.geometric(lv["success"], n) + teleport_cycles
        inj[alive] += 1
        alive[alive] = rng.random(n) < 0.5           # wrong sign: go on to the next level
    return dict(error=err.mean(), cycles=cyc.mean(), injections=inj.mean())


def block_depth(k: int) -> float:
    """Eq. C2: expected number of RUS levels until all k parallel ladders have finished."""
    return sum(math.comb(k, j) * (-1) ** (j + 1) / (1 - 2.0 ** -j) for j in range(1, k + 1))


# ---------------------------------------------------------------- the four parameter sets

def paper_codes() -> dict:
    """The paper's fits (Appendix C.3-C.4, Fig. 4 text): bicycle l = 4 (d = 6), surface d = 9."""
    return {
        "bicycle": RusCode("bicycle chain d = 6", {1: 0.47, 3: 0.68}, 0.93 * 909, 2, 1e-7, math.pi),
        "surface": RusCode("surface d = 9", {1: 0.47, 3: 0.79}, 5.0 * 243, 3, 4e-6, math.pi / 2, 1e-6),
    }


def our_codes(decoder: str = "mle_joint") -> dict:
    """Our fits: C(1), C(3) from the decoder comparison, p_init from the two sweeps.

    The teleportation CNOT and S errors are the paper's: we do not simulate them.
    """
    from .appendix_c_figures import load as load_bicycle
    from .decoder_comparison import fit_C, load as load_decoders
    from .surface_comparison import FEW, _bicycle, load as load_surface, p_init_sim

    dec = list(load_decoders().values())
    C = {code: {M: fit_C([r for r in dec if r["code"] == code and r["M"] == M], M, decoder) for M in (1, 3)}
         for code in ("bicycle", "surface")}
    surf = [r for r in load_surface().values() if r["d"] == 9 and r["M"] == 3 and r["p"] == P0 and r["frac"] in FEW]
    bike = [r for r in _bicycle(load_bicycle().values()) if r["M"] == 3 and r["p"] == P0 and r["frac"] in FEW]
    paper = paper_codes()
    return {
        "bicycle": RusCode("bicycle chain d = 6", C["bicycle"], -math.log(p_init_sim(bike)) / P0, 2,
                           paper["bicycle"].cnot_error, math.pi),
        "surface": RusCode("surface d = 9", C["surface"], -math.log(p_init_sim(surf)) / P0, 3,
                           paper["surface"].cnot_error, math.pi / 2, paper["surface"].clifford_error),
    }
