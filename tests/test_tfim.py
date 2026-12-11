import math
import pytest
from qec_star.magic_states.tfim import (PAPER_RTOL, largest_dt, n_bonds, n_sites, n_steps,
                                     paper_counts, tfim_counts, trotter_error_1st,
                                     trotter_error_2nd)
# Targets from Section 3.B and the Figure 5 legend:
# 8x8 TFIM, J = g = 1, T* = 2.0 (zJ)^-1, eps_trot = 0.01, second-order Trotter
# dt* = 0.0274 (zJ)^-1, 73 Trotter steps, ~1.4 x 10^4 R_Z
# Equation D3: E2 = n [dt^3/12 * 4 delta^2 N_s |g| J^2 + dt^3/24 * 16 N_b g^2 |J|]
# Section 3.B: roughly two transversal Cliffords per rotation for the TFIM
T_PAPER = 0.5 # T* = 2.0 (zJ)^-1 with  z = 4, in units of 1/J

@pytest.fixture
def paper():
    """the paper's operating point (73 steps)"""
    return paper_counts()

@pytest.fixture
def strict():
    """Equation D3 with no slack on the 0.01 budget (74 steps)"""
    return tfim_counts()


# lattice
def test_8x8_lattice_has_64_sites_and_128_bonds():
    assert n_sites(8) == 64
    assert n_bonds(8) == 128

@pytest.mark.parametrize("L", [0, 3, 7, -2, 2.0, True])
def test_odd_or_bad_L_is_rejected(L):
    # Section 2"where L is even"
    with pytest.raises(ValueError):
        n_sites(L)


# Trotter bound (Equation D3)
def test_eq_d3_by_hand_at_the_paper_point():
    dt = T_PAPER / 73
    by_hand = 73 * (dt ** 3 / 12 * 4 * 16 * 64 + dt ** 3 / 24 * 16 * 128)
    assert trotter_error_2nd(dt, 73) == pytest.approx(by_hand)
    # 0.08% over budget, which is why the strict search needs 74 steps
    assert trotter_error_2nd(dt, 73) == pytest.approx(0.010008, abs=1e-6)

def test_eq_d3_scales_as_dt_cubed_and_linear_in_steps():
    assert trotter_error_2nd(2e-3, 10) == pytest.approx(8 * trotter_error_2nd(1e-3, 10))
    assert trotter_error_2nd(1e-3, 20) == pytest.approx(2 * trotter_error_2nd(1e-3, 10))

def test_eq_d3_coupling_dependence():
    # first term ~ |g| J^2, second ~ g^2 |J|
    base = trotter_error_2nd(1e-3, 1, J=1, g=1)
    assert trotter_error_2nd(1e-3, 1, J=1, g=0) == 0
    assert trotter_error_2nd(1e-3, 1, J=2, g=1) == pytest.approx(base * (4 * 341.333 + 2 * 85.333) / 426.667, rel=1e-4)

def test_second_order_beats_first_order_at_small_dt():
    dt = T_PAPER / 73
    assert trotter_error_2nd(dt, 73) < trotter_error_1st(dt, 73)

def test_n_steps_is_ceil():
    assert n_steps(0.5, 0.5 / 73) == 73
    assert n_steps(0.5, 0.5 / 73 * 1.001) == 73
    assert n_steps(0.5, 0.5 / 73 * 0.999) == 74


# dt* search (Eq D1)
def test_paper_point_reproduces_dt_star_and_73_steps(paper):
    assert paper.steps == 73
    assert round(paper.dt_zJ, 4) == 0.0274
    assert paper.T_zJ == pytest.approx(2.0)
    assert paper.trotter_error <= 0.01 * (1 + PAPER_RTOL)

def test_strict_budget_needs_74_steps(strict):
    assert strict.steps == 74
    assert strict.trotter_error <= 0.01
    assert strict.dt_zJ == pytest.approx(0.02727, abs=1e-5)

def test_dt_star_is_the_largest_allowed_step():
    dt = largest_dt(T_PAPER, 0.01)
    assert trotter_error_2nd(dt, n_steps(T_PAPER, dt)) <= 0.01
    # a slightly larger dt breaks the budget or changes the step count
    bigger = dt * 1.0001
    assert (trotter_error_2nd(bigger, n_steps(T_PAPER, bigger)) > 0.01
            or n_steps(T_PAPER, bigger) < n_steps(T_PAPER, dt))

def test_every_allowed_step_count_respects_the_budget():
    # no n smaller than the chosen one fits the budget
    n = tfim_counts().steps
    assert trotter_error_2nd(T_PAPER / n, n) <= 0.01
    assert trotter_error_2nd(T_PAPER / (n - 1), n - 1) > 0.01

def test_tighter_budget_means_more_steps():
    assert tfim_counts(eps_trot=1e-3).steps > tfim_counts(eps_trot=1e-2).steps

def test_longer_time_means_more_steps():
    # T* = 4 and 8 (zJ)^-1 appear in Figure 6
    s2, s4, s8 = (tfim_counts(T_zJ=T).steps for T in (2.0, 4.0, 8.0))
    assert s2 < s4 < s8


# gate counts
def test_rz_count_is_about_1_4e4(paper):
    # Figure 5 legend: "TFIM (1.4 x 10^4 R_Z ...)"
    assert paper.n_rz == 73 * 128 + 74 * 64 == 14_080
    assert round(paper.n_rz, -3) == 14_000

def test_two_cliffords_per_rotation(paper):
    assert paper.n_cnot == 2 * 73 * 128
    assert paper.n_h == 2 * 74 * 64
    assert paper.cliffords_per_rotation() == 2
    assert paper.n_cliff == paper.n_cnot + paper.n_h

def test_one_logical_per_spin(paper):
    assert paper.n_logical == 64

def test_angles_add_up_and_cover_time_T(paper):
    assert sum(paper.angles.values()) == paper.n_rz
    # sum of X angles = 2 g T (every site rotated through total time T), same for every bond
    dt = paper.dt_step
    zz = 73 * 128 * 2 * dt
    x = (72 * 64) * 2 * dt + 2 * 64 * dt
    assert sum(t * n for t, n in paper.angles.items()) == pytest.approx(zz + x)
    assert x / 64 == pytest.approx(2 * T_PAPER)

def test_angles_sit_in_the_trotter_band(paper):
    # Figure 4b / Figure 19b: Trotter angles ~1e-2 rad
    assert all(5e-3 < t < 2e-2 for t in paper.angles)
    assert paper.mean_angle() == pytest.approx(2 * T_PAPER / 73, rel=0.01)

def test_layer_counts(paper):
    # A layer can couple at most 32 disjoint pairs on the 64-site lattice.
    # Covering all 128 bonds takes four matchings per Trotter step.
    assert paper.zz_sublayers == 4
    assert paper.rz_layers == 4 * 73 + 74
    assert paper.cnot_layers == 2 * 4 * 73
    assert paper.h_layers == 2 * 74
    assert paper.shift_layers == 2 * 73

def test_shifts_are_not_cliffords():
    a, b = tfim_counts(shifts_per_step=0), tfim_counts(shifts_per_step=4)
    assert a.n_cliff == b.n_cliff
    assert b.shift_layers == 4 * b.steps

def test_counts_scale_with_lattice():
    small, big = tfim_counts(L=4), tfim_counts(L=8)
    assert small.n_logical == 16 and big.n_logical == 64
    # bigger lattice, bigger bound, so smaller steps
    assert big.steps > small.steps

def test_transverse_field_zero_needs_one_step():
    c = tfim_counts(g=0.0)
    assert c.steps == 1
    assert c.trotter_error == 0

def test_bad_inputs():
    with pytest.raises(ValueError):
        tfim_counts(T_zJ=0)
    with pytest.raises(ValueError):
        tfim_counts(eps_trot=0)
    with pytest.raises(ValueError):
        tfim_counts(rtol=-1)
    with pytest.raises(ValueError):
        tfim_counts(shifts_per_step=-1)
    with pytest.raises(ValueError):
        trotter_error_2nd(1e-3, 0)
