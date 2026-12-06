"""The Figure 10 fidelity estimator for the rotated surface code.

Same experiment as fidelity_estimator.py (bicycle chain), built on Harman's
surface-code preparation (surface_star.py), so the two codes are measured the
same way:

    block A (noisy)  : surface_star preparation, post-selected on both full rounds
    block B (ideal)  : noiseless |+>_L, then exact Rz(-s theta) on its logical Z string
    noiseless        : transversal CNOT, A control -> B target
    noiseless        : measure B in Z (gives Z_L), measure A in X (gives X_L)

    eps = (shots with Z_L = +1 and X_L = -1) / (shots with Z_L = +1)

Noise. surface_star.py puts noise on the syndrome rounds only. tmr_noise=True
rewrites each group rotation as the noisy CNOT ladder of noisy_tmr.py, and
projection_noise=True adds DEPOLARIZE1(p) on the d^2 data qubits after the
X correction: the same two additions the bicycle-chain runs use.

Decoding. The X readout of A is decoded with Hx (it sees Z errors) and the Z
readout of B with Hz (it sees X errors that the CNOT copied over from A),
with BP+OSD as in fidelity_estimator.py.

Sign and even M. The kept state is cos^M |+>_L + (-i)^M sin^M |->_L, i.e.
Rz(s theta)|+>_L with s = (-1)^floor(M/2) for odd M. For even M the second
coefficient is real, so the state also carries a logical sqrt(X); it is
removed by one noiseless exp(+i pi/4 X_L) on block A before the CNOT.
"""
import math

import numpy as np
from ldpc import BpOsdDecoder

from ..qec_codes import surface as sc
from .fidelity_estimator import FidelityEstimate, _shift, _sign
from .noisy_tmr import add_tmr_noise, depolarize_after_correction
from .resource_state_preparation import _run_clifft, _shots
from .surface_star import _distance, prep_circuit_text, tmr_groups


def _support(vec, offset=0, pauli="Z"):
    return "*".join(f"{pauli}{offset + int(q)}" for q in vec.nonzero()[0])


def estimator_circuit_text(d: int, p: float = 0.0, theta: float = 0.0, M: int = 3, idle: float = 0.0,
                           tmr_noise: bool = False, projection_noise: bool = False) -> str:
    """The full Figure 10 circuit for a distance-d surface patch, as Clifft text."""
    _distance(d)
    tmr_groups(d, M)                                  # checks 1 <= M <= d
    sign = _sign(M)
    n, offset = sc.num_data(d), sc.num_qubits(d)
    Lx, Lz = sc.logicals(d)

    block_a = prep_circuit_text(d, p, theta, M, idle)
    if tmr_noise:
        block_a = add_tmr_noise(block_a, p)
    if projection_noise:
        block_a = depolarize_after_correction(block_a, n, p)
    if M % 2 == 0 and theta > 0:
        block_a += f"\nTICK\nR_PAULI(-0.5) {_support(Lx, pauli='X')}"

    block_b = [_shift(prep_circuit_text(d), offset)]
    if theta > 0:
        block_b += [f"R_PAULI({-sign * theta / math.pi!r}) {_support(Lz, offset)}", "TICK"]

    readout = [
        "CX " + " ".join(f"{q} {offset + q}" for q in range(n)),
        "TICK",
        "M " + " ".join(str(offset + q) for q in range(n)),
        "MX " + " ".join(str(q) for q in range(n)),
    ]
    return "\n".join([block_a, *block_b, *readout])


def _decoder(H: np.ndarray, p: float):
    """BP+OSD on H, returning the corrected bits; cached because most syndromes repeat."""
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


def estimate_infidelity(d: int, p: float, theta: float, M: int = 3, shots: int = 100_000,
                        seed: int | None = None, idle: float = 0.0, decode: bool = True,
                        tmr_noise: bool = False, projection_noise: bool = False) -> FidelityEstimate:
    """Run the surface-code Figure 10 estimator (one logical, index 0)."""
    _shots(shots)
    n = sc.num_data(d)
    text = estimator_circuit_text(d, p, theta, M, idle, tmr_noise, projection_noise)
    result = _run_clifft(text, shots, seed)
    records = np.asarray(result.measurements, dtype=np.uint8)
    z_b, x_a = records[:, -2 * n:-n], records[:, -n:]

    if decode and len(records):
        Hx, Hz = sc.rotated_surface_code(d)
        fix_z, fix_x = _decoder(Hz, p), _decoder(Hx, p)
        z_b = np.array([fix_z(row) for row in z_b])
        x_a = np.array([fix_x(row) for row in x_a])

    Lx, Lz = sc.logicals(d)
    kept = (z_b @ Lz % 2) == 0
    errors = kept & ((x_a @ Lx % 2) == 1)
    return FidelityEstimate(logicals=(0,), shots=result.total_shots, accepted=result.passed_shots,
                            kept=(int(kept.sum()),), errors=(int(errors.sum()),),
                            kept_all=int(kept.sum()), errors_any=int(errors.sum()))
