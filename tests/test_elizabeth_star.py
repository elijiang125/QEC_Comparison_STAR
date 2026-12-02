import math
import pytest
from qec_star.star import InjectionModel, bicycle_model, surface_model
P = 1e-3
# |tan(θ/2)| = tan^M(θ*/2) Appendix C.1
# p_TMR(θ; M) = [sin^(2/M)(θ/2) + cos^(2/M)(θ/2)]^(-M) Appendix C.1
# s_total = p_init * p_TMR(θ; M)^N * p_loss Appendix C.3.1
# p_init = exp(-\gamma * n_loc * (1-f) * p) on second paragraph of C.3.4
# \epsilon = C(M) * p *(1-f) * θ^{2(1-1/M)} from Eq. 16 under "Closed-form factorization"
# C(M) = 0.47, 0.50, 0.68, 1.66, 2.95, 5.28, 6.79 for M = 1..7
# n_loc = 32lm + 13
# \gamma = 0.93
# M* = 1 for theta/pi \in {1/4, 1/2}, 3 for theta/pi \leq 1/8

@pytest.fixture
def bicycle():
    """[[56,8,6]] (l = 4, m = 7): the block from Appendix C"""
    return bicycle_model(4, 7)

# store some constant values here

def test_n_loc_is_909_for_the_l4_m7_block(bicycle):
    # Appendix C 3 e: "Nloc(ℓ, m) = 32ℓm + 13 = 909"
    assert bicycle.n_loc == 32 * 4 * 7 + 13 == 909


def test_n_loc_grows_with_block_size():
    # Appendix C.3.3: the code-width sweep uses ℓ = 3..6 at m = 7
    assert [bicycle_model(l, 7).n_loc for l in (3, 4, 5, 6)] == [685, 909, 1133, 1357]


def test_constants_match_eq_c9(bicycle):
    assert bicycle.gamma == 0.93
    assert bicycle.C[1] == 0.47 and bicycle.C[3] == 0.68
    assert bicycle.allowed_M == (1, 3)


def test_syndrome_cycles_per_attempt():
    # Section III.1: two SE rounds per TMR attempt, "versus three for the surface code"
    assert bicycle_model().se_cycles_per_attempt == 2
    assert surface_model().se_cycles_per_attempt == 3


def test_surface_tmr_prefactor_from_fig_19():
    # Fig. 19 caption (p. 26): 0.68 p θ^(4/3) bicycle, 0.79 p θ^(4/3) surface, at M = 3
    assert surface_model().C[3] == 0.79

# theta_star value
def test_theta_star_for_small_angle_and_M3(bicycle):
    # 2 atan(tan(0.005)^(1/3)) = about 0.3387
    assert bicycle.theta_star(0.01, 3) == pytest.approx(0.3387, abs=1e-4)

def test_theta_star_is_theta_when_M_is_1(bicycle):
    for theta in (1e-3, 0.1, 1.0):
        assert bicycle.theta_star(theta, 1) == pytest.approx(theta)


def test_theta_star_satisfies_eq_c4(bicycle):
    theta, M = 0.05, 3
    ts = bicycle.theta_star(theta, M)
    assert math.tan(ts / 2) ** M == pytest.approx(math.tan(theta / 2))

# check p_tmr
def test_p_tmr_is_exactly_1_for_M1(bicycle):
    # Appendix C.3.1, "Partition count M": "pTMR(θ; 1) = 1 leaks nothing outside the code space".
    for theta in (0.0, 1e-3, 0.3, math.pi / 2):
        assert bicycle.p_tmr(theta, 1) == pytest.approx(1.0)


def test_p_tmr_small_angle_value_and_expansion(bicycle):
    # 1 - M (θ/2)^(2/M) = 0.9123
    value = bicycle.p_tmr(0.01, 3)
    assert value == pytest.approx(0.9172, abs=1e-4)
    assert value == pytest.approx(1 - 3 * (0.01 / 2) ** (2 / 3), abs=0.01)


def test_p_tmr_is_1_at_zero_angle(bicycle):
    assert bicycle.p_tmr(0.0, 3) == pytest.approx(1.0)


def test_p_tmr_decreases_with_angle(bicycle):
    values = [bicycle.p_tmr(t, 3) for t in (1e-3, 1e-2, 1e-1, math.pi / 8)]
    assert values == sorted(values, reverse=True)

# infidelity tests

def test_M1_infidelity_is_the_flat_floor(bicycle):
    # underneat the C(M) table: "The M = 1 infidelity is the flat floor \epsilon = C(1) p (1 - f) = 4.7 * 10^-4 (1 - f)"
    for theta in (1e-3, 0.1, math.pi / 4):
        assert bicycle.infidelity(theta, 1, P) == pytest.approx(4.7e-4)


def test_M3_infidelity_at_small_angle(bicycle):
    # 0.68 * 10^-3 * 0.01^(4/3) ≈ 1.465 * 10^-6
    assert bicycle.infidelity(0.01, 3, P) == pytest.approx(1.465e-6, rel=1e-3)


def test_infidelity_is_linear_in_p(bicycle):
    # In Appendix C.3.5, they had fitted exponents 1.02, 1.08, 1.01, for theta/pi = 1/8, 1/16, and 1/32
    # theyre consistent with the single power of p from Eq. 16
    for p in (7e-4, 2e-3, 5e-3):
        assert bicycle.infidelity(0.05, 3, p) / bicycle.infidelity(0.05, 3, P) == pytest.approx(p / P)


def test_loss_fraction_scales_infidelity_by_one_minus_f(bicycle):
    # Figure 16, Appendix C.3.4, where "the infidelity scales as \epsilon \propto (1 - f)"
    assert bicycle.infidelity(0.05, 3, P, f=0.7) == pytest.approx(0.3 * bicycle.infidelity(0.05, 3, P))


def test_infidelity_does_not_depend_on_code_size():
    # Figure 15a, Appendix C.3.3: \epsilon collapses across l = 3..6 (set by TMR)
    values = {bicycle_model(l, 7).infidelity(0.05, 3, P) for l in (3, 4, 5, 6)}
    assert len(values) == 1

# pinit + p_loss

def test_p_init_at_paper_operating_point(bicycle):
    # exp(-0.93 * 909 * 1e-3) = about 0.4294
    # Appendix C.3.5 checks the same exponent: fitted rate 844 vs predicted \gamma * n_loc = 845
    assert bicycle.p_init(P) == pytest.approx(0.4294, abs=1e-4)
    assert -math.log(bicycle.p_init(P)) / P == pytest.approx(845, abs=1)


def test_p_loss_is_1_without_loss(bicycle):
    assert bicycle.p_loss(P, f=0.0) == 1.0


def test_heralded_loss_costs_little_acceptance(bicycle):
    # Section III.1): p_init * p_loss "differs from the all-Pauli (f = 0)
    # baseline only by exp[-f (1 - \gamma) n_loc p]"
    # At f = 0.7: 0.4107 vs 0.4294, ratio = about 0.956
    with_loss = bicycle.p_init(P, f=0.7) * bicycle.p_loss(P, f=0.7)
    without = bicycle.p_init(P, f=0.0)
    assert with_loss == pytest.approx(0.4107, abs=1e-4)
    assert with_loss / without == pytest.approx(math.exp(-0.7 * (1 - 0.93) * 909 * P))
    assert with_loss / without == pytest.approx(0.956, abs=1e-3)

# acceptance tests

def test_acceptance_is_the_product_of_eq_c6(bicycle):
    theta, M, p, f = 0.05, 3, P, 0.3
    expected = bicycle.p_init(p, f) * bicycle.p_tmr(theta, M) ** 4 * bicycle.p_loss(p, f)
    assert bicycle.acceptance(theta, M, 4, p, f) == pytest.approx(expected)


def test_each_extra_rotated_logical_costs_one_p_tmr_factor(bicycle):
    # Appendix C.3.2, Figure 14: p_init is paid once per block; each rotated logical adds one p_TMR factor
    # "errors are independent across N"
    theta, M = 0.05, 3
    for N in range(2, bicycle.k + 1):
        ratio = bicycle.acceptance(theta, M, N, P) / bicycle.acceptance(theta, M, N - 1, P)
        assert ratio == pytest.approx(bicycle.p_tmr(theta, M))


def test_per_logical_infidelity_has_no_N_dependence(bicycle):
    # Appendix 3.3.2, Figure 13: \epsilon is "statistically indistinguishable across N"
    # model's infidelity therefore takes no N
    # The any-logical rate = 1 - (1 - \epsilon)^N
    eps = bicycle.infidelity(0.05, 3, P)
    eps_any_6 = 1 - (1 - eps) ** 6
    assert eps_any_6 == pytest.approx(6 * eps, rel=1e-3)     # independent and rare: adds up


def test_M1_acceptance_does_not_depend_on_angle(bicycle):
    assert bicycle.acceptance(0.01, 1, 8, P) == pytest.approx(bicycle.acceptance(1.0, 1, 8, P))

# nd finally the best_M

@pytest.mark.parametrize("fraction, expected", [(1/32, 3), (1/16, 3), (1/8, 3), (1/4, 1), (1/2, 1)])
def test_best_M_matches_eq_c10(bicycle, fraction, expected):
    assert bicycle.best_M(fraction * math.pi, P) == expected


def test_best_M_crossover_is_near_0_24_pi(bicycle):
    # C(3) p θ^(4/3) = C(1) p "places the crossover at \theta/\pi = about 0.24"
    crossover = (0.47 / 0.68) ** (3 / 4) / math.pi
    assert crossover == pytest.approx(0.24, abs=0.005)
    assert bicycle.best_M(0.23 * math.pi, P) == 3
    assert bicycle.best_M(0.25 * math.pi, P) == 1


def test_best_M_does_not_depend_on_p_or_f(bicycle):
    # p & (1 - f) multiply both options -> \theta decides
    for p, f in ((7e-4, 0.0), (5e-3, 0.0), (1e-3, 0.7)):
        assert bicycle.best_M(0.1, p, f) == 3
        assert bicycle.best_M(math.pi / 2, p, f) == 1

# check inputs real quick

@pytest.mark.parametrize("call", [
    lambda m: m.infidelity(0.1, 3, -1e-3), # p HAS to be negative
    lambda m: m.infidelity(0.1, 3, 1.5), # p > 1
    lambda m: m.infidelity(0.1, 3, P, f=1.5), # f > 1
    lambda m: m.infidelity(-0.1, 3, P), # negative \theta angle
    lambda m: m.p_tmr(0.1, 2), # M not \in allowed_M
    lambda m: m.acceptance(0.1, 3, 0, P), # N < 1
    lambda m: m.acceptance(0.1, 3, 9, P), # N > k = 8
])
def test_bad_inputs_raise(bicycle, call):
    with pytest.raises(ValueError):
        call(bicycle)


# test phase 1 circuit woohoo!

