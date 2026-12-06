"""Figure 10 of Appendix C: the teleportation-based fidelity estimator.

It measures the infidelity eps of a resource state made by the Figure 11
preparation circuit (resource_state_preparation.py), so it can be compared
with Eq. C8 in star.py.

    block A (noisy)  : Figure 11 prep, post-selected      -> |m_theta>
    block B (ideal)  : noiseless |+>_L, then exact Rz(-theta) on each logical
    noiseless        : transversal CNOT, A control -> B target
    noiseless        : measure B in Z (gives Z_L), measure A in X (gives X_L)

For each rotated logical j:
    Z_L = +1  -> the two rotations cancel, so an ideal resource gives X_L = +1
    Z_L = -1  -> the rotations add up, so the shot is discarded
    eps_j = (shots with Z_L = +1 and X_L = -1) / (shots with Z_L = +1)

Decoding. The paper decodes the final Z and X readouts jointly with a
most-likely-error decoder (Gurobi). Here each readout is decoded on its own
with BP+OSD on the check matrix H (the code is self-dual, so H is used for
both). decode=False gives the raw, undecoded estimate.

Circuit language: the same Stim text plus R_PAULI lines that
resource_state_preparation.py uses, sampled with Clifft.

Sign. The Figure 11 circuit prepares |m_s*theta> with s = (-1)^floor(M/2)
(Eq. C3), so block B is rotated by -s*theta.

Even M. The prepared state also carries a logical sqrt(X) (Appendix C.1).
It is removed by one noiseless transversal SQRT_X on block A's data qubits,
added after the preparation and before the CNOT. The direction (SQRT_X, not
SQRT_X_DAG) was chosen because it is the one that gives eps = 0 without noise.
"""
import math
import re
from dataclasses import dataclass

import numpy as np
from ldpc import BpOsdDecoder

from ..qec_codes.codes import bicycle_chain_matrix, row_slice_logicals
from ..qec_codes.layout import Layout
from .noisy_tmr import add_projection_noise, add_tmr_noise
from .resource_state_preparation import _logicals, _run_clifft, _shots, prep_circuit_text


@dataclass(frozen=True)
class FidelityEstimate:
    """Counts from one run of the estimator. Tuples have one entry per rotated logical."""
    logicals: tuple
    shots: int          # all shots
    accepted: int       # shots that passed the Figure 11 post-selection
    kept: tuple         # accepted shots with Z_L = +1 (the cancel branch)
    errors: tuple       # kept shots with X_L = -1
    kept_all: int = 0   # accepted shots with Z_L = +1 on every rotated logical
    errors_any: int = 0 # of those, shots with X_L = -1 on at least one rotated logical

    @property
    def acceptance(self) -> float:
        """Fraction of shots that pass post-selection: compare with Eq. C6."""
        return self.accepted / self.shots

    @property
    def infidelity(self) -> tuple:
        """eps per rotated logical: compare with Eq. C8."""
        return tuple(e / k if k else float("nan") for e, k in zip(self.errors, self.kept))

    @property
    def infidelity_any(self) -> float:
        """eps_any: chance that at least one rotated logical is wrong (Eq. C8, Fig. 13)."""
        return self.errors_any / self.kept_all if self.kept_all else float("nan")


def _shift(text: str, offset: int) -> str:
    """Move a circuit onto qubits offset, offset+1, ... (rec[...] targets are left alone)."""
    def line(s):
        head, targets = re.match(r"^(\w+(?:\([^)]*\))?)\s*(.*)$", s).groups()
        if not targets or head.startswith(("DETECTOR", "OBSERVABLE_INCLUDE")):
            return s
        moved = [t if t.startswith("rec[") else re.sub(r"\d+", lambda q: str(int(q.group()) + offset), t)
                 for t in targets.split()]
        return f"{head} {' '.join(moved)}"
    return "\n".join(line(s) for s in text.splitlines())


def _sign(M: int) -> int:
    """The sign s in |m_s*theta> that the Figure 11 circuit prepares."""
    if type(M) is not int or M < 1:
        raise ValueError(f"M must be a positive integer, got {M!r}")
    return (-1) ** (M // 2)


def estimator_circuit_text(l: int, m: int, p: float = 0.0, theta: float = 0.0, M: int = 3,
                           logicals=(0,), idle: float = 0.0, tmr_noise: bool = False,
                           projection_noise: bool = False) -> str:
    """The full Figure 10 circuit as Clifft text: noisy block A, ideal block B, readout.

    tmr_noise=True puts noise on A's TMR step and projection_noise=True on its X correction
    (both in noisy_tmr.py). Both are off by default; turn both on to match the paper.
    """
    logicals = _logicals(l, logicals)
    sign = _sign(M)
    layout = Layout(l, m)
    n, offset = 2 * layout.n_half, layout.num_qubits
    rows = row_slice_logicals(l, m)

    # block A: the noisy Figure 11 preparation, exactly as resource_state_preparation builds it
    block_a = prep_circuit_text(l, m, p, theta, M, logicals, idle)
    if tmr_noise:
        block_a = add_tmr_noise(block_a, p)
    if projection_noise:
        block_a = add_projection_noise(block_a, l, m, p)
    if M % 2 == 0 and theta > 0:
        # even M: remove the logical sqrt(X) residue with one transversal SQRT_X
        block_a += "\nTICK\nSQRT_X " + " ".join(str(q) for q in range(n))

    # block B: noiseless |+>_L (Figure 11 at theta = 0), moved onto the next qubits,
    # then the exact inverse rotation exp(+i s theta Z_L / 2) on each logical (one R_PAULI each)
    block_b = [_shift(prep_circuit_text(l, m), offset)]
    if theta > 0:
        for j in logicals:
            support = "*".join(f"Z{offset + int(q)}" for q in rows[j].nonzero()[0])
            block_b.append(f"R_PAULI({-sign * theta / math.pi!r}) {support}")
        block_b.append("TICK")

    # noiseless transversal CNOT A -> B, then Z readout of B and X readout of A
    readout = [
        "CX " + " ".join(f"{q} {offset + q}" for q in range(n)),
        "TICK",
        "M " + " ".join(str(offset + q) for q in range(n)),
        "MX " + " ".join(str(q) for q in range(n)),
    ]
    return "\n".join([block_a, *block_b, *readout])


def _decoder(l: int, m: int, p: float):
    """BP+OSD on H that returns a correction per syndrome, cached because most syndromes repeat."""
    H = bicycle_chain_matrix(l, m)
    bp = BpOsdDecoder(H, error_rate=max(p, 1e-3), max_iter=100, bp_method="minimum_sum",
                      osd_method="osd_cs", osd_order=7)
    cache = {}

    def correct(bits: np.ndarray) -> np.ndarray:
        syndrome = H @ bits % 2
        if not syndrome.any():
            return bits
        key = syndrome.tobytes()
        if key not in cache:
            cache[key] = bp.decode(syndrome).astype(np.uint8)
        return bits ^ cache[key]
    return correct


def estimate_infidelity(l: int, m: int, p: float, theta: float, M: int = 3, logicals=(0,),
                        shots: int = 100_000, seed: int | None = None, idle: float = 0.0,
                        decode: bool = True, tmr_noise: bool = False,
                        projection_noise: bool = False) -> FidelityEstimate:
    """Run the Figure 10 estimator and count, per rotated logical, the cancel-branch X_L flips."""
    _shots(shots)
    logicals = _logicals(l, logicals)
    n = 2 * l * m
    result = _run_clifft(estimator_circuit_text(l, m, p, theta, M, logicals, idle, tmr_noise,
                                                projection_noise), shots, seed)
    records = np.asarray(result.measurements, dtype=np.uint8)
    z_b, x_a = records[:, -2 * n:-n], records[:, -n:]

    if decode and len(records):
        correct = _decoder(l, m, p)
        z_b = np.array([correct(row) for row in z_b])
        x_a = np.array([correct(row) for row in x_a])

    rows = row_slice_logicals(l, m)[list(logicals)]
    z_flip = (z_b @ rows.T % 2).astype(bool)      # Z_L = -1, one column per logical
    x_flip = (x_a @ rows.T % 2).astype(bool)      # X_L = -1
    kept = ~z_flip
    kept_all = kept.all(axis=1)
    return FidelityEstimate(logicals=logicals, shots=result.total_shots, accepted=result.passed_shots,
                            kept=tuple(int(k) for k in kept.sum(axis=0)),
                            errors=tuple(int(e) for e in (kept & x_flip).sum(axis=0)),
                            kept_all=int(kept_all.sum()), errors_any=int((kept_all & x_flip.any(axis=1)).sum()))
