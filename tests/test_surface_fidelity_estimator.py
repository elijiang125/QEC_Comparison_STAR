"""Tests for the surface-code Figure 10 estimator (magic_states/surface_fidelity_estimator.py)."""
import math

import pytest

from qec_star.magic_states import surface_fidelity_estimator as sfe
from qec_star.magic_states.surface_star import p_tmr, prep_circuit_text
from qec_star.qec_codes import surface as sc


@pytest.mark.parametrize("M", [1, 2, 3, 4, 5])
def test_noiseless_resource_state_is_exact(M):
    # odd M: the cancel branch always reads X_L = +1; even M also needs the sqrt(X) fix
    est = sfe.estimate_infidelity(5, 0.0, 0.3, M, shots=20_000, seed=2, decode=False)
    assert est.errors == (0,)
    assert est.kept[0] == pytest.approx(est.accepted / 2, rel=0.05)
    assert est.acceptance == pytest.approx(p_tmr(0.3, M), abs=0.015)


def test_m_larger_than_d_is_rejected():
    with pytest.raises(ValueError):
        sfe.estimator_circuit_text(3, theta=0.3, M=4)


def test_block_a_is_harmans_circuit_when_noise_options_are_off():
    text = sfe.estimator_circuit_text(5, 1e-3, 0.3, 3)
    assert text.startswith(prep_circuit_text(5, 1e-3, 0.3, 3))


def test_block_b_and_readout_stay_ideal():
    d = 5
    offset = sc.num_qubits(d)
    text = sfe.estimator_circuit_text(d, 1e-3, 0.3, 3, tmr_noise=True, projection_noise=True)
    noisy_targets = {int(q) for s in text.splitlines() if s.startswith("DEPOLARIZE")
                     for q in s.split()[1:]}
    assert max(noisy_targets) < offset                                   # no noise on block B
    b_rotation = [s for s in text.splitlines() if s.startswith("R_PAULI") and s.count("Z") == d]
    assert b_rotation == [f"R_PAULI({0.3 / math.pi!r}) " + "*".join(
        f"Z{offset + int(q)}" for q in sc.logicals(d)[1].nonzero()[0])]   # -s theta with s = -1 for M = 3


def test_projection_noise_sits_right_after_the_x_correction():
    d, p = 5, 1e-3
    lines = sfe.estimator_circuit_text(d, p, 0.3, 3, projection_noise=True).splitlines()
    noise = f"DEPOLARIZE1({p!r}) " + " ".join(str(q) for q in range(d * d))
    # the same line also follows the noisy RX of the data, so pick the one after the correction
    (i,) = [k for k, s in enumerate(lines) if s == noise and lines[k - 1].startswith("CX rec[")]
    # every later classically controlled X belongs to block B's noiseless preparation
    assert all(int(s.split()[-1]) >= sc.num_qubits(d) for s in lines[i + 1:] if s.startswith("CX rec["))


def test_tmr_noise_rewrites_each_group_as_a_ladder():
    text = sfe.estimator_circuit_text(9, 1e-3, 0.3, 3, tmr_noise=True)
    a_rotations = [s for s in text.splitlines() if s.startswith("R_PAULI") and s.count("Z") == 1]
    assert len(a_rotations) == 3                                          # one single-qubit Rz per group


def test_eps_needs_tmr_noise():
    # at d = 9, noise on the syndrome rounds alone is caught or decoded: eps = 0
    # (at d = 5 a few round faults already become logical errors)
    args = dict(shots=300_000, seed=3)
    quiet = sfe.estimate_infidelity(9, 1e-3, math.pi / 8, 3, **args)
    noisy = sfe.estimate_infidelity(9, 1e-3, math.pi / 8, 3, tmr_noise=True, **args)
    assert quiet.errors == (0,)
    assert noisy.errors[0] > 0
