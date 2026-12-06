"""Noise on the two steps the Figure 11 preparation leaves noiseless.

1. The TMR step (add_tmr_noise).

resource_state_preparation.py writes each TMR rotation as one noiseless line,
    R_PAULI(a) Z0*Z1*Z2
because the noise tool (hardware/noise.py) only reads Stim circuits, and Stim
cannot read R_PAULI. This file leaves that code as it is and rewrites each such
line into the standard construction, with depolarizing noise p after every gate:

    q0 ──●──────────────────●──
    q1 ──┼──●────────────●──┼──
    q2 ──⊕──⊕──Rz(a·pi)──⊕──⊕──     CNOT ladder onto the last qubit, one
                                     single-qubit rotation, ladder undone

A group of g qubits costs 2(g - 1) CNOTs + 1 rotation = 2g - 1 noise locations.
For M = 3 on a 7-qubit logical (groups 3, 2, 2) that is 11; for M = 1 it is 13,
the size-independent "TMR cascade ~13" of Appendix C.3c. The paper does not say
how its multi-qubit rotations are built, so this ladder is our choice.

2. The codespace projection (add_projection_noise): the X correction after
SE_Z. The paper counts ~2lm noise locations for it (Appendix C.3c), one per
data qubit, so DEPOLARIZE1(p) is added on every data qubit right after it.
Without it the acceptance comes out 5-8% above Eq. C7; with it, within 0.5%.
"""
import re

from .resource_state_preparation import prep_circuit_text

_ROTATION = re.compile(r"^R_PAULI\(([^)]*)\) (Z\d+(?:\*Z\d+)*)$")


def tmr_gates(qubits: list, half_turns: str, p: float) -> list:
    """The ladder for exp(-i a pi/2 Z...Z) on `qubits`, as circuit lines with noise p after each gate."""
    *rest, last = qubits
    ladder = [f"CX {q} {last}" for q in rest]
    noise2 = [f"DEPOLARIZE2({p!r}) {q} {last}" for q in rest]
    lines = []
    for gate, noise in zip(ladder, noise2):
        lines += [gate, noise] if p else [gate]
    lines.append(f"R_PAULI({half_turns}) Z{last}")
    if p:
        lines.append(f"DEPOLARIZE1({p!r}) {last}")
    for gate, noise in zip(reversed(ladder), reversed(noise2)):
        lines += [gate, noise] if p else [gate]
    return lines


def add_tmr_noise(text: str, p: float) -> str:
    """Replace every multi-qubit R_PAULI line of a circuit text with its noisy ladder."""
    out = []
    for line in text.splitlines():
        match = _ROTATION.match(line)
        if match:
            qubits = [int(z[1:]) for z in match.group(2).split("*")]
            out += tmr_gates(qubits, match.group(1), p)
        else:
            out.append(line)
    return "\n".join(out)


def add_projection_noise(text: str, l: int, m: int, p: float) -> str:
    """Add DEPOLARIZE1(p) on all 2lm data qubits right after the X correction (the codespace projection)."""
    return depolarize_after_correction(text, 2 * l * m, p)


def depolarize_after_correction(text: str, n_data: int, p: float) -> str:
    """Add DEPOLARIZE1(p) on data qubits 0..n_data-1 after the last classically controlled X (CX rec[...])."""
    lines = text.splitlines()
    fix = [i for i, s in enumerate(lines) if s.startswith("CX rec[")]
    if not p or not fix:
        return text
    noise = f"DEPOLARIZE1({p!r}) " + " ".join(str(q) for q in range(n_data))
    return "\n".join(lines[:fix[-1] + 1] + [noise] + lines[fix[-1] + 1:])


def tmr_noise_locations(group_sizes) -> int:
    """Noise locations the ladder adds: 2g - 1 per group of g qubits."""
    return sum(2 * g - 1 for g in group_sizes)


def noisy_tmr_prep_text(l: int, m: int, p: float = 0.0, theta: float = 0.0, M: int = 3,
                        logicals=(0,), idle: float = 0.0, readout: bool = False,
                        projection_noise: bool = False) -> str:
    """Elizabeth's Figure 11 circuit with a noisy TMR step (and, optionally, a noisy projection)."""
    text = add_tmr_noise(prep_circuit_text(l, m, p, theta, M, logicals, idle, readout), p)
    return add_projection_noise(text, l, m, p) if projection_noise else text
