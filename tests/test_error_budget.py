import math
import pytest
from qec_star.magic_states import rus
from qec_star.magic_states.error_budget import (CliffordRates, PAPER_EPS_GATE, combine,
                                                error_budget, paper_clifford_rates, rz_budget,
                                                tfim_budgets, total_error)
from qec_star.magic_states.tfim import paper_counts, tfim_counts
# Eq D11: p_total = 1 - prod_i (1 - p_i)
# Eq D12: eps_RZ = eps_gate - p_Clifford
# Sec III.B: eps_gate = 0.43 (bicycle chain STAR), 0.46 (surface STAR) for the 8x8 TFIM
# App C.4: CNOT ~1e-7 (bicycle d = 6), ~4e-6 (surface d = 9), transversal Clifford ~1e-6 (surface d = 9)

@pytest.fixture(scope="module")
def paper():
    """both architectures with the paper's fits at the paper's TFIM point"""
    return tfim_budgets("paper")


# Eq D11
def test_total_error_by_hand():
    assert total_error({0.1: 2}) == pytest.approx(1 - 0.9 ** 2)
    assert total_error({0.1: 1, 0.2: 1}) == pytest.approx(1 - 0.9 * 0.8)
    assert total_error({}) == 0
    assert total_error({0.3: 0}) == 0
    assert total_error({1.0: 1, 1e-3: 5}) == 1

def test_total_error_keeps_precision_for_tiny_errors():
    # 14,080 gates at 1e-12 each: naive 1 - 0.999...^n would round to 0
    assert total_error({1e-12: 14_080}) == pytest.approx(14_080e-12, rel=1e-6)

def test_total_error_is_about_the_sum_when_small():
    assert total_error({1e-6: 100}) == pytest.approx(1e-4, rel=1e-3)

@pytest.mark.parametrize("bad", [{-0.1: 1}, {1.5: 1}, {0.1: -1}, {0.1: 1.5}])
def test_total_error_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        total_error(bad)

def test_combine():
    assert combine(0.1, 0.2) == pytest.approx(1 - 0.9 * 0.8)
    assert combine(0.1, 0.1) == pytest.approx(1 - 0.81) # equal errors must both count
    assert combine() == 0
    assert combine(1.0, 0.2) == 1


# Eq D12
def test_rz_budget():
    assert rz_budget(0.43, 0.03) == pytest.approx(0.40)
    with pytest.raises(ValueError):
        rz_budget(0.01, 0.02)


# Clifford rates
def test_paper_clifford_rates():
    r = paper_clifford_rates()
    assert r["bicycle"].cnot == 1e-7
    assert r["surface"].cnot == 4e-6
    assert r["surface"].h == 1e-6
    # the teleportation CNOT in rus.py uses the same numbers
    assert rus.paper_codes()["bicycle"].cnot_error == r["bicycle"].cnot
    assert rus.paper_codes()["surface"].cnot_error == r["surface"].cnot

def test_clifford_rates_are_probabilities():
    with pytest.raises(ValueError):
        CliffordRates("bad", cnot=-1e-7, h=0)


# the budget itself
def test_budget_pieces_are_consistent(paper):
    c = paper_counts()
    for k, b in paper.items():
        assert b.n_rz == c.n_rz and b.n_cliff == c.n_cliff
        assert set(b.p_rz) == set(c.angles)
        assert b.eps_gate == pytest.approx(1 - (1 - b.eps_rz) * (1 - b.p_clifford))
        assert b.eps_gate >= max(b.eps_rz, b.p_clifford)

def test_p_rz_comes_from_the_rus_ladder(paper):
    code = rus.paper_codes()["bicycle"]
    for theta, e in paper["bicycle"].p_rz.items():
        assert e == rus.expected_cost(code, theta)["error"]

def test_p_clifford_by_hand(paper):
    c = paper_counts()
    expected = 1 - (1 - 1e-7) ** c.n_cliff
    assert paper["bicycle"].p_clifford == pytest.approx(expected)
    expected = 1 - (1 - 4e-6) ** c.n_cnot * (1 - 1e-6) ** c.n_h
    assert paper["surface"].p_clifford == pytest.approx(expected)

def test_bicycle_reproduces_the_papers_0_43(paper):
    # Sec III.B: 0.43. We get 0.424 with the paper's fits
    assert paper["bicycle"].eps_gate == pytest.approx(PAPER_EPS_GATE["bicycle"], abs=0.02)

def test_bicycle_is_dominated_by_rotations(paper):
    # "the rotation gate is limited by the magic state rather than by the surrounding Clifford" (App C.4)
    assert paper["bicycle"].rz_share() > 0.99

def test_surface_is_worse_than_bicycle(paper):
    assert paper["surface"].eps_gate > paper["bicycle"].eps_gate
    assert paper["surface"].p_clifford > 10 * paper["bicycle"].p_clifford

def test_surface_lands_above_the_papers_0_46(paper):
    # KNOWN GAP: with the paper's own fits the rotations alone give eps_RZ = 0.49 > 0.46,
    # so the difference is in the R_Z cost, not the Clifford count. Pinned so a change shows up
    assert paper["surface"].eps_rz > PAPER_EPS_GATE["surface"]
    assert paper["surface"].eps_gate == pytest.approx(0.530, abs=0.005)

def test_mean_p_rz_is_close_to_alpha_theta_p(paper):
    # Fig 4b: eps ~ alpha theta p with alpha 3.1 (bicycle); mean theta here is ~0.0137
    theta = paper_counts().mean_angle()
    assert paper["bicycle"].mean_p_rz() == pytest.approx(3.1 * theta * 1e-3, rel=0.15)

def test_more_steps_means_more_error():
    a = tfim_budgets("paper", paper_counts())["bicycle"]
    b = tfim_budgets("paper", tfim_counts(T_zJ=4.0))["bicycle"]
    assert b.eps_gate > a.eps_gate

def test_zero_noise_gives_zero_error():
    c = paper_counts()
    code = rus.RusCode("ideal", {1: 0.47, 3: 0.68}, 0.0, 2, 0.0, math.pi)
    b = error_budget(c, code, CliffordRates("ideal", 0.0, 0.0), p=0.0)
    assert b.eps_gate == 0

def test_bad_fits_name():
    with pytest.raises(ValueError):
        tfim_budgets("mine")

def test_our_fits_if_the_results_are_there():
    try:
        ours = tfim_budgets("ours")
    except (FileNotFoundError, ImportError, OSError):
        pytest.skip("needs results/magic_states/*.jsonl")
    assert ours["bicycle"].eps_gate == pytest.approx(0.42, abs=0.02)