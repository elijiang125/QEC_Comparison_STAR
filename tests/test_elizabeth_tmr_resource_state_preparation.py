import math
import pytest
import stim
import numpy as np
import clifft
import itertools

from qec_star.codes import bicycle_chain_matrix, row_slice_logicals
from qec_star.gf2 import in_rowspace
from qec_star.star import bicycle_model, n_loc_bicycle
from qec_star.resource_state_preparation import (build_prep_circuit, estimate_acceptance, estimate_p_init, logical_x_flip_rate, noise_locations, noisy_prep_circuit, prep_circuit_text, theta_star, tmr_groups, x_correction)

# okay so we gotta figure out the following:
# 1. logical state is cos^M(theta*/2)|+> + (-i)^M sin^M(theta*/2)|-> (Eq. C3 in Appendix C)
# 2. |tan(theta/2)| = tan^M(theta*/2) -> state is R_z(plusminus theta)|+>_L (Eq. C4 in Appendix C)
# 3. if noiseless, p_TMR(theta; M) = [sin^(2/M)(theta/2) + cos^(2/M)(theta/2)]^(-M) (Eq. C5 in Appendix C)
# 4. make sure s_total = p_init * p_TMR(theta; M)^N * p_loss (Eq. C6 in Appendix C)
# 5. make sure p_init exp(-gamma N_loc (1 - f) p), gamma = 0.93, N_loc = 32lm + 13
# 6. figure out a test on why the "TMR cascade" is around 13?
# 7. n_loc = 909 at l=4, m=7. Doesn't have to be exact, but somewhat close
# 8. gamma * n_loc = 845. How? hahaha no clue check last paragraph of page 22 or Figure 17b to find out why!
# 9. "bicycle chain block accepts at 0.43" (Appendix C, Section 4 on RUS & Clifford gate floor)

PHYSICAL_ERROR_RATE = 1e-3
SHOTS = 100_000
BICYCLE_MODEL = bicycle_model(4,7)
SEED = 5

@pytest.mark.parametrize("theta, M", [(0.01, 3), (0.05, 3), (math.pi / 8, 3), (0.3, 1)])
def test_theta_star_is_c4(theta, M):
    assert theta_star(theta, M) == pytest.approx(BICYCLE_MODEL.theta_star(theta, M))
    assert math.tan(theta_star(theta, M) / 2) ** M == pytest.approx(math.tan(theta / 2))

def test_groups_split_the_logical_string():
    # artition the support of Z_L into M disjoint subsets {c_j}
    support = set(row_slice_logicals(4, 7)[0].nonzero()[0])
    groups = tmr_groups(4, 7, 0, 3)
    assert [len(g) for g in groups] == [3, 2, 2]
    assert set().union(*map(set, groups)) == support
    assert sum(len(g) for g in groups) == len(support)
    assert tmr_groups(4, 7, 0, 1) == [sorted(support)]


@pytest.mark.parametrize("logical", range(8))
def test_no_group_or_product_of_groups_is_a_stabilizer(logical):
    # the partition "subject only to the condition that no Z_c, nor any product of them, be a stabilizer"
    # wait oh shit they can't be in rowspace
    H = bicycle_chain_matrix(4, 7)
    groups = tmr_groups(4, 7, logical, 3)
    for r in range(1, len(groups) + 1):
        for subset in itertools.combinations(groups, r):
            v = np.zeros(H.shape[1], dtype=np.uint8)
            v[[q for g in subset for q in g]] = 1
            assert not in_rowspace(H, v)

def test_x_correction_clears_all_z_syndromes():
    # Check figure 11 where Z-only round is used for a classical Pauli X correction
    # s = H @ e % 2 must match the Z-only syndromes
    H = bicycle_chain_matrix(4, 7)
    corr = x_correction(4, 7)
    rng = np.random.default_rng(SEED)
    for _ in range(50):
        error = rng.integers(0, 2, H.shape[1], dtype=np.uint8)
        s = H @ error % 2
        e = np.zeros(H.shape[1], dtype=np.uint8)
        for q, checks in corr.items():
            e[q] = s[checks].sum() % 2
        assert np.array_equal(H @ e % 2, s)

# okie let's try a noiseless circuit

@pytest.mark.parametrize("l, m", [(3, 7), (4, 7)])
def test_noiseless_circuit_never_rejects(l, m):
    sampler = build_prep_circuit(l, m).compile_detector_sampler(seed=SEED)
    assert not sampler.sample(1000).any()

def test_one_detector_per_check():
    # s_XZ: lm X-checks + lm Z-checks of the final round, 56 at l = 4, m = 7
    assert build_prep_circuit(4, 7).num_detectors == 56

def test_uses_the_whole_block():
    # n = 2lm data qubits plus one ancilla per check (2lm), so 4lm atoms
    assert build_prep_circuit(4, 7).num_qubits == 4 * 4 * 7

def _with_error_after_prep(gate, qubit):
    c = build_prep_circuit(4, 7)
    first_tick = next(i for i, op in enumerate(c) if op.name == "TICK")
    return c[:first_tick] + stim.Circuit(f"{gate}(1) {qubit}") + c[first_tick:]

def test_z_error_on_a_data_qubit_is_caught():
    # Z|+> = |->, flips the final X-checks on qubit
    c = _with_error_after_prep("Z_ERROR", 0)
    assert c.compile_detector_sampler(seed=SEED).sample(10).any(axis=1).all()

def test_x_error_on_a_data_qubit_right_after_prep_is_harmless():
    # X|+> = |+> so it never gets caught, which is why \gamma < 1
    c = _with_error_after_prep("X_ERROR", 0)
    assert not c.compile_detector_sampler(seed=SEED).sample(10).any()

# NOISY NOISY NOISY our n_loc becomes 32lm + 13

@pytest.mark.parametrize("l, m", [(3, 7), (4, 7), (5, 7), (6, 7)])
def test_noise_locations_by_hand(l, m):
    # for resets, 2lm data + lm Z-ancillas (Z-only round) + 2lm ancillas (full round) = 5lm
    # 8 layers * lm (Z-only round) + 8 layers * 2lm (full round) = 24lm for cnots
    # when measuring, lm (Z-only round) + 2lm (full round) = 3lm
    assert noise_locations(l, m) == {"prep": 5 * l * m, "two_qubit": 24 * l * m,
                                     "measurement": 3 * l * m}

#def test_noise_locations_match_the_32lm_term_of_n_loc():
    # The 13 is "the TMR cascade, a size-independent constant"
    #??????? wat do i do here 

def test_idle_noise_is_opt_in():
    plain = noisy_prep_circuit(4, 7, PHYSICAL_ERROR_RATE)
    with_idle = noisy_prep_circuit(4, 7, PHYSICAL_ERROR_RATE, idle=PHYSICAL_ERROR_RATE)
    assert with_idle.num_detectors == plain.num_detectors
    assert len(str(with_idle)) > len(str(plain))

# compare acceptance with p_init

def test_acceptance_is_close_to_the_paper_at_the_operating_point():
    # paper says around 0.43 and p_init = 0.4294
    s = estimate_p_init(4, 7, PHYSICAL_ERROR_RATE, shots=SHOTS, seed=SEED)
    assert s == pytest.approx(BICYCLE_MODEL.p_init(PHYSICAL_ERROR_RATE), rel=0.08)
    assert s == pytest.approx(0.43, rel=0.08)

def test_fraction_of_faults_caught_is_near_gamma():
    # paper says 0.93 
    s = estimate_p_init(4, 7, PHYSICAL_ERROR_RATE, shots=SHOTS, seed=SEED)
    gamma_circuit = -math.log(s) / (sum(noise_locations(4, 7).values()) * PHYSICAL_ERROR_RATE)
    assert gamma_circuit == pytest.approx(0.93, abs=0.08)

# check some inputs
@pytest.mark.parametrize("call", [
    lambda: build_prep_circuit(0, 7),
    lambda: noisy_prep_circuit(4, 7, -1e-3),
    lambda: noisy_prep_circuit(4, 7, 1.5),
    lambda: estimate_p_init(4, 7, PHYSICAL_ERROR_RATE, shots=0),
    lambda: tmr_groups(4, 7, 8, 3),
    lambda: tmr_groups(4, 7, 0, 8), 
    # throw error because M can't be > 7
    lambda: prep_circuit_text(4, 7, theta=-0.1),
    lambda: prep_circuit_text(4, 7, logicals=(0, 0)),
])
def test_bad_inputs_raise(call):
    with pytest.raises(ValueError):
        call()
