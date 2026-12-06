"""Tests for the surface-code STAR resource-state check (surface_star.py) and the
Appendix C.4 surface-code values in star.surface_model."""

import math

import numpy as np
import pytest
import stim

from qec_star import surface as sc
from qec_star import surface_star as ss
from qec_star.star import surface_model

P = 1e-3


# Appendix C.4 values in the analytic model

def test_surface_model_uses_c4_values():
    m = surface_model()
    assert m.gamma == 5.0
    assert m.n_loc == 243                     # N_cyc * d^2 = 3 * 81
    assert m.C[3] == 0.79
    assert m.se_cycles_per_attempt == 3


def test_surface_p_init_matches_paper_quote():
    # C.4: state-prep acceptance ~ 0.29 for the d = 9 surface code at p = 1e-3
    assert surface_model().p_init(P) == pytest.approx(math.exp(-5.0 * 243 * P))
    assert surface_model().p_init(P) == pytest.approx(0.29, abs=0.01)


def test_surface_model_other_distances_and_overrides():
    assert surface_model(d=7).n_loc == 147
    assert surface_model(n_loc=100).n_loc == 100
    assert surface_model(c1=0.5).allowed_M == (1, 3)
    with pytest.raises(ValueError):
        surface_model(d=4)


def test_surface_acceptance_has_no_open_n_loc():
    # it used to raise because n_loc was None
    m = surface_model()
    assert 0 < m.acceptance(0.1, 3, 1, P) < m.p_init(P)


# Circuit pieces

@pytest.mark.parametrize("d,M,sizes", [(3, 3, [1, 1, 1]), (7, 3, [3, 2, 2]), (9, 3, [3, 3, 3]), (5, 1, [5])])
def test_tmr_groups_split_the_logical_z_string(d, M, sizes):
    groups = ss.tmr_groups(d, M)
    assert [len(g) for g in groups] == sizes
    _, Lz = sc.logicals(d)
    assert sorted(q for g in groups for q in g) == list(Lz.nonzero()[0])


@pytest.mark.parametrize("d", [3, 5, 7, 9])
def test_x_correction_fixes_every_z_syndrome(d):
    _, Hz = sc.rotated_surface_code(d)
    D = np.zeros((Hz.shape[1], Hz.shape[0]), dtype=np.uint8)
    for q, checks in ss.x_correction(d).items():
        D[q, checks] = 1
    assert np.array_equal(Hz.astype(int) @ D % 2, np.eye(Hz.shape[0], dtype=int))


@pytest.mark.parametrize("d", [3, 5, 7])
def test_noiseless_attempt_is_always_kept(d):
    c = ss.prep_circuit(d)
    assert c.num_detectors == 2 * (d * d - 1)  # every check, two rounds
    assert ss.estimate_p_init(d, 0.0, shots=2_000, seed=1) == 1.0


@pytest.mark.parametrize("d", [3, 5])
def test_noisy_detectors_are_deterministic(d):
    # Stim raises if any detector is random without noise
    stim.Circuit(ss.prep_circuit_text(d, P)).detector_error_model()


def test_noise_locations_d3():
    # d = 3: 4 X-checks and 4 Z-checks, each type has 12 CNOTs per round
    loc = ss.noise_locations(3)
    assert loc["prep"] == 9 + 4 + 2 * 8         # data RX, Z-only round resets, two full rounds
    assert loc["two_qubit"] == 12 + 2 * 24      # Z-only round, then two full rounds
    assert loc["measurement"] == 4 + 2 * 8


def test_noisy_p_init_close_to_appendix_c4():
    # idle off accepts a bit more than the paper's fit, idle = p a bit less
    s = ss.estimate_p_init(5, P, shots=50_000, seed=3)
    assert 0.95 < s / ss.paper_p_init(5, P) < 1.2
    s_idle = ss.estimate_p_init(5, P, shots=50_000, seed=3, idle=P)
    assert s_idle < s


# Non-Clifford part (Clifft)

clifft = pytest.importorskip("clifft")


@pytest.mark.parametrize("frac", [1 / 16, 1 / 8])
def test_noiseless_tmr_acceptance_matches_eq_c5(frac):
    theta, n = frac * math.pi, 20_000
    kept = ss.estimate_acceptance(3, 0.0, theta, 3, shots=n, seed=11)
    target = ss.p_tmr(theta, 3)
    assert abs(kept - target) < 5 * math.sqrt(target * (1 - target) / n)


@pytest.mark.parametrize("frac", [1 / 16, 1 / 8])
def test_noiseless_rotation_lands_on_theta(frac):
    theta, n = frac * math.pi, 20_000
    flip = ss.logical_x_flip_rate(3, theta, 3, shots=n, seed=12)
    target = math.sin(theta / 2) ** 2
    kept = ss.p_tmr(theta, 3)
    assert abs(flip - target) < 5 * math.sqrt(target * (1 - target) / (n * kept))
