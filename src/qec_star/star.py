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

class InjectionModel:
    name: str #??
    allowed_M:tuple = (1,3)
    C: dict[int, float]
    n_loc: int
    gamma: float
    se_cycles_per_attempt: int

    def theta_star(self, theta, M):
        # Let theta be a float representing the logical rotation gate, from 10^-3 to 10^1 radians for Trotter steps

        # theta_star: Float + Integer -> Float
        # returns physical angle per group
        # Ref: |tan(θ/2)| = tan(θ*/2)^M from Eq 12 Appendix C.1

    def p_tmr(self, theta, M):
        # p_tmr: Float + Integer -> Float
        # calculates the probability of a successful TMR acceptance
        # Ref: [sin^(2/M)(θ/2) + cos^(2/M)(θ/2)]^(-M) from Eq. 13 in Appendix C.1

    def infidelity(self, theta, M, p, f=0.0):
        # Let p be a float, the physical error rate (10^-3) in paper
        # let f be a float, the fraction of physical errors that are "atom loss"; default to 0 as baseline, 0.7 is the optimal value

        # infidelity: Float + Integer + Float + Float -> Float
        # calculates the "magic state error" \epsilon per logical qubit
        # Ref: C(M) * p *(1-f) * θ^(2(1-1/M)) from Eq. 16
    def p_init(self, p, f=0.0):
        # exp(-γ · n_loc · (1-f) · p)                 (C7)
    def p_loss(self, p, f=0.0):
        # exp(-f · n_loc · p)                         (C7)
    def acceptance(self, theta, M, N, p, f=0.0):
        # p_init · p_tmr^N · p_loss                   (C6)
    def best_M(self, theta, p, f=0.0):
        # the M in allowed_M with the lowest infidelity (C10)

def bicycle_model(l=4, m=7) -> InjectionModel
    # C = {1: 0.47, 2: 0.50, 3: 0.68, ...}, n_loc = 32*l*m + 13

def surface_model() -> InjectionModel
    # C = {3: 0.79} from Fig. 19a, 3 cycles per attempt