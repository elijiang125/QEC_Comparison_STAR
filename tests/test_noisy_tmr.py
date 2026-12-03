"""Tests for the noisy TMR step (magic_states/noisy_tmr.py)."""
import math

import pytest
import stim

import qec_star.magic_states.fidelity_estimator as fe
from qec_star.magic_states.noisy_tmr import (add_projection_noise, add_tmr_noise, noisy_tmr_prep_text, tmr_gates,
                                           tmr_noise_locations)
from qec_star.magic_states.resource_state_preparation import prep_circuit_text, tmr_groups
from qec_star.magic_states.star import bicycle_model


def test_ladder_for_three_qubits():
    assert tmr_gates([0, 1, 2], "0.3", 1e-3) == [
        "CX 0 2", "DEPOLARIZE2(0.001) 0 2", "CX 1 2", "DEPOLARIZE2(0.001) 1 2",
        "R_PAULI(0.3) Z2", "DEPOLARIZE1(0.001) 2",
        "CX 1 2", "DEPOLARIZE2(0.001) 1 2", "CX 0 2", "DEPOLARIZE2(0.001) 0 2"]


def test_single_qubit_group_is_just_a_noisy_rotation():
    assert tmr_gates([5], "0.3", 1e-3) == ["R_PAULI(0.3) Z5", "DEPOLARIZE1(0.001) 5"]


@pytest.mark.parametrize("M, expected", [(1, 13), (3, 11)])
def test_noise_locations_per_logical(M, expected):
    # M = 1 gives the paper's "TMR cascade ~13" (Appendix C.3c)
    sizes = [len(g) for g in tmr_groups(4, 7, 0, M)]
    assert tmr_noise_locations(sizes) == expected
    text = noisy_tmr_prep_text(4, 7, 1e-3, 0.3, M, (0,))
    added = text.count("DEPOLARIZE") - prep_circuit_text(4, 7, 1e-3, 0.3, M, (0,)).count("DEPOLARIZE")
    assert added == expected


def test_only_tmr_lines_change():
    plain = prep_circuit_text(3, 7, 1e-3, 0.3, 3, (0,))
    noisy = add_tmr_noise(plain, 1e-3)
    keep = lambda t: [s for s in t.splitlines() if not s.startswith(("R_PAULI", "CX ", "DEPOLARIZE"))]
    assert keep(plain) == keep(noisy)
    assert all(s.count("Z") == 1 for s in noisy.splitlines() if s.startswith("R_PAULI"))


@pytest.mark.parametrize("M", [1, 2, 3])
def test_ladder_is_exact_without_noise(M):
    args = dict(shots=8000, seed=7, decode=False)
    before = fe.estimate_infidelity(3, 7, 0.0, 0.3, M, (0, 4), **args)
    after = fe.estimate_infidelity(3, 7, 0.0, 0.3, M, (0, 4), tmr_noise=True, **args)
    assert (after.accepted, after.kept, after.errors) == (before.accepted, before.kept, before.errors)
    assert after.errors == (0, 0)


def test_block_b_stays_ideal():
    text = fe.estimator_circuit_text(3, 7, 1e-3, 0.3, 3, (0,), tmr_noise=True)
    b_rotation = [s for s in text.splitlines() if s.startswith("R_PAULI") and s.count("Z") == 7]
    assert len(b_rotation) == 1                                   # B's exact rotation is untouched


def test_noisy_tmr_infidelity_matches_eq_c8():
    # eps does not depend on the code size, so the small l = 3 block is enough here
    theta, M, p = math.pi / 4, 1, 1e-3
    est = fe.estimate_infidelity(3, 7, p, theta, M, (0,), shots=400_000, seed=5, tmr_noise=True)
    assert est.infidelity[0] == pytest.approx(bicycle_model(3, 7).infidelity(theta, M, p), rel=0.4)


# ---- codespace-projection noise (the X correction step)

def test_projection_noise_sits_right_after_the_x_correction():
    l, m, p = 3, 7, 1e-3
    lines = noisy_tmr_prep_text(l, m, p, 0.3, 3, (0,), projection_noise=True).splitlines()
    i = max(k for k, s in enumerate(lines) if s.startswith("CX rec["))
    assert lines[i + 1] == f"DEPOLARIZE1({p!r}) " + " ".join(str(q) for q in range(2 * l * m))


def test_projection_noise_is_off_by_default_and_at_p_zero():
    assert add_projection_noise(prep_circuit_text(3, 7), 3, 7, 0.0) == prep_circuit_text(3, 7)
    assert noisy_tmr_prep_text(3, 7, 1e-3, 0.3) == add_tmr_noise(prep_circuit_text(3, 7, 1e-3, 0.3), 1e-3)


@pytest.mark.parametrize("l", [3, 6])
def test_projection_noise_brings_acceptance_onto_eq_c7(l):
    # without it the acceptance is 5-8% above Eq. C7 (the gap grows with l); with it, within ~1%
    p = 1e-3
    text = noisy_tmr_prep_text(l, 7, p, projection_noise=True)     # theta = 0: plain Stim
    sampler = stim.Circuit(text).compile_detector_sampler(seed=3)
    accepted = 1 - sampler.sample(200_000).any(axis=1).mean()
    assert accepted == pytest.approx(bicycle_model(l, 7).p_init(p), rel=0.015)
