"""Tests for the RUS gate model (magic_states/rus.py)."""
import dataclasses
import math

import pytest

from qec_star.magic_states import rus

PAPER = rus.paper_codes()
BIKE, SURF = PAPER["bicycle"], PAPER["surface"]
NOISELESS = dataclasses.replace(BIKE, C={1: 0.0, 3: 0.0}, cnot_error=0.0)


def test_pi_is_free_on_the_bicycle_chain():
    assert rus.expected_cost(BIKE, math.pi) == dict(error=0.0, cycles=0.0, injections=0.0)


def test_pi_over_two_is_one_s_on_the_surface_code():
    cost = rus.expected_cost(SURF, math.pi / 2)
    assert cost["error"] == SURF.clifford_error and cost["injections"] == 0


def test_pi_over_two_on_the_bicycle_chain_is_one_injection():
    # a wrong sign needs 2 * pi/2 = pi, which is a free Z
    cost = rus.expected_cost(BIKE, math.pi / 2)
    eps, M, _ = BIKE.injection(math.pi / 2, rus.P0)
    assert M == 1
    assert cost["injections"] == 1
    assert cost["error"] == pytest.approx(eps + BIKE.cnot_error)


@pytest.mark.parametrize("n", [2, 3, 5])
def test_dyadic_angles_end_after_n_levels(n):
    # theta = pi / 2^n: levels 0..n-1 inject, then the angle reaches pi
    cost = rus.expected_cost(NOISELESS, math.pi / 2 ** n)
    assert cost["injections"] == pytest.approx(2 - 2 ** (1 - n))
    assert cost["error"] == 0


def test_generic_small_angle_takes_two_injections_on_average():
    assert rus.expected_cost(BIKE, 0.0123)["injections"] == pytest.approx(2, abs=1e-6)


def test_small_angle_floor_is_two_cnots():
    # theta -> 0: the magic states are nearly perfect, two teleportation CNOTs remain
    assert rus.expected_cost(BIKE, 1e-9)["error"] == pytest.approx(2 * BIKE.cnot_error, rel=0.01)
    assert rus.expected_cost(SURF, 1e-9)["error"] == pytest.approx(2 * SURF.cnot_error, rel=0.01)


def test_paper_alpha_in_the_trotter_regime():
    # Fig. 4: per-R_Z error ~ alpha theta p with alpha ~ 3.1 (bicycle) and 3.8 (surface) near theta ~ 1e-2
    t = 1e-2
    assert rus.expected_cost(BIKE, t)["error"] / (t * rus.P0) == pytest.approx(3.1, rel=0.1)
    assert rus.expected_cost(SURF, t)["error"] / (t * rus.P0) == pytest.approx(3.8, rel=0.1)


def test_best_m_switches_from_3_to_1_at_large_angles():
    # Eq. C10: M = 3 for theta/pi <= 1/8, M = 1 for theta/pi in {1/4, 1/2}
    assert BIKE.injection(math.pi / 8, rus.P0)[1] == 3
    assert BIKE.injection(math.pi / 4, rus.P0)[1] == 1


@pytest.mark.parametrize("code", [BIKE, SURF], ids=["bicycle", "surface"])
def test_monte_carlo_agrees_with_the_expectation(code):
    exact = rus.expected_cost(code, 0.05)
    sampled = rus.monte_carlo(code, 0.05, shots=200_000, seed=3)
    for key in ("error", "cycles", "injections"):
        assert sampled[key] == pytest.approx(exact[key], rel=0.02)


def test_block_depth_matches_eq_c2():
    assert rus.block_depth(1) == pytest.approx(2)
    assert rus.block_depth(8) == pytest.approx(4.42, abs=0.005)
