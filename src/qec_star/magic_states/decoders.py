"""Decoders for the final readouts of the Fig. 10 estimator.

The estimator ends with a Z readout (bits z, checked by Hz, flipped by X errors)
and an X readout (bits x, checked by Hx, flipped by Z errors). Each decoder
returns the corrected bits, from which the logical Z_L and X_L are read.

    "none"       no correction
    "bposd"      BP+OSD on each readout separately (what we used so far)
    "mle"        exact most likely error on each readout separately:
                 min |e| subject to H e = s (mod 2)
    "mle_joint"  exact most likely error on both readouts together, as the paper
                 does: each data qubit carries I, X, Y or Z, a Y flips both
                 readouts, and every non-identity Pauli has the same
                 depolarizing weight, so a Y costs 1 here but 2 in "mle"

The MLE decoders solve an integer program with scipy's HiGHS solver (the paper
uses Gurobi for the same program). Mod 2 is written with integer slacks:
H e - 2 k = s. Syndromes repeat a lot, so each distinct one is solved once.
"""
import numpy as np
from ldpc import BpOsdDecoder
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import bmat, csr_matrix, identity

DECODERS = ("none", "bposd", "mle", "mle_joint")


def _mod2_block(H):
    H = csr_matrix(H.astype(float))
    slack_max = np.asarray(H.sum(axis=1)).ravel() // 2
    return H, -2 * identity(H.shape[0], format="csr"), slack_max


def min_weight_error(H: np.ndarray, s: np.ndarray) -> np.ndarray:
    """The lowest-weight e with H e = s (mod 2)."""
    n, rows = H.shape[1], H.shape[0]
    Hs, slack, kmax = _mod2_block(H)
    A = bmat([[Hs, slack]], format="csr")
    res = milp(c=np.r_[np.ones(n), np.zeros(rows)],
               constraints=LinearConstraint(A, s, s),
               integrality=np.ones(n + rows), bounds=Bounds(0, np.r_[np.ones(n), kmax]))
    if not res.success:
        raise RuntimeError(f"MLE decoder failed: {res.message}")
    return np.round(res.x[:n]).astype(np.uint8)


def min_weight_pauli(Hz: np.ndarray, Hx: np.ndarray, s_z: np.ndarray, s_x: np.ndarray):
    """The fewest non-identity Paulis that explain both readouts: (X part, Z part), a Y in both."""
    n, mz, mx = Hz.shape[1], Hz.shape[0], Hx.shape[0]
    Hz_s, slack_z, kz = _mod2_block(Hz)
    Hx_s, slack_x, kx = _mod2_block(Hx)
    eye = identity(n, format="csr")
    # variables: x (n), y (n), z (n), slacks for Hz (mz), slacks for Hx (mx)
    A = bmat([[Hz_s, Hz_s, None, slack_z, None],
              [None, Hx_s, Hx_s, None, slack_x],
              [eye, eye, eye, None, None]], format="csr")
    lo = np.r_[s_z, s_x, np.zeros(n)]
    hi = np.r_[s_z, s_x, np.ones(n)]
    res = milp(c=np.r_[np.ones(3 * n), np.zeros(mz + mx)],
               constraints=LinearConstraint(A, lo, hi),
               integrality=np.ones(3 * n + mz + mx), bounds=Bounds(0, np.r_[np.ones(3 * n), kz, kx]))
    if not res.success:
        raise RuntimeError(f"joint MLE decoder failed: {res.message}")
    x, y, z = np.round(res.x[:3 * n]).astype(np.uint8).reshape(3, n)
    return x ^ y, z ^ y


def _per_syndrome(bits, H, solve):
    """Apply solve(syndrome) -> correction once per distinct syndrome."""
    syn = (bits @ H.T % 2).astype(np.uint8)
    uniq, inv = np.unique(syn, axis=0, return_inverse=True)
    fixes = np.array([solve(s) if s.any() else np.zeros(H.shape[1], np.uint8) for s in uniq], dtype=np.uint8)
    return bits ^ fixes[inv.ravel()]


def decode_readout(z_bits: np.ndarray, x_bits: np.ndarray, Hz: np.ndarray, Hx: np.ndarray, p: float,
                   decoder: str = "bposd"):
    """Corrected (z_bits, x_bits). Hz checks the Z readout, Hx the X readout."""
    if decoder not in DECODERS:
        raise ValueError(f"decoder must be one of {DECODERS}, got {decoder!r}")
    if decoder == "none" or not len(z_bits):
        return z_bits, x_bits
    if decoder == "bposd":
        def bposd(H):
            bp = BpOsdDecoder(H, error_rate=max(p, 1e-3), max_iter=100, bp_method="minimum_sum",
                              osd_method="osd_cs", osd_order=7)
            return lambda s: bp.decode(s).astype(np.uint8)
        return _per_syndrome(z_bits, Hz, bposd(Hz)), _per_syndrome(x_bits, Hx, bposd(Hx))
    if decoder == "mle":
        return (_per_syndrome(z_bits, Hz, lambda s: min_weight_error(Hz, s)),
                _per_syndrome(x_bits, Hx, lambda s: min_weight_error(Hx, s)))

    syn = np.hstack([z_bits @ Hz.T % 2, x_bits @ Hx.T % 2]).astype(np.uint8)
    uniq, inv = np.unique(syn, axis=0, return_inverse=True)
    n, mz = Hz.shape[1], Hz.shape[0]
    fix_z, fix_x = np.zeros((len(uniq), n), np.uint8), np.zeros((len(uniq), n), np.uint8)
    for i, s in enumerate(uniq):
        if s.any():
            fix_z[i], fix_x[i] = min_weight_pauli(Hz, Hx, s[:mz], s[mz:])
    inv = inv.ravel()
    return z_bits ^ fix_z[inv], x_bits ^ fix_x[inv]
