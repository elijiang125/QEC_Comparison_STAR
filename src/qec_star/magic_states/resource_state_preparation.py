# The purpose of this file is to replicate Figure 11 from Appendix C where the following occurs:
# 1. All n = 2 lm data qubits apply a Hadamard -> |+>
# 2. Syndrome extraction for Z "used only for a classical Pauli-X correction"
#        The X gates are the ontrol, so the Z syndrome is reset to 0 before rotating
#        work more on that
# 3. TMR: m-logical qubit Z string of each rotated logical is split into M groups from c_1 to c_M, and each group gets exp(-i * theta* * Z_c / 2), where theta* is calculated using that C4 equation
# 4. Syndrome extraction X & Z
#    IF s_xz = 0 -> throw it away
#    ELSE -> keep it

# NOTE ON SIMULATING
# IF theta = 0 -> circuit is clifford so simply have Stim sample it
# IF theta != 0 -> circiuit is NON-clifford, so we'll use Clifft (from the paper's recommendation)
#    Paper: arXiv:2604.27058, read it later though
#    TLDR Clifft simulates non-Clifford gates w/o approximating quantum states, and they're compatible with Stim circuits
#    I'm not sure why Stim is like this, but apparently their stabilizer can parallelize a bunch of qubits and then suddenly DIE when a T gate is added
#    so we'll use Clifft to apply the angle exp(-i * theta* * Z_c / 2) in TMR

# NOTE ON THE NOISE
# it looks like we already have the p value on resets, gates, and measurement flips as DEPOLARIZE in decorate_stim_memory
# IF idle is off -> 32 lm noise locations
# Also just realiezd that the star.py file I built is assuming it's noiseless, so please test the tmr cascade to have a value of 13

# What's left is then the teleportation estimator, and the MLE decoder
# we need that to read the prepared state's infidelity


from ..qec_codes.circuits import TABLE_II, _Recorder, layer_pairs, syndrome_round
from ..qec_codes.codes import bicycle_chain_matrix, row_slice_logicals
from ..gf2 import inverse, rref
from ..hardware.models import NoiseProfile, nonnegative, probability
from ..hardware.noise import decorate_stim_memory, noise_census
from ..qec_codes.layout import Layout
from .star import bicycle_model
from collections import Counter
import clifft
import math
import numpy as np
import re
import stim

# inputs

def _block(l: int, m: int) -> Layout:
    # _block: Integer + Integer -> Layout
    # given l and m values return the Layout data structure

    if type(l) is not int or type(m) is not int or l < 1 or m < 1:
        raise ValueError("l and m must be positive integers")
    return Layout(l, m)

def _logicals(l: int, logicals: list) -> tuple:
    # _logicals: Integer + List of Integers -> Tuple of Integers
    # given l and a list of logical indices, return the corresponding logical qubit indices

    out = tuple(logicals)
    if any(type(j) is not int or not 0 <= j < 2 * l for j in out) or len(set(out)) != len(out):
        raise ValueError(f"logicals must be distinct integers from 0 to {2 * l - 1}")
    return out

# copied & pasted from star.py, will reference them using import but need them as reference for now
def theta_star(theta: float, M: int) -> float:
        # Let theta be a float representing the logical rotation gate, from 10^-3 to 10^1 radians for Trotter steps

        # theta_star: Float + Integer -> Float
        # returns physical angle per group
        # Ref: |tan(θ/2)| = tan(θ*/2)^M from Eq 12 Appendix C.1
        nonnegative(theta, "theta")
        if type(M) is not int or M < 1:
            raise ValueError("M must be a positive integer")
        return 2 * math.atan(math.tan(theta / 2) ** (1 / M))

def tmr_groups(l: int, m: int, logical: int, M: int) -> list:
    # tmr_groups: Integer + Integer + Integer + Integer -> List of [List of [Integers]]
    # Split the logical 'logical''s m-qubit Z string into M groups of neighboring qubits
    # use codes.row_slice_logicals for L_0 ... L_{l-1}, then R_0 ...R_{l-1}
        
    # EXAMPLE: For m = 7 & M = 3 -> [3, 2, 2]
    
    _block(l, m)
    (logical,) = _logicals(l, (logical,))
    if type(M) is not int or not 1 <= M <= m:
        raise ValueError(f"M must be an integer from 1 to m = {m}")
    support = [int(q) for q in row_slice_logicals(l, m)[logical].nonzero()[0]]
    sizes = [m // M + (1 if g < m % M else 0) for g in range(M)]
    groups, start = [], 0
    for size in sizes:
        groups.append(support[start:start + size])
        start += size
    return groups

# Z syndrome extraction round
def syndrome_extraction_z(circuit: stim.Circuit, layout: Layout, recorder: _Recorder) -> list:
     # syndrome_extraction_z: stim.Circuit + Layout + Recorder -> List of [Integers]
     # Append a syndrome extraction Pauli-Z round
     # this will use Table II's 8 CNOT layers on the Z half
     # the lsit of integers are measurement indices, one per Z check

    zs = [layout.z_anc(i, j) for i, j in layout.cells()]
    first_z = 3 * layout.n_half
    circuit.append("R", zs)
    circuit.append("TICK")
    for t in range(len(TABLE_II)):
        pairs = [pair for pair in layer_pairs(layout, t) if pair[1] >= first_z]   # data -> Z-ancilla
        circuit.append("CX", [q for pair in pairs for q in pair])
        circuit.append("TICK")
    circuit.append("M", zs)
    return recorder.measure(len(zs))

# conditioned on the correction of Pauli-X
def x_correction(l: int, m: int) -> dict:
    # x_correction: Integer + Integer -> Dictionary of [Integers, List of [Integers]]
    # X correction specifically for the SE_Z round
    # aka given a data qubit -> we check any indices to XOR?

    # so how X correction works is the following:
    # 1. so let's say we have |++> = 1/2(|00> + |01> + |10> + |11>)
    #    When we measure a Z check, we check whether the two bits are equal or not
    #    half of the time it's 1/sqrt(2)(|00> + |11>), so they're equal -> +1
    #    half of the time it's 1/sqrt(2)(|01> + |10>), so they're not equal -> -1
    # 2. IF -1 -> we apply X. This is our Pauli X correction

    H = bicycle_chain_matrix(l, m)
    _, rows = rref(H.T) 
    # cols H^T = independent checks
    HB = H[rows]
    _, cols = rref(HB)                     
    # get r columns where H_B is invertible
    D = np.zeros((H.shape[1], len(rows)), dtype=np.uint8)
    D[cols] = inverse(HB[:, cols])
    return {q: [rows[b] for b in np.nonzero(D[q])[0]] for q in range(H.shape[1]) if D[q].any()}

def _noise(circuit: stim.Circuit, p: float, idle: float, layout: Layout) -> stim.Circuit:
    # _noise: stim.Circuit + float + float + Layout -> stim.Circuit
    # update the Stim circuit to include noise , idle value and the current circuit
    if not p and not idle:
        return circuit
    profile = NoiseProfile(prep=p, one_qubit=p, two_qubit=p, measurement=p, idle=idle,
                           label="Figure 11 preparation state")
    return decorate_stim_memory(circuit, profile, active_qubits=range(layout.num_qubits))

def _plain(circuit: stim.Circuit) -> str:
    # _plain: stim.Circuit -> String
    # Clifft only accepts tags on LEVEL_TRANSITION, so we're returning the Stim circuit string without channel flags
    return re.sub(r"^(\w+)\[[^\]]*\]", r"\1", str(circuit), flags=re.M)

def prep_circuit_text(l: int, m: int, p: float = 0.0, theta: float = 0.0, M: int = 3,
                      logicals=(0,), idle: float = 0.0, readout: bool = False) -> str:
    # prep_circuit_text: Integer + Integer + Float + Float + Integer + Tuple + Float + Boolean -> String
    # Okay so from here we are returning a string representation of the resource state preparation circuit from Figure 11
    # the reason why we need the string version is if theta > 0 -> use Clifft's syntax to input the preparation circuit
    
    # NOTE
    # 1. SE_{XZ} at the end is one per X-check and one per Z-check of the final round
    # 2. readout=True adds a noiseless-intent X measurement of all data qubits + one observable per rotated logical qubit
    #     - its X_L value, which is -1 with probability sin^2(theta/2) for an ideal resource state R_z(+-theta)|+>_L.
    
    layout = _block(l, m)
    probability(p, "p")
    probability(idle, "idle")
    nonnegative(theta, "theta")
    logicals = _logicals(l, logicals)
    rec = _Recorder()

    # We're going to apply Hadamard on ket 0s -> |+> data qubits, 
    # and then do a SE_Z
    first = stim.Circuit()
    for q in range(layout.num_qubits):
        first.append("QUBIT_COORDS", [q], layout.coords(q))
    first.append("RX", list(range(2 * layout.n_half)))
    first.append("TICK")
    z_first = syndrome_extraction_z(first, layout, rec)
    first.append("TICK")

    # AFTER the SE_Z, apply a controlled X correction when the value == -1 (use x_correction)
    middle = [f"CX {' '.join(f'rec[{z_first[k] - rec.count}] {q}' for k in checks)}"
              for q, checks in x_correction(l, m).items()]
    middle.append("TICK")
    # TMR rotations, where we apply one Z_c rotation per group of each rotated logical
    if theta > 0:
        half_turns = theta_star(theta, M) / math.pi
        for j in logicals:
            for group in tmr_groups(l, m, j, M):
                middle.append(f"R_PAULI({half_turns!r}) " + "*".join(f"Z{q}" for q in group))
        middle.append("TICK")

    # SE_{XZ}, then post-selection detectors
    last = stim.Circuit()
    x_last, z_last = syndrome_round(last, layout, rec)
    for k, (i, j) in enumerate(layout.cells()):
        last.append("DETECTOR", [rec.rec(x_last[k])], (i, j, 0))
        last.append("DETECTOR", [rec.rec(z_last[k])], (i, j, 1))
    noisy_last = _noise(last, p, idle, layout)

    if readout:
        data = list(range(2 * layout.n_half))
        noisy_last.append("TICK")
        noisy_last.append("MX", data)
        meas = rec.measure(len(data))
        rows = row_slice_logicals(l, m)
        for a, j in enumerate(logicals):
            noisy_last.append("OBSERVABLE_INCLUDE", [rec.rec(meas[q]) for q in rows[j].nonzero()[0]], a)

    return "\n".join([_plain(_noise(first, p, idle, layout)), *middle, _plain(noisy_last)])


# if THETA = 0 -> use stim circuits
# if THETA != 0 -> simulate with Clifft on stim circuits

def build_prep_circuit(l: int, m: int) -> stim.Circuit:
    # build_prep_circuit: Integer + Integer -> stim.Circuit
    # build noiseless Figure 11 circuit at theta = 0
    return stim.Circuit(prep_circuit_text(l, m))


def noisy_prep_circuit(l: int, m: int, p: float, idle: float = 0.0) -> stim.Circuit:
    # noisy_prep_circuit: Integer + Integer + Float + Float -> stim.Circuit.
    # Figure 11 circuit at theta = 0, but with uniform depolarizing noise p

    return stim.Circuit(prep_circuit_text(l, m, p=p, idle=idle))


def noise_locations(l: int, m: int) -> dict:
    # noise_locations: Integer + Integer -> Dictionary of[String, Integer]. 
    # provides a total of 32lm 
    # Example: noise locations per channel with idle off: [[prep 5lm], [two_qubit 24lm], [measurement 3lm]]
    
    layout = _block(l, m)
    rec = _Recorder()
    c = stim.Circuit()
    c.append("RX", list(range(2 * layout.n_half)))
    c.append("TICK")
    syndrome_extraction_z(c, layout, rec)
    c.append("TICK")
    syndrome_round(c, layout, rec)
    census = noise_census(_noise(c, 1e-3, 0.0, layout))
    return dict(Counter({k: v for k, v in census.items() if v}))


def _shots(shots: int) -> None:
    # SHOTS SHOTS SHO-SHO-SHO SHOTS SHOTS SHOTS
    # _shots: Integer -> None
    # just debugging this because I accidentally set shots as a negative number when testing estimate_p_init
    # omg it's 3 am why am I like this
    if type(shots) is not int or shots < 1:
        raise ValueError("Hey listen! Shots can't be negative sillyhead!")


def estimate_p_init(l: int, m: int, p: float, shots: int = 100_000,
                    seed: int | None = None, idle: float = 0.0) -> float:
    # estimate_p_init: Integer + Integer + Float + Integer -> Float
    # We calculate p_init an compare it with Equation C7 from Appendix C

    _shots(shots)
    sampler = noisy_prep_circuit(l, m, p, idle).compile_detector_sampler(seed=seed)
    return 1.0 - float(sampler.sample(shots).any(axis=1).mean())


# okay how on earth does Clifft work
# from here assume theta > 0
# NOTE to all teammates: clifft is in pyproject.toml as an optional dev tool, you can install it with `pip install clifft`

def _run_clifft(text: str, shots: int, seed: int | None) -> clifft.SampleResult:
    # _run_clift: String + Integer + Integer OR None -> clifft.SampleResult
    # run Clifft to apply non-Clifford gates, compile it into a program, and then do some sampling
    n_det = stim.Circuit(re.sub(r"^R_PAULI.*$", "", text, flags=re.M)).num_detectors
    program = clifft.compile(text, postselection_mask=[1] * n_det)
    return clifft.sample_survivors(program, shots, seed=seed, keep_records=True)


def estimate_acceptance(l: int, m: int, p: float, theta: float, M: int = 3, logicals=(0,),
                        shots: int = 100_000, seed: int | None = None, idle: float = 0.0) -> float:
    # estimate_acceptance: Integer + Integer + Float + Float + Integer + Tuple + Integer -> Float
    # Calculate fraction of shots that are kept when rotationg the logical qubits by theta (with Clifft's simulation)
    # compare it with Equation C6 of Appendix C in tests
    # For noiseless example: when p = 0 -> use p_TMR(theta, M)^N from Equation C5 and N=len(logicals)

    _shots(shots)
    result = _run_clifft(prep_circuit_text(l, m, p, theta, M, logicals, idle), shots, seed)
    return result.passed_shots / result.total_shots


def logical_x_flip_rate(l: int, m: int, theta: float, M: int = 3, logicals=(0,),
                        shots: int = 100_000, seed: int | None = None) -> list:
    # logical_x_flip_rate: Integer + Integer + Float + Integer + Tuple + Integer -> List of [Floats]
    # calculate the rate for how often each rotated logical reads X_L = -1
    # this is for noiseless, so an ideal R_z(+-theta)|+>_L gives sin^2(theta/2) according to Equations C3 & C4

    _shots(shots)
    result = _run_clifft(prep_circuit_text(l, m, 0.0, theta, M, logicals, readout=True), shots, seed)
    obs = np.asarray(result.observables, dtype=bool)
    return [float(x) for x in obs.mean(axis=0)]


# alright so from here, we're building TWO tables:
# 1. Noisy preparation circuit on four sets of bicycle codes where theta = 0
#      - For blocks l * 7 where l = {3, 4, 5, 6}
#      - For EACH block:
#            - prints noise location count 
#            - prints the SIMULATED acceptance value
#            - prints the EXPECTED acceptance value (Equation C7)
#            - prints the ratio from simulated to expected
#            - prints the fitted gamma value (the fraction of faults caught)
# 2. Noiseless preparation circuit on a [[56,8,6]] bicycle code with noise BUT noiseless TMR
#      - p = 10^-3, M = 3, theta = {pi/64, pi/16, pi/8}
#      - prints kept fraction of logical qubits, and compare against Equation C5
#      - prints the logical-flip rate against sin²(theta/2), which checks that the rotation lands on the right angle
#

def _table(p: float = 1e-3, shots: int = 100_000, seed: int = 23) -> str:
    # _table: Float + Integer + Integer -> String
    # uhhh whatever the documentation on top of the method header says yep

    rows = [f"Figure 11 prep at theta = 0 (Stim), p = {p:g}, {shots:,} shots",
            f"{'l x m':>6} {'locations':>9} {'simulated':>9} {'Eq. C7':>7} {'ratio':>6} {'gamma':>6}"]
    for l in (3, 4, 5, 6):
        n = sum(noise_locations(l, 7).values())
        s = estimate_p_init(l, 7, p, shots=shots, seed=seed)
        paper = bicycle_model(l, 7).p_init(p)
        rows.append(f"{f'{l} x 7':>6} {n:>9} {s:>9.4f} {paper:>7.4f} {s / paper:>6.3f} "
                    f"{-math.log(s) / (n * p):>6.3f}")
    model = bicycle_model(4, 7)
    rows += ["", f"[[56,8,6]], M = 3, one logical, noiseless (Clifft), {shots // 4:,} shots",
             f"{'theta/pi':>8} {'kept':>7} {'Eq. C5':>7} {'P(X_L=-1)':>9} {'sin^2':>7}"]
    for frac in (1 / 64, 1 / 16, 1 / 8):
        theta = frac * math.pi
        kept = estimate_acceptance(4, 7, 0.0, theta, 3, shots=shots // 4, seed=seed)
        flip = logical_x_flip_rate(4, 7, theta, 3, shots=shots // 4, seed=seed)[0]
        rows.append(f"{f'1/{round(1 / frac)}':>8} {kept:>7.4f} {model.p_tmr(theta, 3):>7.4f} "
                    f"{flip:>9.4f} {math.sin(theta / 2) ** 2:>7.4f}")
    return "\n".join(rows)


if __name__ == "__main__":
    print(_table())

