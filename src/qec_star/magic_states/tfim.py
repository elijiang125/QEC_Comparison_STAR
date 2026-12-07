# So this is taken from Appendix D from the Transversal architecture for megaquop-scale quantum simulation with neutral atoms
# https://arxiv.org/html/2509.18294v2

# This is for the TFIM circuit counts for an end-to-end comparison from Figure 5
# It only couunts logical gates, and the code-specific cost that each gate lives in
# magic_states/rus.py is based on per-R_Z error and SE cyces
# hardware/resouruces.py is based on Equations D14 & D15

# 1. So we have our Hamiltonian from Equation 1 of Section 2: J_x = J_y = 0
# H = A + B on an L * L square lattice, where:
# the transverse field is A = -g * sum_v X_v, which is one term per site
# the ising coupuling is B = -J * sum_<u,v> Z_u Z_v, which si one term per nearest-neighbor bond
# the paper uses L = 8, J = g = 1
# Ref Appendix D.2.a: "The Hamiltonian is split as H = A + B with A = -g sum X and B = -J sum ZZ"

# 2. We use units since the paper does it in units of (zJ)-1 where z = 4 is the coordination number
# so T* = 2.0, (zJ)^-1 is T = 0.5 in units of 1/J, and the derivative of t* is about 0.0274, meaning that (zJ)^-1 is dt = 0.00685 / J
# NOTE: everything in this file is in units of 1/J, and the *_zJ fields convert back
# Ref Section 3.B where "T* = 2.0 (zJ)^-1 ... where z = 4 is the lattice coordination number"

# 3. Trotter Step to the second order
# so one step = e^{-iA dt/2} e^{-iB dt} e^{-iA dt/2}
# the two half X layers of neighbouring steps merge into one full X layer,
# so n steps need n ZZ layers and n + 1 X layers (two of them half-angle: the first and the last)
# Ref Appendix D.2.a Equation D3, and Section 2.A for the layer structure

# 4. Trotter error bound (Equation D3)
# E2(dt, n) = n * [ dt^3/12 * 4 * delta^2 * N_s * |g| * J^2  +  dt^3/24 * 16 * N_b * g^2 * |J| ]
#   delta = 4 is the lattice degree, N_s = L^2 sites, N_b = 2 L^2 bonds
# dt* is the LARGEST dt with E2(dt, ceil(T/dt)) <= eps_trot, found by bisection
# Ref Equation D1 for the bisection, Equation D3 for the bound, Section 3.B for eps_trot = 0.01

# NOTE on 73 vs 74 steps:
# with Equation D3 exactly as printed, 73 steps of dt = T/73 give E2 = 0.010008, which is 0.08% OVER 0.01
# so a strict bisection lands on 74 steps (dt* = 0.02727 (zJ)^-1), while the paper quotes
# 73 steps and dt* = 0.0274 (zJ)^-1 = T*/73
# rtol loosens the budget to eps_trot * (1 + rtol); PAPER_RTOL = 1e-3 reproduces the paper's point
# default is strict (rtol = 0), paper_counts() uses PAPER_RTOL
# the circuit itself always runs steps of dt_step = T / steps so the total time is exactly T

# 5. Gate content of one step (Section 2.A, Equation 3, Figure 2)
# ZZ rotation on bond (A, B):  e^{-i theta/2 Z_A Z_B} = CNOT_AB [I_A x R_Z_B(theta)] CNOT_AB
#   -> 1 R_Z + 2 CNOT per bond
# X rotation on site v:        R_X(theta) = H R_Z(theta) H
#   -> 1 R_Z + 2 H per site
# so every R_Z comes with exactly 2 logical Cliffords, which is the paper's
# "roughly ... two [transversal Cliffords per rotation] for the TFIM" (Section 3.B)
# the cyclic shifts that turn inter-plaquette bonds into intra-plaquette ones are code
# automorphisms (free relabelling / AOD moves), so they are counted separately, not in n_cliff

# 6. Rotation angles (R_Z(theta) = e^{-i theta Z / 2})
# e^{-i (-J) dt Z Z}  ->  theta_ZZ = 2 J dt            (sign is a free Pauli frame flip)
# e^{-i (-g) dt X}    ->  theta_X  = 2 g dt  for a merged full layer
#                         theta_X  = g dt    for the first and the last half layer
# at the paper's point every angle is ~1.4e-2 rad, the "Trotter regime" band of Figure 4b / Figure 19b

# 7. Targets this file must hit (Section 3.B and the Figure 5 legend)
#   dt* = 0.0274 (zJ)^-1, 73 Trotter steps, ~1.4 x 10^4 R_Z, n_logical = 64


import math
from dataclasses import dataclass
from ..hardware.models import nonnegative, probability

# the paper's operating point:
PAPER_L = 8
PAPER_J = 1.0
PAPER_G = 1.0
PAPER_T_ZJ = 2.0 # T* in units of (zJ)^-1, Sec III.B
PAPER_EPS_TROT = 0.01 # Sec III.B
PAPER_RTOL = 1e-3 # budget slack that reproduces the paper's 73 steps, see NOTE above
Z = 4 # coordination number of the square lattice, also the degree delta in Eq D3


def lattice_size(L: int) -> None:
    # L must be an even integer >= 2 so the lattice splits into four L/2 x L/2 sublattices
    # Ref: Sec II "where L is even", Sec II.A plaquettization
    if type(L) is not int or L < 2 or L % 2:
        raise ValueError("L must be an even integer >= 2")

def positive(value: float, name: str) -> None:
    nonnegative(value, name)
    if value == 0:
        raise ValueError(f"{name} must be positive")

def n_sites(L: int) -> int:
    # n_sites: Integer -> Integer
    # N_s = L^2, one logical qubit per spin
    lattice_size(L)
    return L * L

def n_bonds(L: int) -> int:
    # n_bonds: Integer -> Integer
    # N_b = 2 L^2 nearest-neighbour bonds on the periodic square lattice (each site has 4, each bond 2 ends)
    lattice_size(L)
    return 2 * L * L

def n_steps(T: float, dt: float) -> int:
    # n_steps: Float + Float -> Integer
    # number of Trotter steps, ceil(T / dt)
    # Ref: App D.2 "n_steps = ceil(T/dt)"
    positive(T, "T")
    positive(dt, "dt")
    return math.ceil(T / dt - 1e-12) # the tolerance keeps T/dt = 73.0000000001 from becoming 74

def trotter_error_2nd(dt: float, steps: int, L: int = PAPER_L, J: float = PAPER_J,
                      g: float = PAPER_G) -> float:
    # trotter_error_2nd: Float + Integer (+ Integer + Float + Float) -> Float
    # Childs-Su second-order bound for the TFIM, dt in units of 1/J
    # Ref: Eq D3, App D.2.a
    positive(dt, "dt")
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive integer")
    Ns, Nb = n_sites(L), n_bonds(L)
    per_step = (dt ** 3 / 12 * 4 * Z ** 2 * Ns * abs(g) * J ** 2
                + dt ** 3 / 24 * 16 * Nb * g ** 2 * abs(J))
    return steps * per_step

def trotter_error_1st(dt: float, steps: int, L: int = PAPER_L, J: float = PAPER_J,
                      g: float = PAPER_G) -> float:
    # trotter_error_1st: Float + Integer (+ Integer + Float + Float) -> Float
    # first-order (Lie-Trotter) bound, only here for comparison with Eq D3
    # Ref: Eq D2
    positive(dt, "dt")
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive integer")
    return steps * dt ** 2 / 2 * 4 * n_bonds(L) * abs(g) * abs(J)

def largest_dt(T: float, eps_trot: float, L: int = PAPER_L, J: float = PAPER_J,
               g: float = PAPER_G, rtol: float = 0.0) -> float:
    # largest_dt: Float + Float (+ ...) -> Float
    # returns dt* in units of 1/J: the largest step with E2(dt, ceil(T/dt)) <= eps_trot
    # Ref: Eq D1 "we choose the largest Trotter step size dt* ... via bisection"

    # E2(dt, n) = n * c * dt^3 (Eq D3), so the allowed set of dt is NOT one interval:
    # the ceil makes n jump, and each n has its own window. Bisecting dt directly can land
    # in the wrong window, so bisect on n instead (E2(T/n, n) = c T^3 / n^2 falls with n):
    #   1. n* = smallest n with E2(T/n, n) <= budget
    #   2. dt* = the largest dt that still gives ceil(T/dt) = n* and E2(dt, n*) <= budget
    positive(T, "T")
    probability(eps_trot, "eps_trot")
    positive(eps_trot, "eps_trot")
    nonnegative(rtol, "rtol")
    budget = eps_trot * (1 + rtol)
    c = trotter_error_2nd(1.0, 1, L, J, g) # per-step coefficient, E2 = n * c * dt^3
    if c == 0: # g = 0: no Trotter error, one step covers T
        return T
    def ok(n: int) -> bool:
        return trotter_error_2nd(T / n, n, L, J, g) <= budget
    lo, hi = 0, 1 # ok(hi) is True, ok(lo) is treated as False
    while not ok(hi):
        lo, hi = hi, hi * 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    n = hi
    dt_budget = (budget / (n * c)) ** (1 / 3)
    dt_ceil = T / (n - 1) if n > 1 else T # beyond this ceil(T/dt) drops to n - 1
    return min(dt_budget, dt_ceil) * (1 - 1e-12) # shave a hair off so rounding never breaks the budget


@dataclass(frozen=True)
class TFIMCounts:
    # Logical circuit for one TFIM run, everything 2e and 2f need

    # L, J, g, T, eps_trot are the inputs (T in units of 1/J)
    # dt is dt* in units of 1/J (bisection result), dt_zJ and T_zJ are the paper's (zJ)^-1 units
    # steps is the number of Trotter steps, ceil(T / dt*)
    # dt_step = T / steps is the step the circuit actually runs (<= dt*), angles use it
    # trotter_error is E2(dt_step, steps), <= eps_trot * (1 + rtol)

    # n_logical is an Integer: logical qubits, one per spin (L^2)
    # n_rz is an Integer: M_R in Eq D11-D13, the number of non-Clifford R_Z rotations
    #   = steps * N_b (ZZ)  +  (steps + 1) * N_s (X, after merging half layers)
    # n_cnot, n_h are Integers: logical CNOTs (2 per ZZ rotation) and Hadamards (2 per X rotation)
    # n_cliff is an Integer: n_cnot + n_h, the n_Cliff of Eq D11-D12

    # angles is a Dictionary from angle (rad) to how many R_Z use it
    # rz_layers is an Integer: parallel R_Z layers (4 ZZ sub-layers + 1 X layer per step, +1 X layer)
    # cnot_layers, h_layers are Integers: global transversal layers (2 per ZZ sub-layer, 2 per X layer)
    # zz_sublayers is an Integer: perfect matchings the bonds split into (4 on the square lattice)
    # shift_layers is an Integer: cyclic-shift automorphism layers, free, NOT in n_cliff
    L: int
    J: float
    g: float
    T: float
    eps_trot: float
    dt: float
    steps: int
    dt_step: float
    trotter_error: float
    n_logical: int
    n_rz: int
    n_cnot: int
    n_h: int
    angles: dict
    rz_layers: int
    zz_sublayers: int
    cnot_layers: int
    h_layers: int
    shift_layers: int

    @property
    def n_cliff(self) -> int:
        return self.n_cnot + self.n_h

    @property
    def dt_zJ(self) -> float:
        return self.dt * Z * abs(self.J)

    @property
    def dt_step_zJ(self) -> float:
        return self.dt_step * Z * abs(self.J)

    @property
    def T_zJ(self) -> float:
        return self.T * Z * abs(self.J)

    def cliffords_per_rotation(self) -> float:
        return self.n_cliff / self.n_rz

    def mean_angle(self) -> float:
        return sum(theta * count for theta, count in self.angles.items()) / self.n_rz


def tfim_counts(L: int = PAPER_L, J: float = PAPER_J, g: float = PAPER_G,
                T_zJ: float = PAPER_T_ZJ, eps_trot: float = PAPER_EPS_TROT,
                shifts_per_step: int = 2, rtol: float = 0.0) -> TFIMCounts:
    # tfim_counts: (Integer + Float + Float + Float + Float + Integer) -> TFIMCounts
    # builds the counts at the largest dt allowed by eps_trot
    # T_zJ is in the paper's units (zJ)^-1, so the default 2.0 is the paper's T*

    # shifts_per_step is how many cyclic-shift layers one step needs to bring the
    # inter-plaquette bonds onto intra-plaquette pairs: 2 (one per lattice direction)
    # Ref: Sec II.A "inter-plaquette ZZ rotations can be converted into intra-plaquette
    # rotations via cyclic shifts in two directions". The paper doesn't count these,
    # since automorphisms are free relabellings, so they never enter n_cliff
    lattice_size(L)
    positive(abs(J), "|J|")
    nonnegative(abs(g), "|g|")
    positive(T_zJ, "T_zJ")
    if type(shifts_per_step) is not int or shifts_per_step < 0:
        raise ValueError("shifts_per_step must be a nonnegative integer")

    T = T_zJ / (Z * abs(J))
    dt = largest_dt(T, eps_trot, L, J, g, rtol)
    steps = n_steps(T, dt)
    dt_step = T / steps
    Ns, Nb = n_sites(L), n_bonds(L)

    n_zz = steps * Nb # one R_Z per bond per step
    n_x = (steps + 1) * Ns # steps - 1 merged full layers + 2 half layers
    zz_sub = Nb // (Ns // 2) # bonds / bonds-per-matching = 4
    theta_zz = 2 * abs(J) * dt_step
    theta_x_full = 2 * abs(g) * dt_step
    theta_x_half = abs(g) * dt_step

    angles: dict = {}
    for theta, count in ((theta_zz, n_zz), (theta_x_full, (steps - 1) * Ns),
                         (theta_x_half, 2 * Ns)):
        if count:
            angles[theta] = angles.get(theta, 0) + count

    return TFIMCounts(L=L, J=J, g=g, T=T, eps_trot=eps_trot, dt=dt, steps=steps,
                      dt_step=dt_step, trotter_error=trotter_error_2nd(dt_step, steps, L, J, g),
                      n_logical=Ns, n_rz=n_zz + n_x, n_cnot=2 * n_zz, n_h=2 * n_x,
                      angles=angles, rz_layers=zz_sub * steps + (steps + 1),
                      zz_sublayers=zz_sub, cnot_layers=2 * zz_sub * steps, h_layers=2 * (steps + 1),
                      shift_layers=shifts_per_step * steps)


def paper_counts() -> TFIMCounts:
    # paper_counts: () -> TFIMCounts
    # the paper's 8x8 TFIM point: T* = 2.0 (zJ)^-1, eps_trot = 0.01, with PAPER_RTOL so it lands on 73 steps
    # Ref: Sec III.B, Fig 5 legend
    return tfim_counts(rtol=PAPER_RTOL)


def summary(counts: TFIMCounts) -> str:
    # summary: TFIMCounts -> String
    # one Markdown table with the numbers the paper quotes next to ours
    c = counts
    rows = [("dt* ((zJ)^-1)", f"{c.dt_zJ:.5f}", "0.0274"),
            ("Trotter steps", f"{c.steps}", "73"),
            ("dt per step = T/steps ((zJ)^-1)", f"{c.dt_step_zJ:.5f}", "-"),
            ("E2(T/steps, steps)", f"{c.trotter_error:.6f}", "<= 0.01"),
            ("n_logical", f"{c.n_logical}", "64"),
            ("R_Z count M_R", f"{c.n_rz:,}", "~1.4 x 10^4"),
            ("Clifford count n_Cliff", f"{c.n_cliff:,} ({c.n_cnot:,} CNOT + {c.n_h:,} H)", "-"),
            ("Cliffords per R_Z", f"{c.cliffords_per_rotation():.2f}", "~2"),
            ("R_Z angles (rad)", ", ".join(f"{t:.5f} x {n:,}" for t, n in sorted(c.angles.items())), "Trotter band ~1e-2"),
            ("parallel layers (R_Z / CNOT / H / shift)",
             f"{c.rz_layers} / {c.cnot_layers} / {c.h_layers} / {c.shift_layers}", "-")]
    out = ["| quantity | ours | paper |", "|---|---|---|"]
    out += [f"| {a} | {b} | {p} |" for a, b, p in rows]
    return "\n".join(out)


if __name__ == "__main__":
    print("Strict budget (rtol = 0):")
    print(summary(tfim_counts()))
    print()
    print(f"Paper's point (rtol = {PAPER_RTOL}):")
    print(summary(paper_counts()))