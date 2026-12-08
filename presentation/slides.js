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
  style:["Dan Hollick. Making Software. Visual and motion reference.","https://www.makingsoftware.com/"],
  surfaceStar:["Surface preparation circuit and initialization sweep","../src/qec_star/magic_states/surface_star.py"],
  integration:["Hardware integration and noise-channel checks","../docs/udaya/INTEGRATION.md"],
  checkpoint:["Final Tesseract bicycle memory counts",checkpoint.source],
  goals:["Team memory and encoding comparisons","https://github.com/elijiang125/QEC_Comparison_STAR/blob/6ca991ea11c8af533b9170ee24f6dd3b87525be5/docs/elizabeth/goals.md"],
  adrian:["Adrian’s measured surface-memory counts","../docs/adrian/summary.md"]
};
const slides = [];
function section(speaker, sectionName, entries) {
  for (const [scene,layout,title,lead,evidence,citation,source,notes] of entries)
    slides.push({speaker,section:sectionName,scene,layout,title,lead,evidence,citation,source:references[source],notes});
}

section("Harman","The research question",[
 ["opening","atlas","Does a higher-rate code improve STAR?",
  "Space-Time efficient Analog Rotation (STAR) puts the angle of a gate into a spare encoded state. A measurement transfers the rotation to the logical information. We ask what that costs for a 64-spin simulation on two codes.",
  "Research question","Ismail et al. (2026), Fig. 1","paper",
  "The paper addresses three costs together. Encoding consumes atoms, protected Clifford gates consume time, and synthesizing small rotations from discrete gates consumes magic states. Our team rebuilt the two codes and selected circuits, sampled their components and reconstructed the system estimates. Start with the spin problem that makes these trade-offs matter."],
 ["ising","atlas","What the spins have to do",
  "A Hamiltonian specifies how a quantum system evolves. In the transverse-field Ising model (TFIM), a field turns each spin and an interaction couples neighboring pairs.",
  "Workload","Ismail et al., Fig. 5 and App. D.2","tfim",
  "The X term acts on each of 64 sites. The ZZ term acts on 128 distinct bonds of a periodic square lattice. These terms generally do not commute. Trotterization approximates their combined evolution by alternating short field and bond evolutions. The figure omits the wraparound bonds."],
 ["compile","strip","The circuit calls for 14,080 small rotations",
  "Field and bond terms both reduce to Z rotations. The first and last half-field layers use half the full field angle. A discrete Clifford+T implementation must approximate each requested rotation to the required precision.",
  "Analytical · gate count","Team compiler · Ismail et al., Fig. 2 and App. D","tfim",
  "Read the bond circuit left to right. The first CNOT computes parity and the second uncomputes it. For 73 steps there are 128 × 73 bond rotations and 64 × 74 field rotations after neighboring half steps merge. Each rotation costs two Cliffords. The Appendix D bound gives 0.010008 for a target of 0.01. The team allows 0.1% relative slack to reproduce 73 steps. Enforcing the bound strictly gives 74. This Figure 5 benchmark uses T* = 2/(zJ). The abstract discusses a longer T* ≈ 8/(zJ)."],
 ["architecture","process","Why put an angle into a state?",
  "Consider a requested 0.01-radian rotation. Approximating it with a sequence of discrete gates consumes T states. STAR prepares that angle directly. The cost shifts to the number of accepted states and retries per gate.",
  "Proposed architecture","Ismail et al., Fig. 1 and §§I–II","paper",
  "Follow one gate request from the algorithm. A factory holds a separate encoded block and prepares a state whose relative phase is 0.01 radians. Discard failed preparations before coupling to the data. An accepted state is consumed by teleportation; the measurement tells us the sign, and a wrong sign requires another state at twice the angle. A logical error can still pass the checks. With thousands of small rotations, preparation yield, fidelity and parallelism decide whether this helps. Both codes use STAR; the bicycle code changes how many states and Clifford operations can run together."],
 ["rows","wide","One translation works at three scales",
  "A shift automorphism permutes physical qubits while preserving the code. For a bond from A₀ to B₁ in the adjacent plaquette, a one-position cyclic shift aligns the two logical partners for a parallel gate layer.",
  "Proposed architecture","Ismail et al., Figs. 1–3 · team logical-row checks","code",
  "A plaquette is a repeating group of sites. Shifts turn interactions crossing plaquettes into aligned operations that the same parallel Clifford circuit can address. The two halves of the bicycle block each have four disjoint row logicals, so independent physical supports can carry simultaneous rotations. Steerable optical tweezers driven by acousto-optic deflectors move whole rows. This code-preserving physical permutation is called an automorphism. The team verified its action on the logicals. Hardware transport time, loss and routing overhead remain assumptions."],
 ["anatomy","atlas","How the surface patch detects a fault",
  "A stabilizer is a parity check whose expected outcome is known. A helper qubit, or ancilla, gathers that parity without measuring the encoded data directly. The set of check outcomes is the syndrome.",
  "Circuit construction","Team rotated-surface circuit · four-layer CNOT schedule","circuit",
  "For an interior X check the ancilla controls each data CNOT. For a Z check the data control the ancilla. The different neighbor orders orient propagated faults and avoid layer conflicts. Boundary checks have two neighbors. The surface implementation tests noiseless X and Z memories and checks fault distance. For the bicycle construction the rank check returns eight logicals on 56 data sites. The backup shows the exhaustive distance test on the smaller memory block."],
 ["specs","data","The two codes in the STAR comparison",
  "A quantum low-density parity-check (qLDPC) code has bounded stabilizer weight and bounded checks per qubit as it grows. The bicycle chain packs multiple logicals into one block. Disjoint supports let their rotations run in parallel.",
  "Analytical · timing assumed","Team code constructions and hardware census · Ismail et al., Table 4","resources",
  "An automorphism permutes physical qubits, preserves the stabilizers and transforms the logical labels. A shift automorphism implements the A₀–B₁ alignment from slide 5. The code distance is the smallest nontrivial logical Pauli weight; circuit fault distance counts the smallest number of circuit faults causing an undetected logical failure. The bicycle code trades heavier checks and flexible connectivity for eight logicals per block. The 14.29% data rate excludes ancillas. The Tesseract memory run later uses [[42,6,6]], while the STAR component comparison uses [[56,8,6]]. Equal distance across those two bicycle sizes does not establish equal circuit reliability. Handoff to Udaya: what happens to the encoding advantage when we count every atom?"]
]);

section("Udaya","Hardware and resources",[
 ["allocation","instrument","How many atoms hold the register?",
  "Every surface patch needs 81 data atoms and 80 check ancillas. A bicycle block needs 56 of each and holds eight logical qubits. Partially filled blocks still occupy all their sites.",
  "Analytical","Team atom counts, §A1 · Ismail et al., Table 4","resources",
  "Use 1, then 64. For one logical qubit the comparison is 161 versus 112 atoms. For 64 logicals it is 10,304 versus 896, an 11.5-fold reduction. Surface uses 161L atoms and bicycle uses 112 times the ceiling of L/8. This counts one memory register and excludes factories."],
 ["noise","strip","What a physical error means in the model",
  "The paper’s baseline uses depolarizing noise at p = 0.001. A shared stochastic model makes the two circuits comparable and lets us count their physical fault exposure.",
  "Model assumptions","Team noise adapter · Ismail et al., circuit-level noise model","integration",
  "Single-qubit depolarization applies one of X, Y or Z at random conditional on a fault. Two-qubit depolarization chooses one of the 15 nonidentity Pauli pairs. Measurement noise flips a reported classical bit. Idle noise is charged to untouched atoms during entangling layers. This exercise excludes transport and atom loss. Removing all inserted noise recovers the team’s clean circuit."],
 ["faults","chart","Which hardware errors matter most?",
  "Two-qubit gates contribute 56% of the surface physical fault budget and 80% of the bicycle budget. The bicycle budget is smaller overall but changes more <mark>in proportion</mark> when entangling-gate noise rises.",
  "Analytical · noise accounting","Team circuit census, §A2 · p = 0.001","resources",
  "Sum location count times fault probability per logical qubit and round. The surface total is 0.516, with 0.288 from two-qubit gates. Bicycle totals 0.070 per logical with 0.056 from two-qubit gates. Doubling gate noise raises the totals by 56% and 80%. Integrating the team’s direct X-basis surface circuit removed 80 Hadamards from the Stim reference, taking 596 locations to 516. A physical fault need not survive error correction."],
 ["sensitivity","data","How the noise budget changes with the hardware",
  "The Rb-87 scenario combines published single-qubit, entangling-gate and readout fidelities from different experiments. Preparation and idle noise stay at baseline.",
  "Analytical · scenario sensitivity","Team hardware sensitivity study, §A4","resources",
  "Read the paired bars as ratios to each code’s baseline. Surface / bicycle: baseline 1.00 / 1.00; doubled two-qubit noise 1.56 / 1.80; fourfold idle noise 1.40 / 1.00; mixed Rb-87 profile 1.62 / 1.76. The profile uses 0.00045 for one-qubit noise, 0.001825 for two-qubit noise and 0.002 for readout. Idle and preparation use 0.001. Raw CZ infidelity includes loss and is represented here as a Pauli channel. It is an illustrative profile, not a calibration of a single device."],
 ["spacetime","ledger","How long can the bicycle round afford to take?",
  "Hold the 64-logical register and 1 ms surface cycle fixed. Under the paper’s assumed 2 ms bicycle cycle the memory saves <mark>5.75× in atom-time</mark>. Vary the cycle ratio to find break-even.",
  "Modeled · assumed cycle times","Team timing analysis, §A3 · Ismail et al., Table 4","resources",
  "At 64 logicals, surface uses 10,304 atom-ms and bicycle 1,792 atom-ms per round. Equating 896 × t_bicycle with 10,304 × t_surface gives t_bicycle/t_surface = 11.5. This holds noise and register size fixed. The team assumes the proposed neutral-atom connectivity and has not timed transport. Handoff to Adrian: fewer atoms establish a footprint advantage. Do the two memories also have comparable error?"]
]);

section("Adrian","Memory performance",[
 ["syndrome","atlas","How a memory error is measured",
  "Prepare a known logical X or Z state, sample a noisy circuit, and use its syndrome history to predict a correction. Count one failed shot whenever any protected readout disagrees with the prepared value.",
  "Monte Carlo method","Team Sinter pipeline · three rounds per unit of distance","pipeline",
  "Each shot samples new faults. PyMatching decodes the surface runs. Tesseract, beam 5, decodes the bicycle pilot and completed sweep. The pipeline also supports BP+OSD for bicycle. A memory decoder sees repeated syndrome history. The later fidelity decoder sees terminal readouts from two blocks. Divide the block failure fraction by k logicals and R rounds to report the project’s rare-error normalization."],
 ["curves","chart","Surface memory suppresses errors as distance grows",
  "At fixed physical noise, larger patches lower the logical error rate. At d = 7 and p = 0.001, two independent Z-memory runs give <mark>1.37 and 1.32 per million</mark> logical-qubit rounds.",
  "Simulated · Monte Carlo","Elizabeth’s primary surface sweep · Adrian’s independent cross-check","memory",
  "Trace a vertical cut at p = 0.001. The higher-distance curve is lower in both bases. Each point uses PyMatching and 3d rounds. The primary Z-memory rates drop by about 210-fold from d = 3 to d = 7. Adrian ran three distances across five physical noise levels in X and Z. The two groups’ nominal Wilson intervals overlap at all twelve shared settings. This is a consistency check. The backup gives separate counts."],
 ["pilotRates","data","Can the smaller bicycle block match surface memory?",
  "At p = 0.001 the fixed-shot bicycle pilot saw one X failure and zero Z failures. Both intervals include the corresponding d = 7 surface estimate. The data leave the reliability ranking open.",
  "Simulated · fixed-shot pilot and surface sweep","Udaya’s Tesseract validation · Elizabeth’s PyMatching counts","pilot",
  "All displayed rates are per logical qubit per round. The bicycle pilot held each base at 6,000 shots, k = 6 and R = 18. The surface has k = 1 and R = 21 and uses failure-count stopping, so its Wilson intervals are nominal. The smaller bicycle block has the same nominal distance and data rate as the eight-logical block, but these runs cannot establish its STAR gate reliability."],
 ["sweep","data","How did the bicycle memory compare?",
  "At 0.18% physical noise the smaller bicycle block had lower X and Z error estimates than surface d = 7. At 0.32% the intervals overlap in both bases.",
  "Simulated · completed memory sweep","Udaya’s Tesseract sweep · final raw counts","checkpoint",
  "At 0.18% noise the bicycle and surface estimates per million logical-qubit rounds were 7.70 vs 17.80 in X and 5.39 vs 15.59 in Z. At 0.32% they were 158 vs 176 in X and 163 vs 154 in Z. Each bicycle setting reached its 20-failure target. Parallel batches brought one setting to 23. Divide the block failure fraction by 6 × 18. The failure-count stopping rule makes the Wilson intervals nominal. The tested block has six logicals. Matching reliability for the eight-logical STAR block remains open. Handoff to Elizabeth: beyond storing information, STAR needs a supply of rotation states."]
]);

section("Elizabeth","Preparing rotation states",[
 ["state","poster","Store the desired angle in an auxiliary state",
  "A factory prepares an encoded plus state and writes θ into its relative phase. Preparation can fail and be retried before the state touches computational data.",
  "Architecture","Ismail et al., App. C.1 · team injection model","model",
  "On the logical equator, a Z rotation changes the relative phase between logical zero and one. The prepared state supplies that angle during gate teleportation. This separates the cost of obtaining a state from the error that remains after the state has been accepted."],
 ["tmr","atlas","Three physical rotations make one logical angle",
  "Transversal multi-rotation (TMR) splits a logical Z support, the atoms whose Z product acts as logical Z, into M groups. Each group receives the physical rotation θ★.",
  "Analytical · preparation circuit","Team Figure 11 reconstruction · Ismail et al., Eqs. C4–C5","prep",
  "The seven-atom row is split 3 + 2 + 2. Set M = 3 and target θ = π/16. Inverting the angle relation gives θ★ ≈ 0.8653 radians for each group. After projection the logical state has the requested angle up to the known sign convention. Harman adapted the preparation to the surface code. Epameinondas added noise on the TMR ladder and projection."],
 ["acceptance","compare","How many usable states come out?",
  "Simulations estimate the initialization factors (42.57% bicycle, 32.64% surface). Multiplying by the modeled projection probability, 0.565 at π/16, gives total acceptance. Passing the checks can still leave a logical error.",
  "Simulated initialization · modeled yield","Team preparation sweeps · Ismail et al., App. C · M = 3, p = 0.001","accept",
  "The first fraction is the simulated initialization factor. Total acceptance multiplies it by the analytic projection probability. Yield divides accepted states per attempt by two bicycle cycles or three surface cycles. An inconsistent check rejects an attempt, but a logical fault can evade all checks. The backup shows Harman’s idle-on/idle-off surface experiment at zero angle."],
 ["yield","instrument","Parallel preparation has a sweet spot",
  "Rotating N rows returns N states only when every row passes. At π/16, two rows give the largest yield among the choices. Changing the angle changes each row’s projection probability and can move that optimum.",
  "Modeled · measured initialization","Team parallel-yield calculation · θ = π/16, M = 3, p = 0.001","accept",
  "Compare one row with two and then eight. Two rows produce about 0.136 accepted states per cycle, against 0.120 for one and about 0.018 for eight. The optimum depends on the rotation angle and noise. Handoff to Epameinondas: yield counts the states we keep. How faithful are those states to the target?"]
]);

section("Epameinondas","Fidelity and teleportation",[
 ["estimator","atlas","How close is an accepted state to the target?",
  "Fidelity is the overlap probability with the ideal pure state. The verification circuit pairs a noisy state with an ideal partner. When the ideal phases cancel, an unexpected X readout reveals residual infidelity.",
  "Simulated · verification circuit","Team Figure 10 estimator · Ismail et al., App. C.2","estimate",
  "Here F = ⟨ψ_target|ρ|ψ_target⟩ and infidelity is 1 − F. Apply an ideal transversal CNOT and read the two blocks in X and Z. Retain the cancellation branch Z_L = +1. Count X_L = −1 only among retained shots. This is a diagnostic on a prepared state. The next gate demonstration instead acts on computational data."],
 ["fits","chart","How closely do the fidelity fits match the paper?",
  "Both published coefficients fall inside our 95% counting intervals. The surface point estimate is higher (0.89 vs 0.79); the data are consistent with both paper values at this precision.",
  "Simulated · joint-MLE fit","Team matched-shot decoder sweep · Ismail et al., App. C","decode",
  "Both fits use p = 0.001, M = 3 and θ/π from 1/256 to 1/16. Joint most-likely-error decoding counts a Y as one physical Pauli affecting both readouts. Separate decoding can count both components independently. Compared with BP+OSD on matched shots, bicycle errors fall from 219 to 182 and surface from 203 to 202. Approximate fit intervals condition on retained counts and the fixed exponent. Both paper values fall within the respective intervals. A discrepancy in point estimates alone does not establish a systematic difference."],
 ["ladder","process","A wrong sign tells us the next angle",
  "The resource controls a transversal CNOT into the data. Measuring the data in Z teleports the logical information onto the resource block. After the Pauli-frame update the output carries +θ or −θ.",
  "Analytical · repeat-until-success","Ismail et al., Fig. 9 and App. C.4 · team gate model","rus",
  "Click through the example. A first −θ leaves +2θ to do. Another wrong sign gives −3θ accumulated, so +4θ finishes the gate. The ideal sign ladder reaches levels with probabilities 1, 1/2, 1/4 and so on. Each level may itself need several factory attempts before an accepted state is available. The model folds Clifford angles and prices preparation and teleportation separately."],
 ["gatecost","compare","Fewer cycles can still take a similar time",
  "At θ = 0.01 rad, bicycle needs 13.2 expected syndrome cycles and surface needs 24.0. With assumed durations of 2 ms and 1 ms respectively, the modeled serial gate takes <mark>26.4 vs 24.0 ms</mark>.",
  "Modeled · team fits and paper CNOT errors","Team gate model · logical teleportation-CNOT error rates imported from Ismail et al., App. C.4","rus",
  "At p = 0.001, team fits predict bicycle gate error 2.93 × 10⁻⁵ and surface 4.21 × 10⁻⁵. The model imports teleportation-CNOT errors of 10⁻⁷ and 4 × 10⁻⁶ respectively and adds a syndrome cycle per teleportation. We have not independently simulated the logical CNOTs. Handoff to Elizabeth: the next comparison runs many such rotations and includes the hardware that supplies their resource states."]
]);

section("Elizabeth","System reconstruction",[
 ["account","ledger","Why 896 memory atoms become 1,904 system atoms",
  "The memory count covers one 64-logical register. The one-factory system model provisions <mark>two simultaneous bicycle instances</mark> and a shared factory, with ancilla space included.",
  "Modeled · one factory","Team end-to-end reconstruction · Ismail et al., App. D.5","factories",
  "Each instance contributes 448 data atoms for memory and half a 56-data-atom factory, or 28. Doubling for check ancillas and doubling for parallel instances gives 1,904. Surface uses one instance, 64 × 81 data atoms and 81 factory data atoms. Doubling gives 10,530. Its equal-data-and-ancilla approximation uses 162 atoms per patch while the exact circuit count is 161."],
 ["factory","chart","Factories exchange atoms for throughput",
  "One to sixteen bicycle factories reduce modeled time per completed shot from 103.3 to 7.1 seconds. Two concurrent instances supply those shots; the model divides elapsed time by two to report throughput.",
  "Modeled · paper-derived inputs","Team factory sweep · Ismail et al., Fig. 5 and App. D.5","factories",
  "Per-shot time is throughput-normalized across the two bicycle instances. We use the paper’s rotation fits, assumed factory sizes and slots, one cycle per Clifford layer and zero extra shift cycles. The paper gives 8–116 seconds across the same bicycle footprint. These totals apply at T* = 2/(zJ), distinct from the abstract’s longer evolution."],
 ["budget","data","Where the circuit-error reconstruction differs",
  "Using paper-derived rotation and Clifford error inputs gives <mark>0.424 for bicycle and 0.530 for surface</mark> for at least one gate failure. The surface estimate is seven percentage points above the paper’s main text.",
  "Modeled · independent gate failures","Team error budget · Ismail et al., §III and App. D.3","budget",
  "The rotation and Clifford columns accumulate each gate class separately. Combine their survival probabilities. The Trotter approximation bound is a separate mathematical error budget of 0.01 and is excluded here. Both reconstructions reuse paper-derived inputs. The surface Clifford contribution is appreciable and results are sensitive to how logical Clifford errors are charged. That sensitivity does not establish the cause of the discrepancy. No full noisy Ising trajectory or transport experiment was run. Handoff to Adrian: which conclusions survive these assumptions?"]
]);
section("Adrian","Conclusion",[
 ["conclusions","data","Does the bicycle-chain code improve STAR?",
  "For the loss-free Ising benchmark, the bicycle register needs 11.5× fewer atoms. Both state fits agree with the paper within counting uncertainty. <u>Matched logical reliability remains open.</u>",
  "Synthesis · component reproduction and conditional system model","Team hardware, preparation, decoder and RUS results · Ismail et al., Fig. 5","resources",
  "Read the architectural trade-off across the rows. Eight logicals per block buy an 11.5-fold memory saving. Assumed timing cuts the per-round atom-time saving to 5.75-fold. The fitted resource states look promising, but the serial gate takes comparable milliseconds, and the completed memory sweep tested the smaller six-logical bicycle block. Matched reliability for the full STAR blocks remains open. This is a component-level numerical reproduction and a conditional end-to-end reconstruction. Our conclusions apply to the loss-free Figure 5 TFIM benchmark. We have not reproduced the heralded-loss or Fermi–Hubbard studies, all logical gates, or a full noisy trajectory. Stop here for questions. The index gives access to backup calculations and the final references page."]
]);

section("Harman","Backup · workload and codes",[
 ["gatecount","ledger","Counting gates at the Figure 5 operating point","The periodic lattice has 64 field terms and 128 bond terms. Adjacent half-field steps merge, leaving 74 field layers and 73 bond layers.","Analytical","Team TFIM compiler · Ismail et al., App. D.2","tfim","Each bond needs one Z rotation and two CNOTs. Each field term needs one Z rotation and two Hadamards. The 73-step bound is 0.010008 with budget 0.01. A 0.1% relative tolerance reproduces 73 and a strict threshold gives 74."],
 ["surfaceCheck","data","Surface preparation with and without idle noise","At θ = 0, preparation acceptance isolates initialization. The paper’s fit falls between the two simulated idle settings at all four distances.","Simulated · initialization","Team surface preparation · 20,000 shots per setting, seed 23","surfaceStar","Run estimate_p_init(d, 0.001, 20000, 23, idle) with idle equal to zero or p. The analytic middle column is exp(−5 × 3d² × p). Harman implemented and tested the surface version of Figure 11."]
]);
section("Epameinondas","Backup · code validation",[
 ["distanceCheck","compare","An exhaustive check on [[42,6,6]]","The CSS enumeration tests supports of a single Pauli type on the 42-data-qubit block. At weight six it finds 84 supports that commute with the checks and act nontrivially on the logical space.","Analytical · exhaustive enumeration","Team bicycle-chain code construction","code","The self-dual check matrices give equal X and Z distances. The larger [[56,8,6]] STAR block has rank 24 for each check matrix and therefore k = 56 − 24 − 24 = 8. The exhaustive counts displayed here apply only to the 42-data-qubit block."]
]);
section("Adrian","Backup · memory evidence",[
 ["crossCheck","compare","Two independent surface sweeps","At d = 7, p = 0.001 and 21 rounds, the Z-memory runs agree within their nominal uncertainty. Twelve configurations were shared across both sweeps.","Simulated · Monte Carlo","Adrian’s independent run · Elizabeth’s primary sweep","cross","All twelve pairs of 95% intervals overlap. The runs use different sampling seeds and grids. The project retains the two CSVs separately to preserve independence."],
 ["bound","ledger","A zero count still has an upper bound","A two-sided 95% Wilson interval on block failures gives the fixed-shot Z pilot an upper endpoint of 5.92 per million logical-qubit rounds.","Statistical calculation","Team fixed-shot bicycle pilot · Wilson score interval","pilot","The block failure count is zero out of 6,000. First bound the block-level probability, then divide both endpoints by kR = 108. For the surface runs and the completed bicycle sweep, the intervals are nominal because sampling stops on a failure count."],
 ["costCurve","chart","How many atoms buy lower surface memory error?","At p = 0.001 the filled points use sampled surface X and Z rates. The open d = 9 point extrapolates from higher noise. A corresponding eight-logical bicycle memory value remains unverified.","Simulated · surface memory and extrapolation","Team proposal-goal comparison · p = 0.001","goals","Compare like memory metrics. The 10⁻⁷ in Appendix C.4 describes the logical transversal CNOT and is appropriate only as a gate-model input. Figures 4(a) and 8 distinguish the memory squares from the CNOT stars. We omit the [[56,8,6]] memory point until a matching value and normalization are verified. The [[42,6,6]] fixed-shot comparisons remain on slide 15."],
 ["encoding","chart","How much storage survives ancilla accounting?","Across these code sizes, the number of logical qubits per physical atom includes both data and check ancillas. This differs from the data-only rate k/n on the code comparison slide.","Analytical","Team encoding-efficiency comparison · proposal goal 2","goals","For [[56,8,6]], eight logicals over 112 total atoms gives 0.0714, compared with 8/56 = 0.1429 over data alone. The plotted distance-six bicycle codes coincide at this resolution."]
]);
section("Epameinondas","Backup · estimation and retries",[
 ["conditional","ledger","The fidelity estimator’s denominator","Condition on successful state preparation and the retained teleportation branch before estimating the probability of an unexpected logical X outcome.","Statistical calculation","Team Figure 10 estimator · Ismail et al., App. C.2","estimate","Including rejected preparations would mix a yield measurement into a state-quality measurement. In the ideal cancellation branch the decoded Z outcome is +1 and X should be +1."],
 ["retrycost","ledger","Expected cost of repeat-until-success","Level j is reached with probability 2⁻ʲ. A resource with acceptance sⱼ takes 1/sⱼ attempts on average. Weight each level’s preparation and teleportation cost by its chance of being reached.","Analytical · modeled cycle cost","Team RUS calculation · Ismail et al., App. C.4","rus","The ideal infinite sign ladder has expected depth two. The implementation folds free Clifford endpoints, so the cost sum runs over levels requiring injection. This is a conditional gate-time calculation."]
]);
section("All five presenters","Sources",[
 ["references","references","References","The paper, the team’s circuit implementations, measured counts and the assumptions behind the system reconstruction.","Sources","Team reproduction · December 2026","paper","Each slide includes a visible source and a link to the detailed evidence. The immutable bicycle CSV is the exact input to the final memory table."]
]);
