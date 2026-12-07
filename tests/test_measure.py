import math
import pytest
import sinter
from qec_star.magic_states import rus
from qec_star.magic_states.error_budget import error_budget, paper_clifford_rates
from qec_star.magic_states.measure import (MemoryRate, idle_error, load_points, measured_budget,
                                            memory_rate, proxy_clifford_rates, with_cnot_error)
from qec_star.magic_states.tfim import paper_counts
# per_round = (X rate + Z rate), each already / (k * rounds)
# fit per_round = A p^b when p wasn't sampled
# proxy: p_CNOT = 1 - (1 - per_round)^2, p_H = per_round (one SE round each)


def _row(family, d, k, basis, p, errors, shots):
    meta = {"family": family, "code": f"{family} d={d}", "params": [d], "distance": d, "k": k,
            "atoms": 2 * d * d - 1, "basis": basis, "rounds": 3 * d, "p": p, "noise": "test"}
    return sinter.TaskStats(strong_id=f"{family}{d}{basis}{p}", decoder="pymatching", json_metadata=meta,
                            shots=shots, errors=errors, discards=0, seconds=1.0)

@pytest.fixture
def csv(tmp_path):
    """surface d = 9: exact power law per_round = 1e3 * p^3 in each basis, at three high p"""
    rows = []
    for p in (2e-3, 3e-3, 5e-3):
        per_round = 1e3 * p ** 3
        shots = 10_000_000
        errors = round(per_round * 27 * shots) # k = 1, rounds = 27
        rows += [_row("surface", 9, 1, b, p, errors, shots) for b in ("X", "Z")]
    rows.append(_row("surface", 9, 1, "X", 1e-2, 5, 100)) # too few failures, must be ignored
    path = tmp_path / "s.csv"
    path.write_text(sinter.CSV_HEADER + "\n" + "\n".join(r.to_csv_line() for r in rows) + "\n")
    return [path]


def test_measured_point_is_x_plus_z(csv):
    r = memory_rate(load_points(csv), "surface", 9, p=3e-3)
    assert r.source == "measured"
    assert r.per_round == pytest.approx(2 * 1e3 * 3e-3 ** 3, rel=1e-3)

def test_fit_recovers_the_power_law(csv):
    r = memory_rate(load_points(csv), "surface", 9, p=1e-3)
    assert r.source.startswith("fit A p^3.00")
    assert r.per_round == pytest.approx(2 * 1e3 * 1e-3 ** 3, rel=1e-2)

def test_points_with_few_failures_are_left_out(csv):
    r = memory_rate(load_points(csv), "surface", 9, p=1e-3)
    assert "0.01" not in r.source

def test_missing_code_says_why(csv):
    with pytest.raises(ValueError, match="bicycle d = 6"):
        memory_rate(load_points(csv), "bicycle", 6)

def test_proxy_rates():
    r = MemoryRate("surface", 9, 1e-3, 1e-7, "measured")
    c = proxy_clifford_rates(r)
    assert c.cnot == pytest.approx(2e-7, rel=1e-6)
    assert c.h == pytest.approx(1e-7)
    assert "proxy" in c.name

def test_with_cnot_error_keeps_the_injection_fits():
    code = rus.paper_codes()["surface"]
    mine = with_cnot_error(code, 1e-7)
    assert mine.cnot_error == 1e-7
    assert (mine.C, mine.gamma_nloc, mine.period) == (code.C, code.gamma_nloc, code.period)

def test_idle_error():
    r = MemoryRate("surface", 9, 1e-3, 1e-7, "measured")
    assert idle_error(r, 64, 1000) == pytest.approx(1 - (1 - 1e-7) ** 64_000)
    assert idle_error(r, 64, 0) == 0
    with pytest.raises(ValueError):
        idle_error(r, 0, 10)

def test_measured_budget_with_paper_rates_matches_error_budget():
    # feed the proxy a per_round that gives exactly the paper's 4e-6 CNOT: then the
    # CNOT part must agree with the paper-rate budget (H differs: proxy 2e-6 vs paper 1e-6)
    per_round = 1 - math.sqrt(1 - 4e-6)
    mine = measured_budget(MemoryRate("surface", 9, 1e-3, per_round, "test"))
    paper = error_budget(paper_counts(), rus.paper_codes()["surface"], paper_clifford_rates()["surface"])
    assert mine.eps_rz == pytest.approx(paper.eps_rz)

def test_lower_clifford_error_lowers_eps_gate():
    lo = measured_budget(MemoryRate("surface", 9, 1e-3, 1e-7, "test"))
    hi = measured_budget(MemoryRate("surface", 9, 1e-3, 1e-5, "test"))
    assert lo.eps_gate < hi.eps_gate