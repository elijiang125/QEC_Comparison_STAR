"""Tests for the simulation pipeline (qec_star.simulate).

Fast by default: nothing here decodes a surface-code circuit or runs a sweep.
The one end-to-end test decodes a one-round bicycle-chain circuit (BP+OSD) and
a small repetition code (PyMatching) for a few shots on one worker. The test
that logical error falls with surface-code distance (proposal item 2b) samples
real data and is marked slow: run it with `pytest -m slow`.

The Tesseract option is checked here with a stand-in for the decoder, so the
wiring is tested on every machine. The two tests that need the real
`tesseract-decoder` (macOS or Linux) skip where it is not installed.
"""
import hashlib
import json
import sys
import types
from pathlib import Path

import numpy as np
import pytest
import sinter
import stim

from qec_star import simulate as sim
from qec_star.hardware.experiments import load_records, wilson_interval

RESULTS = Path(__file__).parent.parent / "results" / "udaya"


def fake_stats(family, params, basis, p, shots, errors, decoder=None):
    """A sinter result row, as if `collect` had produced it (no sampling)."""
    code = sim.Code(family, params)
    decoder = code.decoder if decoder is None else decoder
    return sinter.TaskStats(strong_id=f"{code.name}-{basis}-{p}-{decoder}", decoder=decoder,
                            json_metadata=sim.metadata(code, basis, p, code.default_rounds),
                            shots=shots, errors=errors, seconds=1.0)


# ---------- the codes ----------

def test_code_parameters():
    s3 = sim.Code("surface", (3,))
    assert (s3.name, s3.distance, s3.k, s3.atoms, s3.default_rounds, s3.decoder) == (
        "surface d=3", 3, 1, 17, 9, "pymatching")                   # 2d^2 - 1 atoms, 3d rounds
    b6 = sim.Code("bicycle", (3, 7))
    assert (b6.name, b6.distance, b6.k, b6.atoms, b6.default_rounds, b6.decoder) == (
        "bicycle [[42,6,6]]", 6, 6, 84, 18, sim.BPOSD)              # 2lm data + 2lm ancillas
    b8 = sim.Code("bicycle", (3, 11))
    assert (b8.name, b8.k, b8.atoms, b8.default_rounds) == ("bicycle [[66,6,8]]", 6, 132, 24)
    assert sim.Code.parse("bicycle", "4x7").name == "bicycle [[56,8,6]]"
    assert sim.Code.parse("surface", "5") == sim.Code("surface", [5])
    assert (s3.short_name, b6.short_name) == ("d=3", "[[42,6,6]]")


@pytest.mark.parametrize("family,params", [
    ("toric", (3,)),
    ("surface", (3, 3)),
    ("surface", (1,)),
    ("surface", (4,)),          # even d: the surface module and resources only support odd d (for now)
    ("bicycle", (5, 5)),        # no known distance
])
def test_invalid_codes(family, params):
    with pytest.raises(ValueError):
        sim.Code(family, params)


# ---------- circuits and tasks ----------

@pytest.mark.parametrize("file,family,params", [
    ("validation_surface_team_tesseract.jsonl", "surface", (3,)),
    ("validation_tesseract.jsonl", "bicycle", (3, 7)),
])
def test_circuits_are_the_ones_behind_the_recorded_results(file, family, params):
    """Same noise, same default rounds, byte-identical circuits to Udaya's validated records."""
    records = [r for r in load_records(RESULTS / file)
               if r["architecture"] == family and tuple(r["code"]) == params and r["scenario_id"] == "paper/p1e-3"]
    assert {r["basis"] for r in records} == {"X", "Z"}
    code = sim.Code(family, params)
    for r in records:
        assert r["rounds"] == code.default_rounds
        circuit = sim.noisy_memory(code, r["basis"], 1e-3)
        assert hashlib.sha256(str(circuit).encode()).hexdigest() == r["circuit_sha256"]


def _component_sizes(dem):
    """Number of detectors in each component of each error (components are split by '^')."""
    sizes = []
    for op in dem.flattened():
        if op.type == "error":
            count = 0
            for t in op.targets_copy():
                if t.is_separator():
                    sizes.append(count)
                    count = 0
                elif t.is_relative_detector_id():
                    count += 1
            sizes.append(count)
    return sizes


def test_tasks_pick_the_decoder_and_error_model_for_each_family():
    codes = [sim.Code("surface", (3,)), sim.Code("bicycle", (3, 7))]
    tasks = sim.make_tasks(codes, [1e-3, 2e-3], rounds=2)
    assert len(tasks) == 2 * 2 * 2                                   # codes x bases x p
    for task in tasks:
        m = task.json_metadata
        json.dumps(m)                                                # sinter stores it in the CSV
        assert m["rounds"] == 2 and m["noise"] == "paper uniform depolarizing"
        assert task.decoder == ("pymatching" if m["family"] == "surface" else sim.BPOSD)
        sizes = _component_sizes(task.detector_error_model)
        if m["family"] == "surface":
            assert max(sizes) <= 2                                   # decomposed into graph edges
        else:
            assert max(sizes) > 2                                    # hyperedges kept whole for BP+OSD
        assert task.detector_error_model.num_detectors == task.circuit.num_detectors


def test_rejects_meaningless_noise():
    for p in (0, 1, -0.1):
        with pytest.raises(ValueError):
            sim.make_task(sim.Code("surface", (3,)), "Z", p, rounds=1)


# ---------- normalization and summaries ----------

def test_per_logical_per_round_is_the_papers_normalization():
    # 108 failures in 10,000 shots of an 18-round, 6-logical memory: 0.0108 / (6 * 18) = 1e-4.
    assert sim.per_logical_per_round(0.0108, 6, 18) == pytest.approx(1e-4)
    assert sim.per_logical_per_round(0.0, 1, 9) == 0
    for bad in [(1.5, 1, 1), (0.1, 0, 1), (0.1, 1, 0)]:
        with pytest.raises(ValueError):
            sim.per_logical_per_round(*bad)


def test_summary_from_recorded_counts():
    stats = [fake_stats("bicycle", (3, 7), "Z", 3e-3, 10_000, 108),
             fake_stats("surface", (5,), "Z", 3e-3, 50_000, 0),
             fake_stats("surface", (3,), "X", 3e-3, 20_000, 300)]
    points = sim.summarize(stats)
    assert [q.code for q in points] == ["surface d=3", "surface d=5", "bicycle [[42,6,6]]"]   # surface first
    b = points[2]
    assert b.per_round == pytest.approx(1e-4)
    lo, hi = wilson_interval(108, 10_000)
    assert b.per_round_interval == pytest.approx((lo / 108, hi / 108))
    assert b.atoms_per_logical == 14
    assert points[1].per_round == 0 and points[1].per_round_interval[1] > 0   # zero failures: upper bound only
    text = sim.table(points)
    assert text.count("\n") == 2 + len(points) - 1 and "bicycle [[42,6,6]]" in text and "108 / 10,000" in text


def test_figures_from_recorded_counts(tmp_path):
    stats = []
    for basis in sim.BASES:
        for p, errs in [(2e-3, (40, 5, 0, 12, 1)), (5e-3, (400, 90, 20, 150, 30))]:
            for (family, params), e in zip([("surface", (3,)), ("surface", (5,)), ("surface", (7,)),
                                            ("bicycle", (3, 7)), ("bicycle", (3, 11))], errs):
                stats.append(fake_stats(family, params, basis, p, 100_000, e))
    points = sim.summarize(stats)
    assert sim.plot_curves(points, tmp_path / "curves.png").stat().st_size > 10_000
    assert sim.plot_vs_atoms(points, 2e-3, tmp_path / "atoms.png").stat().st_size > 10_000
    assert sim.plot_vs_atoms(points, 1e-2, tmp_path / "none.png") is None          # nothing sampled there


def test_command_line_summary_and_plot(tmp_path, capsys):
    csv = tmp_path / "results.csv"
    rows = [fake_stats("surface", (3,), b, p, 1000, e) for b in sim.BASES for p, e in [(1e-3, 3), (3e-3, 30)]]
    csv.write_text(sinter.CSV_HEADER + "\n" + "\n".join(s.to_csv_line() for s in rows) + "\n")
    sim.main(["summary", str(csv)])
    assert "surface d=3" in capsys.readouterr().out
    sim.main(["plot", str(csv), "--out", str(tmp_path / "figs")])
    assert {p.name for p in (tmp_path / "figs").iterdir()} == {"curves.png", "error_vs_qubits.png", "summary.md"}
    with pytest.raises(SystemExit):
        sim.main(["run", "--p", "1e-3", "--out", str(tmp_path / "x.csv")])            # no codes chosen


# ---------- end to end (tiny) ----------

def test_collect_decodes_and_resumes(tmp_path):
    """sinter runs both decoders, writes the CSV, and a rerun resumes instead of resampling."""
    bicycle = sim.make_task(sim.Code("bicycle", (3, 7)), "Z", 1e-3, rounds=1)
    repetition = stim.Circuit.generated("repetition_code:memory", distance=3, rounds=2,
                                        after_clifford_depolarization=0.01)
    pymatching = sinter.Task(circuit=repetition, decoder="pymatching", json_metadata={"check": "pymatching"})
    out = tmp_path / "run.csv"
    first = sim.collect([bicycle, pymatching], out, workers=1, max_shots=40, max_errors=None)
    assert sorted(s.decoder for s in first) == sorted([sim.BPOSD, "pymatching"])
    assert all(s.shots >= 40 for s in first)
    assert sum(s.shots for s in sinter.read_stats_from_csv_files(out)) == sum(s.shots for s in first)
    again = sim.collect([bicycle, pymatching], out, workers=1, max_shots=40, max_errors=None)
    assert {s.strong_id: s.shots for s in again} == {s.strong_id: s.shots for s in first}


# ---------- the Tesseract option for the bicycle chain ----------

TESSERACT_CONFIGS = []


class FakeTesseract:
    """Stands in for `tesseract_decoder.tesseract`: predicts observable j = detection event j."""

    class TesseractConfig:
        def __init__(self, dem, **settings):
            TESSERACT_CONFIGS.append(settings)
            self.dem = dem

    class TesseractDecoder:
        def __init__(self, config):
            self.num_observables = config.dem.num_observables

        def decode(self, dets):
            assert dets.dtype == bool
            return list(dets[:self.num_observables]) + [True]      # one extra entry: the wrapper trims it


def test_tesseract_uses_the_validated_settings():
    assert sim.TESSERACT_SETTINGS == {"det_beam": 5, "pqlimit": 200_000}    # docs/udaya/VALIDATION.md
    assert sim.TESSERACT == "tesseract_beam5"
    assert sim.BICYCLE_DECODERS == {"bposd": sim.BPOSD, "tesseract": sim.TESSERACT}


def test_tasks_can_decode_the_bicycle_chain_with_tesseract():
    codes = [sim.Code("surface", (3,)), sim.Code("bicycle", (3, 7))]
    tasks = sim.make_tasks(codes, [1e-3], bases=("Z",), rounds=2, bicycle_decoder=sim.TESSERACT)
    by_family = {task.json_metadata["family"]: task for task in tasks}
    assert by_family["surface"].decoder == "pymatching"                    # surface codes keep PyMatching
    assert by_family["bicycle"].decoder == sim.TESSERACT
    assert max(_component_sizes(by_family["bicycle"].detector_error_model)) > 2   # hyperedges kept whole
    with pytest.raises(ValueError):
        sim.make_task(codes[1], "Z", 1e-3, rounds=1, decoder="mwpf")


def test_tesseract_wrapper_packs_predictions_for_sinter(monkeypatch):
    from qec_star.simulation.tesseract_sinter import TesseractDecoder
    monkeypatch.setitem(sys.modules, "tesseract_decoder", types.SimpleNamespace(tesseract=FakeTesseract))
    # 10 detectors and 10 observables, so both span two bytes when bit-packed.
    dem = stim.DetectorErrorModel("\n".join(f"error(0.1) D{i} L{i}" for i in range(10)))
    compiled = TesseractDecoder(**sim.TESSERACT_SETTINGS).compile_decoder_for_dem(dem=dem)
    assert TESSERACT_CONFIGS[-1] == sim.TESSERACT_SETTINGS
    dets = np.random.default_rng(0).integers(0, 2, (7, 10)).astype(bool)
    out = compiled.decode_shots_bit_packed(
        bit_packed_detection_event_data=np.packbits(dets, axis=1, bitorder="little"))
    assert out.dtype == np.uint8 and out.shape == (7, 2)
    assert np.array_equal(np.unpackbits(out, axis=1, count=10, bitorder="little").astype(bool), dets)


def test_command_line_picks_the_bicycle_decoder(monkeypatch, tmp_path):
    used = []
    monkeypatch.setattr(sim, "collect", lambda tasks, out, **kw: used.append({t.decoder for t in tasks}))
    argv = ["run", "--surface", "3", "--bicycle", "3x7", "--bases", "Z", "--p", "1e-3", "--rounds", "1",
            "--out", str(tmp_path / "x.csv")]
    sim.main(argv)
    sim.main(argv + ["--bicycle-decoder", "tesseract"])
    assert used == [{"pymatching", sim.BPOSD}, {"pymatching", sim.TESSERACT}]


def test_missing_tesseract_stops_before_sampling(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "tesseract_decoder", None)             # as on Windows: not installed
    out = tmp_path / "bicycle.csv"
    with pytest.raises(ImportError, match="pip install tesseract-decoder"):
        sim.main(["run", "--bicycle", "3x7", "--bicycle-decoder", "tesseract", "--bases", "Z",
                  "--p", "1e-3", "--rounds", "1", "--out", str(out)])
    assert not out.exists()


def test_figures_name_the_decoder_actually_used(tmp_path):
    assert sim.legend_label("surface", ["pymatching"]) == "surface code (PyMatching)"
    assert sim.legend_label("bicycle", [sim.TESSERACT]) == "bicycle chain (Tesseract)"
    assert sim.legend_label("bicycle", [sim.BPOSD, sim.TESSERACT, sim.TESSERACT]) == "bicycle chain (BP+OSD, Tesseract)"
    # The same code decoded two ways is two series, each labelled with its decoder.
    stats = [fake_stats("bicycle", (3, 7), "Z", p, 10_000, e, decoder=d)
             for d, errs in [(sim.BPOSD, (30, 90)), (sim.TESSERACT, (20, 60))] for p, e in zip((2e-3, 3e-3), errs)]
    points = sim.summarize(stats)
    assert {sim._point_label(q, points) for q in points} == {"[[42,6,6]] (BP+OSD)", "[[42,6,6]] (Tesseract)"}
    assert sim.plot_curves(points, tmp_path / "curves.png").stat().st_size > 10_000
    assert sim.plot_vs_atoms(points, 2e-3, tmp_path / "atoms.png").stat().st_size > 10_000


def test_tesseract_wrapper_matches_the_validated_predictor():
    """Needs tesseract-decoder: the sinter wrapper agrees shot for shot with hardware.experiments.predictor."""
    pytest.importorskip("tesseract_decoder")
    from qec_star.hardware.experiments import DECODERS, predictor
    from qec_star.simulation.tesseract_sinter import TesseractDecoder
    task = sim.make_task(sim.Code("bicycle", (3, 7)), "Z", 3e-3, rounds=2, decoder=sim.TESSERACT)
    dets = task.circuit.compile_detector_sampler(seed=4).sample(30)
    compiled = TesseractDecoder(**sim.TESSERACT_SETTINGS).compile_decoder_for_dem(dem=task.detector_error_model)
    out = compiled.decode_shots_bit_packed(
        bit_packed_detection_event_data=np.packbits(dets, axis=1, bitorder="little"))
    got = np.unpackbits(out, axis=1, count=task.circuit.num_observables, bitorder="little")
    predict = predictor(task.circuit, DECODERS["tesseract"])
    assert np.array_equal(got, np.array([predict(d) for d in dets]))


def test_collect_runs_tesseract_end_to_end(tmp_path):
    """Needs tesseract-decoder: sinter samples, decodes in a worker process and records the decoder."""
    pytest.importorskip("tesseract_decoder")
    task = sim.make_task(sim.Code("bicycle", (3, 7)), "Z", 1e-3, rounds=1, decoder=sim.TESSERACT)
    stats = sim.collect([task], tmp_path / "t.csv", workers=1, max_shots=20, max_errors=None)
    assert [s.decoder for s in stats] == [sim.TESSERACT] and stats[0].shots >= 20


# ---------- proposal item 2b (slow: samples real data) ----------

@pytest.mark.slow
def test_logical_error_falls_with_surface_distance(tmp_path):
    """Below threshold (p = 3e-3), d = 3 > d = 5 > d = 7 per logical qubit per round, with separated intervals."""
    tasks = sim.make_tasks([sim.Code("surface", (d,)) for d in (3, 5, 7)], [3e-3], bases=("Z",))
    points = sim.summarize(sim.collect(tasks, tmp_path / "s.csv", workers=4, max_shots=400_000, max_errors=200))
    bounds = {q.distance: q.per_round_interval for q in points}
    assert bounds[3][0] > bounds[5][1] and bounds[5][0] > bounds[7][1]
