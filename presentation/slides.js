// Six consecutive slides per speaker. Each scene selects its own page composition.
const references = {
  paper:["R. Ismail et al. (2026). Fast and Parallel High-Rate STAR Architecture for Megaquop Quantum Simulation.","https://arxiv.org/html/2606.25011v1"],
  tfim:["Ising model and logical gate counts","../src/qec_star/magic_states/tfim.py"],
  code:["Bicycle-chain construction and row logicals","../notes/02-bicycle-chain-findings.md"],
  resources:["Atom, cycle and fault accounting","../docs/udaya/RESULTS.md"],
  circuit:["Rotated surface-code syndrome circuit","../src/qec_star/qec_codes/surface.py"],
  prep:["Noisy resource-state preparation","../src/qec_star/magic_states/resource_state_preparation.py"],
  accept:["Preparation acceptance and parallel yield","../docs/magic_states/figures/surface_comparison.md"],
  model:["Analytical state-injection model","../src/qec_star/magic_states/star.py"],
  estimate:["Teleportation fidelity estimator","../src/qec_star/magic_states/fidelity_estimator.py"],
  decode:["Matched-shot readout decoder comparison","../docs/magic_states/figures/decoder_comparison.md"],
  rus:["Repeat-until-success gate estimates","../docs/magic_states/figures/rus_summary.md"],
  memory:["Surface memory sweep and intervals","../docs/sim/summary.md"],
  pilot:["Fixed-shot bicycle memory pilot","../results/udaya/validation_tesseract.jsonl"],
  cross:["Independent memory cross-check","../results/adrian/README.md"],
  pipeline:["Sinter memory experiment and stopping rule","../src/qec_star/simulation/simulate.py"],
  factories:["Factory-count and runtime model","../src/qec_star/magic_states/end_to_end.py"],
  budget:["Ising circuit error budget","../src/qec_star/magic_states/error_budget.py"],
  style:["Dan Hollick. Making Software. Visual and motion reference.","https://www.makingsoftware.com/"]
};
const slides = [];
function chapter(speaker, section, entries) {
  for (const [layout,title,lead,scene,caption,notes,source] of entries)
    slides.push({speaker,section,layout,title,lead,scene,caption,notes,source:references[source]});
}
chapter("Harman","The workload",[
 ["cover","Building STAR","How many physical atoms does it take to rotate <mark>one logical spin</mark>?","stack","A spin simulation, an error-correcting code and the atoms beneath it.",
  "STAR stands for Space-Time efficient Analog Rotation. We compare distance-nine rotated surface code with a distance-six bicycle chain. Follow the same Ising calculation through compilation, hardware, state preparation, teleportation and finally evidence about error and cost. The exploded layers show levels of description.","paper"],
 ["atlas","One spin on every site","A transverse field rotates each spin. The Ising interaction couples each pair of nearest neighbors.","ising","Periodic boundaries give each of the 64 sites four neighbors. The drawing omits wraparound bonds.",
  "Use the drawing to distinguish the site and bond terms. In our convention H = −g ΣXᵢ − J ΣZᵢZⱼ, with g = J = 1 and a periodic 8 × 8 square lattice. Dividing the four incidences per site by two counts each bond once.","tfim"],
 ["strip","Turn spin couplings into gates","A parity computation lets the same small Z rotation implement a two-spin interaction.","compile","Read the circuit left to right. The second CNOT uncomputes the parity.",
  "A CNOT conjugates target Z into control Z times target Z. Sandwiching a target rotation between two CNOTs therefore rotates about ZZ. A Hadamard on either side of RZ gives RX for a field term. One small-angle gate plus two Clifford gates suffices in either case.","tfim"],
 ["ledger","Count the rotations","At the paper’s <mark>73-step</mark> operating point, the compiler merges adjacent half field layers.","gatecount","The two end layers have half the field angle. Counting each still costs one rotation per site.",
  "There are 128 bond terms and 64 field terms. Seventy-three bond layers contribute 9,344 rotations and seventy-four field layers contribute 4,736. Each rotation requires two Clifford gates. The paper’s reported step count uses a 0.1% relative tolerance on the Trotter bound; a strict bound yields 74 steps.","tfim"],
 ["wide","A code with room for eight","Two rectangular arrays form the bicycle block. Their <mark>eight disjoint rows</mark> support eight logical Z operators.","rows","Each row spans seven data atoms. A cyclic row shift permutes logical labels and preserves the checks.",
  "The [[56,8,6]] code has 56 data qubits, eight encoded qubits, and distance six. Hₓ and H𝓏 are the same rank-24 check matrix. Each logical row is length seven; the code distance is the minimum over all nontrivial logical representatives. The proposed atom array can carry out the required row shifts.","code"],
 ["compare","Two ways to encode a register","One surface patch protects a single logical qubit. A bicycle block protects several logical qubits together.","codes","We use these two operating points throughout the STAR comparison.",
  "For the surface baseline d = 9 gives 81 data atoms. For the CSS bicycle code, k = n − rank(Hₓ) − rank(H𝓏) = 56 − 24 − 24 = 8. The local surface checks have weight up to four; bicycle checks have weight eight. Ask Udaya what those checks cost in real atoms and cycle time.","code"]
]);
chapter("Udaya","Hardware and noise",[
 ["compare","Count every atom in a block","Ancillas measure the checks and occupy physical sites. Include them before dividing by logical capacity.","blocks","At full occupancy, the bicycle block needs 14 physical atoms per encoded qubit.",
  "We allocate one ancilla per measured check, including dependent checks. Surface uses 81 data atoms and 80 ancillas. Bicycle uses 56 of each. Whole-block allocation matters when the workload does not fill the last block. These counts exclude factories and routing spares.","resources"],
 ["atlas","Inside a syndrome round","A check ancilla visits four neighboring data atoms and carries their joint parity into readout.","anatomy","One interior surface stabilizer. The exploded drawing separates operations in time.",
  "The ancilla interacts with four data qubits in a scheduled sequence. It is then measured. The data remain encoded, and comparing results across rounds reveals changes. Boundary checks can have lower weight. The drawing is a schematic of roles, not a proposed three-dimensional physical stack.","circuit"],
 ["strip","Follow one round of noise","Both circuits use <mark>p = 0.001</mark> for the baseline. The model inserts faults at specific circuit locations.","noise","Loss-free circuit model. Idle noise is charged during entangling layers.",
  "Preparation and gates receive depolarizing noise. Readout has a bit-flip probability, and inactive atoms during entangling layers receive idle noise. The baseline leaves out loss and transport noise. Timing-dependent dephasing belongs to a separate sensitivity analysis.","resources"],
 ["chart","Where faults accumulate","Count noisy locations, multiply by p, then divide by the number of logical qubits in the block.","faults","Expected physical faults per logical qubit per round. Decoding is needed to estimate logical failure.",
  "For surface, 288 two-qubit gates, 80 preparations, 80 measurements and 68 idles give 0.516 expected faults. For bicycle, 448 two-qubit gates, 56 preparations and 56 measurements across eight logicals give 0.070. If only two-qubit noise doubles, the totals rise by 55.8% and 80% respectively.","resources"],
 ["instrument","How many blocks fit the workload?","Choose a register size. A partly filled bicycle block still requires all 112 atoms.","allocation","Memory only. Counts include data and check ancillas for complete blocks.",
  "Move between one, nine and 64 logical qubits. At nine, the bicycle register uses two blocks and leaves seven slots empty. At 64, all eight bicycle blocks are full. The surface side always allocates one patch per logical. This explains why a quoted memory ratio must include workload size.","resources"],
 ["ledger","A smaller memory can take a longer round","Surface uses four entangling layers per round. Bicycle uses eight. The paper assigns them <u>1 ms and 2 ms</u>, respectively.","spacetime","At 64 logical qubits the memory-only footprint ratio is 11.5× and the atom-time ratio per round is 5.75×.",
  "Multiply atom count by cycle time: surface uses 10,304 atom-ms per round, bicycle uses 1,792. Cycle durations are hardware assumptions. An equal-duration or equal-reliability comparison would answer a different question. The next section follows the same checks into state preparation.","resources"]
]);
chapter("Elizabeth","Preparing rotation states",[
 ["poster","Prepare the rotation off the data","STAR first prepares an auxiliary logical state. A later teleportation consumes that state to rotate the data.","state","A resource state can be prepared and verified while the data register waits.",
  "Start from the logical plus state, an equal superposition of logical zero and one. The relative phase after RZ carries the desired angle. The actual preparation protocol has a known sign convention, which the verification circuit accounts for. We will track its probability of acceptance separately from its infidelity.","prep"],
 ["wide","Split one logical string into three","Seven physical Z operators form one logical row. Partition that row into <mark>3 + 2 + 2</mark> neighboring sites.","tmr","Brackets identify the three Pauli products rotated during transversal multi-rotation.",
  "For m = 7 and partition count M = 3 the compiler distributes sites as 3, 2 and 2. Each group rotation can be compiled with a CNOT ladder, an RZ and the inverse ladder. Projection back into the codespace selects the desired logical operation up to its known sign.","prep"],
 ["ledger","Which physical angle gives the logical angle?","The group rotation uses a larger angle. Projection combines the three groups to produce the requested logical rotation.","angle","Worked example for one logical row, with angles in radians.",
  "The magnitude relation is |tan(θ/2)| = tan(θ★/2)ᴹ in the positive-angle regime. Invert it, then substitute θ = π/16 and M = 3 to get 0.8653 radians. That value is assigned to each group, not divided equally among the seven individual atoms.","model"],
 ["process","Keep or repeat the preparation","A shot must pass initialization and the rotation projection. Rotating several rows together makes every row’s projection matter.","projection","Loss-free factorization for N simultaneously rotated logical qubits.",
  "Prepare |+⟩, correct the initial syndrome, perform the grouped rotations and extract checks again. Reject an inconsistent syndrome. The analytic factorization is s_N = p_init times p_TMR to the N. At π/16 and M = 3, p_TMR is approximately 0.56535. Clifft samples non-Clifford rotations in the full circuit.","accept"],
 ["compare","How often does one attempt succeed?","At θ = π/16, <mark>full acceptance</mark> includes both initialization and the rotation projection.","acceptance","Team initialization factors and per-attempt yields at p = 0.001, M = 3 and N = 1.",
  "The measured p_init values are 0.4257 and 0.3264, versus paper values 0.4294 and 0.2967. Multiply by p_TMR before dividing by syndrome cycles. Rounded single-rotation yields are 0.120 and 0.062 accepted states per cycle. These numbers describe yield before the later fidelity estimator’s cancellation branch.","accept"],
 ["instrument","When does parallel preparation help?","Add simultaneously rotated rows. Each success returns more states, but the attempt succeeds only if <u>every row passes</u>.","yield","Expected accepted rotation states per bicycle syndrome cycle, before the fidelity measurement.",
  "This instrument uses p_init = 0.4257, the analytic p_TMR at π/16 and two cycles per attempt. N = 1 gives 0.120, N = 2 gives 0.136 and N = 8 gives about 0.018. The best choice depends on angle, noise and which resource is scarce. Epameinondas will now measure the errors among accepted states.","accept"]
]);
chapter("Epameinondas","Fidelity and teleportation",[
 ["atlas","Cancel the ideal rotation","Pair a noisy resource state with an ideally prepared partner. On one measurement branch their target phases cancel.","estimator","An ideal transversal CNOT links the two blocks in this fidelity test.",
  "Block A is noisy through TMR and projection. Block B supplies the ideal opposite signed phase. After the CNOT we measure A in X and B in Z, decode the readouts and keep Z_L = +1. In that branch an ideal resource has X_L = +1. In the other branch the rotations add.","estimate"],
 ["ledger","An error rate needs the right denominator","Count incorrect X readouts <u>among retained shots</u>. Rejected preparations and the other teleportation branch do not enter the denominator.","conditional","N denotes counts of decoded outcomes in the fidelity estimator.",
  "First postselect on successful preparation, then retain the cancellation outcome of the Z measurement. Among those shots count the opposite X result. This conditional probability estimates the resource-state infidelity. The preparation yield and this conditional error are both needed to cost a gate.","estimate"],
 ["compare","What joint decoding recovers","On identical seeded shots, a joint decoder counts a physical Y as one Pauli error across the two readouts.","fits","Fitted C(3) at the small-angle exponent 4/3. The remaining surface discrepancy is unresolved.",
  "Separate most-likely-error (MLE) decoding treats the X and Z components independently. Joint decoding minimizes Pauli weight across both. In the matched-shot study, bicycle counts drop from 219 errors with BP+OSD to 182 with joint MLE. Surface moves from 203 to 202. The primary fit is a coefficient, not a probability.","decode"],
 ["process","Correct a wrong-sign teleportation","The resource applies +θ or −θ with equal probability. After a wrong sign, double the requested angle to repair it.","ladder","Idealized correction sequence before folding the angle onto free Clifford rotations.",
  "Starting from −θ, a successful +2θ correction produces the desired net +θ. If the second attempt also has the wrong sign, the accumulated angle is −3θ and the next correction is +4θ. The probabilities of reaching the first three levels are 1, one half and one quarter.","rus"],
 ["ledger","Price the retries","A successful rotation may require several preparation attempts at each ladder level. Weight that level’s cost by the probability of reaching it.","retrycost","Sum over injection levels I. sⱼ is the success probability at level j. Teleportation adds one syndrome cycle.",
  "Here s_j is preparation success for the residual angle, so 1/s_j is the mean number of attempts. The sum shown applies to levels requiring injection, with free folded Clifford endpoints treated separately in the implementation. Required levels are reached with probability 2⁻ʲ. For the ideal infinite sign ladder their expected number sums to two.","rus"],
 ["compare","From cycles to milliseconds","At θ = 0.01 rad, bicycle needs <mark>13.2 cycles</mark> per logical rotation. Convert both codes’ cycles to the same unit.","gatecost","Expected gate cost from team joint-MLE fits, with the paper’s teleportation-CNOT errors.",
  "The bicycle gate error is 2.93 × 10⁻⁵ and surface 4.21 × 10⁻⁵. With 2 ms bicycle and 1 ms surface cycles the times are 26.4 and 24.0 ms. Teleportation CNOT errors are assumed from the paper, 10⁻⁷ for bicycle and 4 × 10⁻⁶ for surface. The small-angle model floors are about 2 × 10⁻⁷ and 8 × 10⁻⁶. Adrian will now distinguish these modeled gates from measured memory experiments.","rus"]
]);
chapter("Adrian","Evidence and system cost",[
 ["atlas","Read a memory experiment","Prepare X or Z memory, measure three rounds per unit of distance, and decode the detector history. A shot fails when any logical observable is wrong.","syndrome","PyMatching decodes surface memory. Tesseract with beam 5 decodes the bicycle run.",
  "This decoder sees repeated syndrome history; the fidelity decoder in the previous section sees final readouts. Let F be failures, S retained shots, k logical qubits and R rounds. The project reports F/(S k R), a normalization appropriate to its rare-error comparison. For the six-logical, distance-six bicycle memory, kR = 108.","pipeline"],
 ["chart","More distance suppresses memory errors","At p = 0.001, surface Z-memory falls by about <mark>210×</mark> between distances three and seven.","memory","Primary surface sweep. Bars are nominal 95% Wilson intervals; X and Z points are offset for legibility.",
  "At distance seven, 100 Z failures in 3,472,657 shots over 21 rounds give 1.37 × 10⁻⁶ per logical per round. The independent Z estimate is 1.32 × 10⁻⁶. The two surface runs’ intervals overlap at all twelve shared configurations. Failure-count stopping makes these intervals nominal.","memory"],
 ["ledger","What can zero failures tell us?","At p = 0.001 the fixed-shot bicycle pilot saw <mark>0 / 6,000</mark> Z failures and 1 / 6,000 X failures.","bound","Two-sided 95% Wilson upper endpoint, converted to the project’s per-logical, per-round metric.",
  "At zero observed events the Wilson upper endpoint is z²/(S + z²), with z ≈ 1.96. Divide by 6 logicals and 18 rounds. The resulting bound lies above the measured d = 7 surface rate, so those Z-memory measurements do not establish which code has lower logical error.","pilot"],
 ["data","The four bicycle measurements","The follow-up samples [[42,6,6]] at two higher noise levels, separately in X and Z memory.","sweep","Each cell stops at 20 failures or one million shots. The table is a dated snapshot.",
  "Read the raw failure and shot counts together. Each configuration has its own stopping time. Do not pool bases or compare this six-logical memory cell with a published eight-logical gate error. The displayed counts are fixed for this version of the talk.","pipeline"],
 ["chart","Factories trade atoms for time","On the 8 × 8 Ising workload, adding bicycle factories moves the modeled system from 103.3 to 7.1 seconds per shot.","factory","The bicycle design runs two instances in parallel. Times are throughput-normalized per shot.",
  "The endpoint counts are 1,904 and 3,584 atoms for bicycle, versus 10,530 and 20,736 for surface. The paper reports 8–116 seconds for bicycle. Our sweep uses paper rotation fits, assumed factory sizes, one cycle per Clifford layer and zero added shift cycles. These are conditional system estimates.","factories"],
 ["verdict","Where the comparison stands","Bicycle STAR reduces the modeled footprint by <mark>about 5.5×</mark> at the one-factory endpoint. The remaining uncertainty is whether the two hardware implementations can deliver the assumed error rates.","budget","Full Ising circuit error, using paper fits and independent gate failures.",
  "For the loss-free 73-step Ising workload, the model combines rotation and Clifford failure probabilities multiplicatively. Bicycle gives 0.424 versus 0.43 in the paper; surface gives 0.530 versus 0.46 in its main text. Rounded component values on screen can shift the final digit. Key follow-ups are matched memory reliability, the surface injection fit, and validation under loss and transport.","budget"]
]);
chapter("All five presenters","Sources",[
 ["references","References","Primary paper, team measurements and the implementations behind the calculations.","references","",
  "Use the links to trace an assumption or result. The referenced project paths use the merged implementation used for this analysis. Each technical slide also links directly to its own source in the notes.","paper"]
]);
