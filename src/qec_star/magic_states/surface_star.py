"""Surface-code version of the STAR resource-state preparation check.

Elizabeth's resource_state_preparation.py checks the bicycle-chain circuit
(Figure 11 of the fast-and-parallel paper, arXiv:2606.25011) against
Appendix C. This file does the same for the rotated surface code, using the
surface-code numbers from Appendix C.4 of that paper:

  * three noisy syndrome cycles per attempt: one Z-only round before the
    rotation, two full rounds after it;
  * p_init ~ exp(-gamma * N_loc * p) with gamma = 5.0 and N_loc = 3 d^2
    (d = 9 gives p_init ~ 0.29 at p = 1e-3);
  * single-injection infidelity 0.79 p theta^(4/3) at M = 3.

Circuit (one attempt):
  1. Every data qubit in |+>.
  2. Z-only syndrome round. Its outcome only sets a classical Pauli-X
     correction that brings the state into the code space.
  3. TMR: the d-qubit logical Z string (row 0) is split into M groups of
     neighbouring qubits, and each group gets exp(-i theta* Z_group / 2),
     with |tan(theta/2)| = tan(theta*/2)^M (Eq. C4).
  4. Two full (X and Z) syndrome rounds. Keep the attempt only if every check
     is trivial in both rounds.

theta = 0 is a Clifford circuit, so Stim samples it. theta > 0 needs Clifft
(pip install clifft), the same simulator Elizabeth uses.
"""

import math
import re

import numpy as np
import stim

from ..qec_codes import surface as sc
from ..gf2 import inverse, rref
from ..hardware.models import NoiseProfile, nonnegative, probability
from ..hardware.noise import decorate_stim_memory, noise_census
from .star import SURFACE_CYCLES, surface_model


def _distance(d):
    if type(d) is not int or d < 3 or d % 2 == 0:
        raise ValueError("d must be an odd integer >= 3")
    return d


def _shots(shots):
    if type(shots) is not int or shots < 1:
        raise ValueError("shots must be a positive integer")


def paper_n_loc(d):
    """N_loc = N_cyc * d^2 with N_cyc = 3 (Appendix C.4)."""
    return SURFACE_CYCLES * _distance(d) ** 2


def paper_p_init(d, p, f=0.0):
    """p_init ~ exp(-gamma * N_loc * (1 - f) * p), gamma = 5.0 (Eq. C7 with C.4 values).

    Taken from star.surface_model so the paper numbers live in one place.
    """
    return surface_model(d=_distance(d)).p_init(p, f)


def theta_star(theta, M):
    """Physical angle per group: |tan(theta/2)| = tan(theta*/2)^M (Eq. C4)."""
    nonnegative(theta, "theta")
    if type(M) is not int or M < 1:
        raise ValueError("M must be a positive integer")
    return 2 * math.atan(math.tan(theta / 2) ** (1 / M))


def p_tmr(theta, M):
    """Noiseless TMR acceptance [sin^(2/M)(theta/2) + cos^(2/M)(theta/2)]^(-M) (Eq. C5)."""
    nonnegative(theta, "theta")
    s, c = math.sin(theta / 2), math.cos(theta / 2)
    return (s ** (2 / M) + c ** (2 / M)) ** (-M)


def tmr_groups(d, M):
    """Split the logical Z string (row 0, d qubits) into M groups of neighbours.

    Example: d = 7, M = 3 -> sizes [3, 2, 2], same split as Elizabeth's tmr_groups.
    """
    _distance(d)
    if type(M) is not int or not 1 <= M <= d:
        raise ValueError(f"M must be an integer from 1 to d = {d}")
    _, Lz = sc.logicals(d)
    support = [int(q) for q in Lz.nonzero()[0]]
    sizes = [d // M + (1 if g < d % M else 0) for g in range(M)]
    groups, start = [], 0
    for size in sizes:
        groups.append(support[start:start + size])
        start += size
    return groups


def x_correction(d):
    """Data qubit -> Z-check indices whose XOR decides an X on that qubit.

    Hz has full row rank, so pick columns where it is invertible and use
    that inverse as a pure-error map: applying X on D s fixes syndrome s.
    """
    _, Hz = sc.rotated_surface_code(_distance(d))
    _, cols = rref(Hz)
    D = np.zeros((Hz.shape[1], Hz.shape[0]), dtype=np.uint8)
    D[cols] = inverse(Hz[:, cols])
    return {q: [int(k) for k in np.nonzero(D[q])[0]] for q in range(Hz.shape[1]) if D[q].any()}


class _Rec:
    def __init__(self):
        self.count = 0

    def take(self, n):
        out = list(range(self.count, self.count + n))
        self.count += n
        return out

    def rel(self, idx):
        return idx - self.count


def _round(c, d, rec, z_only=False):
    """Append one syndrome round. Returns (x_meas, z_meas) measurement indices."""
    nd = sc.num_data(d)
    fs = sc.faces(d)
    x_anc = [nd + a for a, f in enumerate(fs) if f[0] == "X"]
    z_anc = [nd + a for a, f in enumerate(fs) if f[0] == "Z"]
    z_set = set(z_anc)
    if not z_only:
        c.append("RX", x_anc)
    c.append("R", z_anc)
    c.append("TICK")
    for t in range(4):
        pairs = [pr for pr in sc.layer_pairs(d, t) if not z_only or pr[1] in z_set]
        c.append("CX", [q for pr in pairs for q in pr])
        c.append("TICK")
    x_meas = []
    if not z_only:
        c.append("MX", x_anc)
        x_meas = rec.take(len(x_anc))
    c.append("M", z_anc)
    z_meas = rec.take(len(z_anc))
    return x_meas, z_meas


def _noise(c, d, p, idle):
    if not p and not idle:
        return c
    profile = NoiseProfile(prep=p, one_qubit=p, two_qubit=p, measurement=p, idle=idle,
                           label="surface STAR preparation")
    return decorate_stim_memory(c, profile, active_qubits=range(sc.num_qubits(d)))


def _plain(c):
    # Clifft rejects channel tags, so strip them (same as Elizabeth's _plain).
    return re.sub(r"^(\w+)\[[^\]]*\]", r"\1", str(c), flags=re.M)


def _build(d, p=0.0, theta=0.0, M=3, idle=0.0, readout=False):
    """Pieces of one attempt: (noisy first part, middle lines, noisy last part)."""
    _distance(d)
    probability(p, "p")
    probability(idle, "idle")
    nonnegative(theta, "theta")
    nd = sc.num_data(d)
    rec = _Rec()

    first = stim.Circuit()
    for q in range(nd):
        r, col = divmod(q, d)
        first.append("QUBIT_COORDS", [q], (2 * col + 1, 2 * r + 1))
    for a, (_, i, j) in enumerate(sc.faces(d)):
        first.append("QUBIT_COORDS", [nd + a], (2 * j + 2, 2 * i + 2))
    first.append("RX", list(range(nd)))
    first.append("TICK")
    _, z_first = _round(first, d, rec, z_only=True)
    first.append("TICK")

    middle = [f"CX {' '.join(f'rec[{rec.rel(z_first[k])}] {q}' for k in checks)}"
              for q, checks in x_correction(d).items()]
    middle.append("TICK")
    if theta > 0:
        half_turns = theta_star(theta, M) / math.pi
        for group in tmr_groups(d, M):
            middle.append(f"R_PAULI({half_turns!r}) " + "*".join(f"Z{q}" for q in group))
        middle.append("TICK")

    last = stim.Circuit()
    for r in range(2):
        xs, zs = _round(last, d, rec)
        for k, m in enumerate(xs + zs):
            last.append("DETECTOR", [stim.target_rec(rec.rel(m))], (k, r))
        last.append("TICK")
    last = _noise(last, d, p, idle)
    if readout:
        last.append("MX", list(range(nd)))
        meas = rec.take(nd)
        Lx, _ = sc.logicals(d)
        last.append("OBSERVABLE_INCLUDE",
                    [stim.target_rec(rec.rel(meas[q])) for q in Lx.nonzero()[0]], 0)
    return _noise(first, d, p, idle), middle, last


def prep_circuit_text(d, p=0.0, theta=0.0, M=3, idle=0.0, readout=False):
    """Text of one preparation attempt (Stim syntax, plus R_PAULI for Clifft when theta > 0).

    Detectors: every X and Z check of both final rounds (absolute values, since
    the X correction puts the noiseless state at +1 everywhere). With
    readout=True, a final MX of all data qubits gives observable 0 = X_L
    (column 0), which an ideal R_z(+-theta)|+>_L reads as -1 with
    probability sin^2(theta/2).
    """
    first, middle, last = _build(d, p, theta, M, idle, readout)
    return "\n".join([_plain(first), *middle, _plain(last)])


def prep_circuit(d, p=0.0, idle=0.0):
    """The theta = 0 attempt as a Stim circuit (Clifford, so Stim can sample it)."""
    return stim.Circuit(prep_circuit_text(d, p=p, idle=idle))


def noise_locations(d, p=1e-3):
    """Noise locations per channel in one attempt (idle off)."""
    first, _, last = _build(d, p)
    census = noise_census(first) + noise_census(last)
    return {k: v for k, v in census.items() if v}


def estimate_p_init(d, p, shots=100_000, seed=None, idle=0.0):
    """Fraction of theta = 0 attempts with every detector trivial."""
    _shots(shots)
    sampler = prep_circuit(d, p, idle).compile_detector_sampler(seed=seed)
    return 1.0 - float(sampler.sample(shots).any(axis=1).mean())


def _run_clifft(text, shots, seed):
    import clifft
    n_det = stim.Circuit(re.sub(r"^R_PAULI.*$", "", text, flags=re.M)).num_detectors
    program = clifft.compile(text, postselection_mask=[1] * n_det)
    return clifft.sample_survivors(program, shots, seed=seed, keep_records=True)


def estimate_acceptance(d, p, theta, M=3, shots=100_000, seed=None, idle=0.0):
    """Fraction of attempts kept at angle theta (Clifft). Noiseless target: p_tmr(theta, M)."""
    _shots(shots)
    result = _run_clifft(prep_circuit_text(d, p, theta, M, idle), shots, seed)
    return result.passed_shots / result.total_shots


def logical_x_flip_rate(d, theta, M=3, shots=100_000, seed=None):
    """How often a kept, noiseless attempt reads X_L = -1. Target: sin^2(theta/2)."""
    _shots(shots)
    result = _run_clifft(prep_circuit_text(d, 0.0, theta, M, readout=True), shots, seed)
    return float(np.asarray(result.observables, dtype=bool)[:, 0].mean())


def table(p=1e-3, shots=1_000_000, clifft_shots=250_000, seed=23, distances=(3, 5, 7, 9),
          clifft_d=7):
    """The surface-code counterpart of Elizabeth's two tables."""
    rows = [f"Surface code prep at theta = 0 (Stim), p = {p:g}, {shots:,} shots",
            f"{'d':>3} {'locations':>9} {'3d^2':>5} {'simulated':>9} {'Eq. C7':>7} {'ratio':>6} "
            f"{'gamma_fit':>9} {'idle=p':>7} {'ratio':>6}"]
    for d in distances:
        n = sum(noise_locations(d, p).values())
        s = estimate_p_init(d, p, shots=shots, seed=seed)
        s_idle = estimate_p_init(d, p, shots=shots, seed=seed, idle=p)
        paper = paper_p_init(d, p)
        rows.append(f"{d:>3} {n:>9} {paper_n_loc(d):>5} {s:>9.4f} {paper:>7.4f} {s / paper:>6.3f} "
                    f"{-math.log(s) / (paper_n_loc(d) * p):>9.3f} {s_idle:>7.4f} {s_idle / paper:>6.3f}")
    rows += ["", f"Surface code d = {clifft_d}, M = 3, noiseless (Clifft), {clifft_shots:,} shots",
             f"{'theta/pi':>8} {'kept':>7} {'Eq. C5':>7} {'P(X_L=-1)':>9} {'sin^2':>7}"]
    for frac in (1 / 64, 1 / 16, 1 / 8):
        theta = frac * math.pi
        kept = estimate_acceptance(clifft_d, 0.0, theta, 3, shots=clifft_shots, seed=seed)
        flip = logical_x_flip_rate(clifft_d, theta, 3, shots=clifft_shots, seed=seed)
        rows.append(f"{f'1/{round(1 / frac)}':>8} {kept:>7.4f} {p_tmr(theta, 3):>7.4f} "
                    f"{flip:>9.4f} {math.sin(theta / 2) ** 2:>7.4f}")
    return "\n".join(rows)


if __name__ == "__main__":
    print(table())
