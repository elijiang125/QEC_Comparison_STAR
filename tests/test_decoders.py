"""Tests for the readout decoders (magic_states/decoders.py)."""
import itertools

import numpy as np
import pytest

from qec_star.magic_states.decoders import decode_readout, min_weight_error, min_weight_pauli
from qec_star.qec_codes import surface as sc
from qec_star.qec_codes.codes import bicycle_chain_matrix


def _brute_min_weight(H, s, max_w=3):
    n = H.shape[1]
    for w in range(max_w + 1):
        for support in itertools.combinations(range(n), w):
            e = np.zeros(n, np.uint8)
            e[list(support)] = 1
            if np.array_equal(H @ e % 2, s):
                return w
    return None


@pytest.mark.parametrize("H", [sc.rotated_surface_code(3)[0], sc.rotated_surface_code(5)[1],
                               bicycle_chain_matrix(3, 7)], ids=["surface3_Hx", "surface5_Hz", "bicycle3"])
def test_mle_matches_brute_force(H):
    rng = np.random.default_rng(1)
    for _ in range(15):
        e = (rng.random(H.shape[1]) < 0.06).astype(np.uint8)
        s = H @ e % 2
        found = min_weight_error(H, s)
        assert np.array_equal(H @ found % 2, s)
        best = _brute_min_weight(H, s)
        if best is not None:
            assert found.sum() == best


def test_joint_counts_a_y_once():
    Hx, Hz = sc.rotated_surface_code(5)
    y = np.zeros(25, np.uint8)
    y[12] = 1                                            # one Y on the centre qubit
    fx, fz = min_weight_pauli(Hz, Hx, Hz @ y % 2, Hx @ y % 2)
    assert np.array_equal(Hz @ fx % 2, Hz @ y % 2) and np.array_equal(Hx @ fz % 2, Hx @ y % 2)
    assert (fx | fz).sum() == 1                          # one qubit carries both flips: a Y


def test_joint_can_beat_separate_on_correlated_errors():
    # two Y errors vs one X and one Z: joint MLE prefers explanations that reuse qubits
    Hx, Hz = sc.rotated_surface_code(5)
    rng = np.random.default_rng(4)
    for _ in range(20):
        ys = rng.choice(25, 2, replace=False)
        e = np.zeros(25, np.uint8)
        e[ys] = 1
        fx, fz = min_weight_pauli(Hz, Hx, Hz @ e % 2, Hx @ e % 2)
        assert (fx | fz).sum() <= 2


@pytest.mark.parametrize("decoder", ["bposd", "mle", "mle_joint"])
def test_every_decoder_clears_the_syndrome(decoder):
    Hx, Hz = sc.rotated_surface_code(5)
    rng = np.random.default_rng(2)
    z = (rng.random((200, 25)) < 0.03).astype(np.uint8)
    x = (rng.random((200, 25)) < 0.03).astype(np.uint8)
    cz, cx = decode_readout(z, x, Hz, Hx, 1e-3, decoder)
    assert not (cz @ Hz.T % 2).any() and not (cx @ Hx.T % 2).any()


def test_none_and_unknown_decoder():
    Hx, Hz = sc.rotated_surface_code(3)
    z = np.ones((2, 9), np.uint8)
    assert decode_readout(z, z, Hz, Hx, 1e-3, "none")[0] is z
    with pytest.raises(ValueError):
        decode_readout(z, z, Hz, Hx, 1e-3, "gurobi")
