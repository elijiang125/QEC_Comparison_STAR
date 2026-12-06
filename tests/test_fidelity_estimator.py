"""Tests for the Figure 10 fidelity estimator (magic_states/fidelity_estimator.py)."""
import dataclasses
import math
import re

import pytest
import stim

import qec_star.magic_states.fidelity_estimator as fe
from qec_star.magic_states.star import bicycle_model

SHOTS, SEED = 4000, 11


def test_shift_moves_qubits_but_not_records_or_coordinates():
    text = "QUBIT_COORDS(0, 1) 3\nCX rec[-3] 5\nR_PAULI(0.1) Z0*Z12\nDETECTOR(1, 2, 0) rec[-4]\nM(0.001) 1 2"
    assert fe._shift(text, 100).splitlines() == [
        "QUBIT_COORDS(0, 1) 103", "CX rec[-3] 105", "R_PAULI(0.1) Z100*Z112",
        "DETECTOR(1, 2, 0) rec[-4]", "M(0.001) 101 102"]


def test_circuit_has_two_blocks_and_a_transversal_readout():
    l, m = 3, 7
    n = 2 * l * m
    text = fe.estimator_circuit_text(l, m, 1e-3, 0.3, 3, (0,))
    circuit = stim.Circuit(re.sub(r"^R_PAULI.*$", "", text, flags=re.M))
    assert circuit.num_qubits == 2 * 4 * l * m                   # two full blocks
    assert circuit.num_detectors == 2 * 2 * l * m                 # Figure 11 checks of both blocks
    assert text.splitlines()[-2:] == ["M " + " ".join(str(4 * l * m + q) for q in range(n)),
                                      "MX " + " ".join(str(q) for q in range(n))]
    assert text.count("R_PAULI") == 3 + 1                         # M = 3 groups on A, one exact rotation on B


@pytest.mark.parametrize("M", [1, 2, 3, 4])
@pytest.mark.parametrize("theta", [0.3, math.pi / 8])
def test_noiseless_resource_has_zero_infidelity(M, theta):
    shots = SHOTS * (10 if M == 4 else 1)                         # M = 4 keeps only ~4% of attempts
    est = fe.estimate_infidelity(3, 7, 0.0, theta, M, (0, 4), shots=shots, seed=SEED, decode=False)
    assert est.errors == (0, 0)
    for kept in est.kept:                                         # the cancel branch is about half
        assert kept / est.accepted == pytest.approx(0.5, abs=0.05)


@pytest.mark.parametrize("M", [1, 2, 3])
def test_wrong_sign_on_block_b_is_caught(M, monkeypatch):
    # If B rotated the same way as A, the cancel branch would carry 2 theta: P(X_L = -1) = sin^2(theta)
    theta, real = 0.3, fe._sign
    monkeypatch.setattr(fe, "_sign", lambda M: -real(M))
    est = fe.estimate_infidelity(3, 7, 0.0, theta, M, (0,), shots=4 * SHOTS, seed=SEED, decode=False)
    assert est.infidelity[0] == pytest.approx(math.sin(theta) ** 2, abs=0.02)


@pytest.mark.parametrize("M", [2, 3])
def test_noiseless_acceptance_is_p_tmr_to_the_N(M):
    theta = 0.3
    model = dataclasses.replace(bicycle_model(3, 7), allowed_M=tuple(range(1, 8)))
    est = fe.estimate_infidelity(3, 7, 0.0, theta, M, (0, 4), shots=4 * SHOTS, seed=SEED)
    assert est.acceptance == pytest.approx(model.p_tmr(theta, M) ** 2, abs=0.02)


@pytest.mark.parametrize("M, expected", [(1, 0), (2, 1), (3, 0), (4, 1)])
def test_sqrt_x_fix_is_added_only_for_even_M(M, expected):
    text = fe.estimator_circuit_text(3, 7, 0.0, 0.3, M, (0,))
    assert sum(s.startswith("SQRT_X ") for s in text.splitlines()) == expected


def test_decoder_removes_correctable_errors():
    raw = fe.estimate_infidelity(3, 7, 1e-3, math.pi / 4, 1, (0,), shots=20 * SHOTS, seed=SEED, decode=False)
    decoded = fe.estimate_infidelity(3, 7, 1e-3, math.pi / 4, 1, (0,), shots=20 * SHOTS, seed=SEED)
    assert raw.errors[0] > 0
    assert decoded.errors[0] < raw.errors[0]


@pytest.mark.parametrize("call", [
    lambda: fe.estimator_circuit_text(3, 7, theta=0.3, M=0),
    lambda: fe.estimate_infidelity(3, 7, 1e-3, 0.3, shots=0),
    lambda: fe.estimator_circuit_text(3, 7, logicals=(0, 0)),
])
def test_bad_inputs_raise(call):
    with pytest.raises(ValueError):
        call()


def test_any_logical_counts():
    # with N = 1 the any-logical counts are the per-logical ones; with N = 2 the all-kept branch is ~1/4
    one = fe.estimate_infidelity(3, 7, 1e-3, math.pi / 4, 1, (0,), shots=SHOTS, seed=SEED, decode=False)
    assert (one.kept_all, one.errors_any) == (one.kept[0], one.errors[0])
    two = fe.estimate_infidelity(3, 7, 0.0, 0.3, 1, (0, 4), shots=SHOTS, seed=SEED)
    assert two.errors_any == 0 and two.kept_all / two.accepted == pytest.approx(0.25, abs=0.04)
