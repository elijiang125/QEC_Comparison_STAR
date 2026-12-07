import math
import pytest
from qec_star.magic_states import rus
from qec_star.magic_states.end_to_end import (Architecture, PAPER_BICYCLE_QUBITS, PAPER_BICYCLE_SECONDS,
                                              PAPER_QUBIT_RATIO, batch_cycles, bicycle_architecture,
                                              clifford_cycles, rotation_volume, surface_architecture,
                                              sweep)
from qec_star.magic_states.tfim import paper_counts, tfim_counts
# Equation D14: Q_phys = 2 (Q_data + Q_magic); bicycle hardware holds 2 Q_phys (two instances)
# Equation D15: t_run = (V_RZ / Q_magic + V_Cliff / Q_data) t_cycle; bicycle per-shot = t_run / 2
# Section 3.B: bicycle STAR 1,904-3,584 qubits, 8-116 s per shot; surface STAR ~5.5x the qubits
# cycle times 2 ms (bicycle), 1 ms (surface)

@pytest.fixture(scope="module")
def bike():
    return sweep(bicycle_architecture())

@pytest.fixture(scope="module")
def surf():
    return sweep(surface_architecture())


# architectures
def test_bicycle_factory_is_half_a_56_8_6_block():
    a = bicycle_architecture()
    assert (a.n_factory, a.slots, a.cycle_ms, a.parallel_shots) == (28, 4, 2.0, 2)

def test_surface_factory_is_one_d9_patch():
    a = surface_architecture()
    assert (a.n_factory, a.slots, a.cycle_ms, a.parallel_shots) == (81, 1, 1.0, 1)

def test_bad_architecture():
    with pytest.raises(ValueError):
        Architecture("x", rus.paper_codes()["bicycle"], None, 0, 1, 2.0, 1)


# parallel RUS batches
def test_one_slot_batch_is_the_serial_rus_ladder():
    # with one slot the batch model must be exactly rus.expected_cost
    for key in ("bicycle", "surface"):
        code = rus.paper_codes()[key]
        for theta in (1e-3, 0.0137, 0.3):
            assert batch_cycles(code, theta, 1) == pytest.approx(rus.expected_cost(code, theta)["cycles"])

def test_parallel_batch_is_cheaper_per_rotation_but_slower_per_batch():
    code = rus.paper_codes()["bicycle"]
    one, four = batch_cycles(code, 0.0137, 1), batch_cycles(code, 0.0137, 4)
    assert four > one        # waiting for the slowest of 4 ladders
    assert four / 4 < one    # but cheaper per rotation

def test_batch_with_perfect_acceptance_counts_levels():
    # p = 0 makes every attempt succeed: cycles = (cycles_per_attempt + teleport) * expected depth
    code = rus.RusCode("ideal", {1: 0.47, 3: 0.68}, 0.0, 2, 0.0, math.pi)
    tiny = 1e-9 # p_TMR ~ 1, ladder long enough that the depth sum converges
    depth = rus.block_depth(4)
    assert batch_cycles(code, tiny, 4, p=0.0) == pytest.approx(3 * depth, rel=0.02)

def test_bad_slots():
    with pytest.raises(ValueError):
        batch_cycles(rus.paper_codes()["bicycle"], 0.01, 0)


# volumes
def test_clifford_cycles_are_cnot_plus_h_layers():
    c = paper_counts()
    assert clifford_cycles(c) == c.cnot_layers + c.h_layers == 8 * 73 + 2 * 74
    assert clifford_cycles(c, shift_cycles=1) == clifford_cycles(c) + c.shift_layers

def test_rotation_volume_grows_with_rotations():
    a = bicycle_architecture()
    assert rotation_volume(tfim_counts(T_zJ=4.0), a) > rotation_volume(paper_counts(), a)


# Figure 5: qubits
def test_bicycle_qubits_match_the_paper_exactly(bike):
    assert bike[0].physical_qubits == PAPER_BICYCLE_QUBITS[0] == 4 * (448 + 28)
    assert bike[-1].physical_qubits == PAPER_BICYCLE_QUBITS[1] == 4 * (448 + 16 * 28)
    assert len(bike) == 16 # 64 logicals / 4 slots

def test_surface_qubits_are_about_5_5x(bike, surf):
    assert surf[0].physical_qubits == 2 * (64 * 81 + 81)
    assert surf[0].physical_qubits / bike[0].physical_qubits == pytest.approx(PAPER_QUBIT_RATIO, rel=0.02)
    assert len(surf) == 64


# Figure 5: runtime
def test_bicycle_runtime_is_within_15_percent_of_the_paper(bike):
    fast, slow = bike[-1].seconds_per_shot, bike[0].seconds_per_shot
    assert fast == pytest.approx(PAPER_BICYCLE_SECONDS[0], rel=0.15)
    assert slow == pytest.approx(PAPER_BICYCLE_SECONDS[1], rel=0.15)

def test_more_factories_means_more_qubits_and_less_time(bike, surf):
    for pts in (bike, surf):
        assert all(a.physical_qubits < b.physical_qubits for a, b in zip(pts, pts[1:]))
        assert all(a.seconds_per_shot > b.seconds_per_shot for a, b in zip(pts, pts[1:]))

def test_bicycle_per_shot_is_half_the_wall_time(bike):
    # same sweep with one instance: per-shot time doubles, atoms halve
    a = bicycle_architecture()
    single = Architecture(a.name, a.code, a.block, a.n_factory, a.slots, a.cycle_ms, 1)
    one = sweep(single)
    assert one[0].seconds_per_shot == pytest.approx(2 * bike[0].seconds_per_shot)
    assert 2 * one[0].physical_qubits == bike[0].physical_qubits

def test_similar_speed_at_matched_magic_slots(bike, surf):
    # Section 3.B: bicycle STAR at ~5.5x fewer qubits "at similar speed"
    for f in (1, 4, 16):
        b, s = bike[f - 1], surf[4 * f - 1]
        assert s.seconds_per_shot == pytest.approx(b.seconds_per_shot, rel=0.3)
        assert s.physical_qubits > 5 * b.physical_qubits