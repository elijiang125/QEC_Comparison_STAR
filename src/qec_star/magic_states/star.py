# Fast and Parallel High-Rate STAR Architecture for Megaquop Quantum Simulation 
# https://arxiv.org/html/2606.25011v1

# Transversal architecture for megaquop-scale quantum simulation with neutral atoms
# https://arxiv.org/html/2509.18294v2


# star_resources, star_data_qubits in hardware/resources.py for Eqs 14-15
# surface_block, bicycle_block in hardware/resources for blocks

# 1. Parallel TMR resource-state preparation (Fig 11 of Appendix C in first paper)
# prepare code block in ket + -> roate physical qubits that make up logical Z operator 
# -> measure stabilizers -> keep attempt ONLY IF every check comes back clean
# LET logical Z operator be a String of physical qubits (7/logical for qLDPC code)

# Injection Model DATA STRUCTURE:

# allowed_M is a Tuple to pick EITHER 1 OR 3
#   M = 1 IF angle theta/pi \geq 1/4
#   M = 3 otherwise (for smaller angles)
# represents partition count where the operators are split into M groups
# each apply one multi-qubit Z-rotation of angle \theta to each group
# Ref: Eq 18 of first paper in Appendix C

# C is an Dictionary of Floats based on Index
# they're constants that are theoretically proven to fit in simulations when preparing a state
# Ref: Table 17 of first paper in Appendix C

# n_loc is an Integer
# # of places a fault can happen in one attempt
# Ref: C.3.3 on Code Dimensions where N_{loc}(lm) = 32lm + 13

# gamma is a Float
# percentage of all faults that trip a check and get the attempt thrown away
# basically 93% of errors are caught, and the other 7% faults pass through
# Ref: Below Table 17 in Appendix C, it's defaulted to 0.93

# se_cycles_per_attempt is an Integer
# # of syndrome-extraction rounds one attempt takes
# so it's 2 for bicycle: Z round to enter code space -> full round to select
# 3 for surface
# Ref: Figure 19 of first paper "...due to its three post-selection cycles per attempt, copmared with two for the bicycle chain"
# Ref 2: Section III.1 of first paper where "each TMR attempt requires only two syndrome extraction rounds..."

import math
from ..hardware.models import nonnegative, probability
from dataclasses import dataclass, field

# the C(M) table: 
BICYCLE_C = {1: 0.47, 2: 0.50, 3: 0.68, 4: 1.66, 5: 2.95, 6: 5.28, 7: 6.79}
GAMMA = 0.93
SURFACE_C3 = 0.79 # from C.4
SURFACE_GAMMA = 5.0 # from C.4, surface code only
SURFACE_CYCLES = 3 # one Z-only round before the rotation, two full rounds after (C.4)
PAPER_ALLOWED_M = (1,3)

def n_loc_bicycle(l: int, m: int) -> int:
    # calculates 32lm + 13
    if type(l) is not int or type(m) is not int or l < 1 or m < 1:
        raise ValueError("l and m must be positive integers")
    return 32 * l * m + 13

def absolute_angle(theta: float) -> None:
    nonnegative(theta, "theta")

def error_rate(p: float) -> None:
    probability(p, "p")
    if p == 1:
        raise ValueError("p must be less than 1")

@dataclass(frozen=True)
class InjectionModel:
    # rotate each chosen logical qubit by theta_j, split into M groups of angle theta*/logical qubit
    name: str 
    C: dict[int, float]
    n_loc: int | None
    gamma: float
    se_cycles_per_attempt: int
    k: int
    allowed_M:tuple = (1,3)
    def __post_init__(self): # use @dataclass
        # gamma is a fraction (0.93) for the bicycle chain, but Appendix C.4 fits gamma = 5.0
        # for the surface code with N_loc = 3 d^2, so it only has to be nonnegative
        nonnegative(self.gamma, "gamma")
        if self.n_loc is not None and (type(self.n_loc) is not int or self.n_loc < 1):
            raise ValueError("n_loc must be a positive integer or None")
        if type(self.k) is not int or self.k < 1:
            raise ValueError("k must be a positive integer")
        missing = [M for M in self.allowed_M if M not in self.C]
        if missing:
            raise ValueError(f"no C(M) for allowed M = {missing}")

    def partition(self, M: int) -> None:
        if M not in self.allowed_M:
            raise ValueError(f"M must be one of {self.allowed_M}, got {M!r}")

    def locations(self) -> int:
        if self.n_loc is None:
            raise ValueError(f"{self.name}: n_loc is unknown, so the acceptance cannot be computed "
                             "(the paper gives no N_loc for this architecture)")
        return self.n_loc


    
    def theta_star(self, theta: float, M: int) -> float:
        # Let theta be a float representing the logical rotation gate, from 10^-3 to 10^1 radians for Trotter steps

        # theta_star: Float + Integer -> Float
        # returns physical angle per group
        # Ref: |tan(θ/2)| = tan(θ*/2)^M from Eq 12 Appendix C.1
        absolute_angle(theta)
        self.partition(M)
        return 2 * math.atan(math.tan(theta / 2) ** (1 / M))

    def p_tmr(self, theta: float, M: int) -> float:
        # p_tmr: Float + Integer -> Float
        # calculates the probability of a successful TMR acceptance
        # Ref: [sin^{2/M}(θ/2) + cos^{2/M}(θ/2)]^{-M} from Eq. 13 in Appendix C.1
        absolute_angle(theta)
        self.partition(M)
        s, c = math.sin(theta / 2), math.cos(theta / 2)
        return (s ** (2 / M) + c ** (2 / M)) ** (-M)

    def infidelity(self, theta: float, M: int, p: float, f: float = 0.0) -> float:
        # Let p be a float, the physical error rate (10^-3) in paper
        # let f be a float, the fraction of physical errors that are "atom loss"; default to 0 as baseline, 0.7 is the optimal value

        # infidelity: Float + Integer + Float + Float -> Float
        # calculates the "magic state error" \epsilon per logical qubit
        # Ref: \epsilon = C(M) * p *(1-f) * θ^{2(1-1/M)} from Eq. 16 under "Closed-form factorization"

        absolute_angle(theta)
        self.partition(M)
        error_rate(p)
        probability(f, "f")
        return self.C[M] * p * (1 - f) * theta ** (2 * (1 - 1 / M))
    
    def p_init(self, p: float, f: float = 0.0) -> float:

        # p_init: Float + Float -> Float
        # calculates probability of block preparation surviving
        # Ref: exp(-\gamma * n_loc * (1-f) * p) on second paragraph of C.3.4

        error_rate(p)
        probability(f, "f")
        return math.exp(-self.gamma * self.locations() * (1 - f) * p)

    def p_loss(self, p: float, f: float = 0.0) -> float:

        # p_loss: Float + Float -> Float
        # calculates the probability of detecting a loss
        # Ref: exp(-f * n_loc * p) on second paragraph of C.3.4

        error_rate(p)
        probability(f, "f")
        return math.exp(-f * self.locations() * p)
    def acceptance(self, theta: float, M: int, N: int, p: float, f: float = 0.0) -> float:
        # Let N be an Integer, # of block's k logical qubits rotating at once
        # each block adds a p_tmr

        # accepance: Float + Integer + Integer + Float + Float -> Float
        # calculates the probability that one attempt is kept
        # Ref: s_total = p_init * p_tmr^N * p_loss  in Eq. 14 under "Closed-form factorization"  
        
        if type(N) is not int or not 1 <= N <= self.k:
            raise ValueError(f"N must be an integer from 1 to k = {self.k}, got {N!r}")
        return self.p_init(p, f) * self.p_tmr(theta, M) ** N * self.p_loss(p, f)
    
    def best_M(self, theta: float, p: float, f: float = 0.0) -> int:
        # best_M: Float + Float -> Integer
        # returns 1 or 3, depending on which infidelity value is lower
        # Ref: Eq. 18 of C.3.1
         return min(self.allowed_M, key=lambda M: self.infidelity(theta, M, p, f))


def bicycle_model(l: int = 4, m: int = 7) -> InjectionModel:
    # C = {1: 0.47, 2: 0.50, 3: 0.68, ...}, n_loc = 32*l*m + 13
    return InjectionModel(name=f"bicycle [[{2 * l * m},{2 * l},{'6' if m == 7 else '<=' + str(m)}]]",
                          C=dict(BICYCLE_C), gamma=GAMMA, n_loc=n_loc_bicycle(l, m),
                          se_cycles_per_attempt=2, k=2 * l)

def surface_model(n_loc: int | None = None, c1: float | None = None, d: int = 9) -> InjectionModel:
    # C = {3: 0.79} from Fig. 19a, 3 cycles per attempt
    # Appendix C.4: gamma = 5.0 and N_loc = N_cyc * d^2 with N_cyc = 3, so d = 9 gives
    # N_loc = 243 and p_init ~ 0.29 at p = 1e-3. The paper gives no C(1) for the surface code,
    # so M = 1 is only allowed if c1 is passed in. Simulated check: surface_star.py
    if type(d) is not int or d < 3 or d % 2 == 0:
        raise ValueError("d must be an odd integer >= 3")
    C = {3: SURFACE_C3}
    allowed = (3,)
    if c1 is not None:
        nonnegative(c1, "c1")
        C[1] = c1
        allowed = PAPER_ALLOWED_M
    if n_loc is None:
        n_loc = SURFACE_CYCLES * d * d
    return InjectionModel(name=f"surface d={d}", C=C, gamma=SURFACE_GAMMA, n_loc=n_loc,
                          se_cycles_per_attempt=SURFACE_CYCLES, k=1, allowed_M=allowed)

#def main():
    # PHASE 1: Parallel TMR resource-state preparation
    # - H on all ket 0s for n/k qubits
    # - syndrome extraction for Pauli-X correction
    # - TMR (use InjectionModel class, note that it's only one injection attempt)
    # - syndrome extraction for Pauli-X & Pauli-Z
    # - post-selecting: on s_{xz} = 0 (pretend there's an arrow on top)
    #   - so let's say that s_{xz} = 0. IF true -> the attempt is thrown away and repeated on the same angle

    # PHASE 2: 
    
    # okay let's pause on this real quick
