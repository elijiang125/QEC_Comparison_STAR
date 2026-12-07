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
  checkpoint:["Archived Tesseract batches for the displayed checkpoint",checkpoint.source],
  goals:["Team memory and encoding comparisons","../docs/elizabeth/goals.md"],
  adrian:["Adrian’s measured surface-memory counts","../docs/adrian/summary.md"]
};
const slides = [];
function section(speaker, sectionName, entries) {
  for (const [scene,layout,title,lead,evidence,citation,source,notes] of entries)
    slides.push({speaker,section:sectionName,scene,layout,title,lead,evidence,citation,source:references[source],notes});
}

section("Harman","The research question",[
 ["opening","atlas","Does a higher-rate code improve STAR?",
  "Space-Time efficient Analog Rotation (STAR) prepares a state carrying the desired angle, then injects that rotation into protected data. We compare the atoms, time and errors for the same 64-spin simulation.",
  "Research question","Ismail et al. (2026), Fig. 1","paper",
  "The paper addresses three costs together. Encoding consumes atoms, protected Clifford gates consume time, and synthesizing small rotations from discrete gates consumes magic states. Our team rebuilt the two codes and selected circuits, sampled their components and reconstructed the system estimates. Start with the spin problem that makes these trade-offs matter."],
 ["ising","atlas","What the spins have to do",
  "A Hamiltonian specifies how a quantum system evolves. In the transverse-field Ising model (TFIM), a field turns each spin and an interaction couples neighboring pairs.",
  "Workload","Ismail et al., Fig. 5 and App. D.2","tfim",
  "The X term acts on each of 64 sites. The ZZ term acts on 128 distinct bonds of a periodic square lattice. These terms generally do not commute. Trotterization approximates their combined evolution by alternating short field and bond evolutions. The figure omits the wraparound bonds."],
 ["compile","strip","One small rotation, repeated 14,080 times",
  "Trotterization alternates short field and bond rotations. A pair of Clifford gates turns either operation into the same primitive, a small Z rotation. Synthesizing each angle separately would multiply the cost across the lattice.",
  "Analytical · gate count","Team compiler · Ismail et al., Fig. 2 and App. D","tfim",
  "Read the bond circuit left to right. The first CNOT computes parity and the second uncomputes it. For 73 steps there are 128 × 73 bond rotations and 64 × 74 field rotations after neighboring half steps merge. Each rotation costs two Cliffords. The Appendix D bound gives 0.010008 for a target of 0.01. The team allows 0.1% relative slack to reproduce 73 steps. Enforcing the bound strictly gives 74. This Figure 5 benchmark uses T* = 2/(zJ). The abstract discusses a longer T* ≈ 8/(zJ)."],
 ["architecture","process","Three costs, three design choices",
  "The paper connects the spin problem to a code and an atom layout that can execute its repeated operations in parallel. STAR supplies the small angles by preparing each rotation as a quantum state.",
  "Proposed architecture","Ismail et al., Fig. 1 and §§I–II","paper",
  "Encoding sets the atom budget. Protected Clifford gates set part of the time budget. Approximating every arbitrary angle with discrete gates adds synthesis cost. Explain how high-rate encoding addresses the first, transversal Cliffords and shifts address the second, and directly prepared analog states address the third. The next slide shows the translation shared by all three layers."],
 ["rows","wide","One translation works at three scales",
  "The same bond pattern repeats across the lattice. Shifting one set of plaquettes aligns neighboring partners. A cyclic permutation of the code’s rows implements that shift, and movable neutral-atom traps supply the physical motion.",
  "Proposed architecture","Ismail et al., Figs. 1–3 · team logical-row checks","code",
  "A plaquette is a repeating group of sites. Shifts turn interactions crossing plaquettes into aligned operations that the same parallel Clifford circuit can address. The two halves of the bicycle block each have four disjoint row logicals, so independent physical supports can carry simultaneous rotations. Steerable optical tweezers driven by acousto-optic deflectors move whole rows. The team verified the logical permutation. Hardware transport time, loss and routing overhead remain assumptions."],
 ["anatomy","atlas","How the surface patch detects a fault",
  "A stabilizer is a parity check whose expected outcome is known. A helper qubit, or ancilla, gathers that parity without measuring the encoded data directly. The set of check outcomes is the syndrome.",
  "Circuit construction","Team rotated-surface circuit · four-layer CNOT schedule","circuit",
  "For an interior X check the ancilla controls each data CNOT. For a Z check the data control the ancilla. The different neighbor orders orient propagated faults and avoid layer conflicts. Boundary checks have two neighbors. The surface implementation tests noiseless X and Z memories and checks fault distance. For the bicycle construction the rank check returns eight logicals on 56 data sites. The backup shows the exhaustive distance test on the smaller memory block."],
 ["specs","data","The two codes in the STAR comparison",
  "In [[n, k, d]], n counts data qubits, k counts protected logical qubits, and d is the minimum weight of an undetectable logical operator. The two designs have <u>different distances</u>.",
  "Analytical · timing assumed","Team code constructions and hardware census · Ismail et al., Table 4","resources",
  "Read down the columns. The bicycle code trades heavier checks and flexible connectivity for eight logicals per block. The 14.29% data rate excludes ancillas. The Tesseract memory run later uses [[42,6,6]], while the STAR component comparison uses [[56,8,6]]. Equal distance across those two bicycle sizes does not establish equal circuit reliability. Handoff to Udaya: what happens to the encoding advantage when we count every atom?"]
]);

section("Udaya","Hardware and resources",[
 ["allocation","instrument","How many atoms hold the register?",
  "Every surface patch needs 81 data atoms and 80 check ancillas. A bicycle block needs 56 of each and holds eight logical qubits. Partially filled blocks still occupy all their sites.",
  "Analytical","Team atom counts, §A1 · Ismail et al., Table 4","resources",
  "Use 1, then 64. For one logical qubit the comparison is 161 versus 112 atoms. For 64 logicals it is 10,304 versus 896, an 11.5-fold reduction. Surface uses 161L atoms and bicycle uses 112 times the ceiling of L/8. This counts one memory register and excludes factories."],
 ["noise","strip","What a physical error means in the model",
  "Use the paper’s loss-free operating point, <mark>p = 0.001</mark>. Both circuits receive the same noise channels at preparation, entangling gates, readout and idle locations.",
  "Model assumptions","Team noise adapter · Ismail et al., circuit-level noise model","integration",
  "Single-qubit depolarization applies one of X, Y or Z at random conditional on a fault. Two-qubit depolarization chooses one of the 15 nonidentity Pauli pairs. Measurement noise flips a reported classical bit. Idle noise is charged to untouched atoms during entangling layers. This exercise excludes transport and atom loss. Removing all inserted noise recovers the team’s clean circuit."],
 ["faults","chart","Which hardware errors matter most?",
  "The bicycle block has fewer expected physical faults per encoded qubit. Two-qubit gates account for a larger share of that smaller total, making bicycle memory more sensitive to entangling-gate quality.",
  "Analytical · noise accounting","Team circuit census, §A2 · p = 0.001","resources",
  "Sum location count times fault probability per logical qubit and round. The surface total is 0.516, with 0.288 from two-qubit gates. Bicycle totals 0.070 per logical with 0.056 from two-qubit gates. Doubling gate noise raises the totals by 56% and 80%. Integrating the team’s direct X-basis surface circuit removed 80 Hadamards from the Stim reference, taking 596 locations to 516. A physical fault need not survive error correction."],
 ["sensitivity","data","How the noise budget changes with the hardware",
  "Four times the gate-layer idle noise raises the surface budget by 40%. Every bicycle atom is active during those layers, so that particular idle channel contributes zero there.",
  "Analytical · scenario sensitivity","Team hardware sensitivity study, §A4","resources",
  "Each number divides a scenario’s expected physical faults by that code’s own baseline. The Rb-87 profile uses literature-anchored hardware parameters and raises both budgets. Longer cycle-dependent dephasing is a separate mechanism that can penalize bicycle memory. These ratios are physical fault exposures. Adrian will use decoding to examine logical failures."],
 ["spacetime","ledger","How long can the bicycle round afford to take?",
  "The paper assumes 1 ms per surface round and 2 ms per bicycle round. At those timings the bicycle register uses <mark>5.75× less atom-time per round</mark>. Break-even comes at an 11.5× cycle duration.",
  "Modeled · assumed cycle times","Team timing analysis, §A3 · Ismail et al., Table 4","resources",
  "At 64 logicals, surface uses 10,304 atom-ms and bicycle 1,792 atom-ms per round. Equating 896 × t_bicycle with 10,304 × t_surface gives t_bicycle/t_surface = 11.5. This holds noise and register size fixed. The team assumes the proposed neutral-atom connectivity and has not timed transport. Handoff to Adrian: fewer atoms establish a footprint advantage. Do the two memories also have comparable error?"]
]);

section("Adrian","Memory performance",[
 ["syndrome","atlas","How a memory error is measured",
  "Prepare a known logical X or Z state, sample a noisy circuit, and use its syndrome history to predict a correction. Count one failed shot whenever any protected readout disagrees with the prepared value.",
  "Monte Carlo method","Team Sinter pipeline · three rounds per unit of distance","pipeline",
  "Each shot samples new faults. PyMatching decodes the surface runs. Tesseract, beam 5, decodes the bicycle pilot and checkpoint. The pipeline also supports BP+OSD for bicycle. A memory decoder sees repeated syndrome history. The later fidelity decoder sees terminal readouts from two blocks. Divide the block failure fraction by k logicals and R rounds to report the project’s rare-error normalization."],
 ["curves","chart","Surface memory suppresses errors as distance grows",
  "At fixed physical noise, larger patches lower the logical error rate. At d = 7 and p = 0.001, two independent Z-memory runs give <mark>1.37 and 1.32 per million</mark> logical-qubit rounds.",
  "Simulated · Monte Carlo","Elizabeth’s primary surface sweep · Adrian’s independent cross-check","memory",
  "Trace a vertical cut at p = 0.001. The higher-distance curve is lower in both bases. Each point uses PyMatching and 3d rounds. The primary Z-memory rates drop by about 210-fold from d = 3 to d = 7. Adrian ran three distances across five physical noise levels in X and Z. The two groups’ nominal Wilson intervals overlap at all twelve shared settings. This is a consistency check. The backup gives separate counts."],
 ["pilotRates","data","Can the smaller bicycle block match surface memory?",
  "At p = 0.001 the fixed-shot bicycle pilot saw one X failure and zero Z failures. Both intervals include the corresponding d = 7 surface estimate. The data leave the reliability ranking open.",
  "Simulated · fixed-shot pilot and surface sweep","Udaya’s Tesseract validation · Elizabeth’s PyMatching counts","pilot",
  "All displayed rates are per logical qubit per round. The bicycle pilot held each base at 6,000 shots, k = 6 and R = 18. The surface has k = 1 and R = 21 and uses failure-count stopping, so its Wilson intervals are nominal. The smaller bicycle block has the same nominal distance and data rate as the eight-logical block, but these runs cannot establish its STAR gate reliability."],
 ["sweep","data","What the follow-up bicycle run can resolve",
  "The follow-up samples the same [[42,6,6]] memory at two higher physical error rates. Read each interval alongside its event count before comparing the two bases.",
  "Simulated · provisional checkpoint","Team Tesseract sweep · timestamped raw batches","checkpoint",
  "Each setting requests 20 failures or one million shots. All intervals are nominal two-sided Wilson intervals, normalized by 6 × 18. A stopped or interim run gives limited precision, especially with zero observed events. The linked immutable CSV reproduces this slide while the live run continues. Handoff to Elizabeth: a memory shot tests storage. STAR also needs a source of usable rotation states."]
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
  "Initialization must succeed and the post-rotation stabilizer checks must pass. For one π/16 rotation, each initialized block passes projection with probability 0.565. Some accepted states still carry a logical error.",
  "Simulated initialization · modeled yield","Team preparation sweeps · Ismail et al., App. C · M = 3, p = 0.001","accept",
  "The first fraction is the simulated initialization factor. Total acceptance multiplies it by the analytic projection probability. Yield divides accepted states per attempt by two bicycle cycles or three surface cycles. An inconsistent check rejects an attempt, but a logical fault can evade all checks. The backup shows Harman’s idle-on/idle-off surface experiment at zero angle."],
 ["yield","instrument","Parallel preparation has a sweet spot",
  "If every rotated row passes, a block returns N states at once. Each additional row also reduces the probability that the entire attempt passes. At this angle and noise, <mark>two rows</mark> give the best yield among the choices.",
  "Modeled · measured initialization","Team parallel-yield calculation · θ = π/16, M = 3, p = 0.001","accept",
  "Compare one row with two and then eight. Two rows produce about 0.136 accepted states per cycle, against 0.120 for one and about 0.018 for eight. The optimum depends on the rotation angle and noise. Handoff to Epameinondas: yield counts the states we keep. How faithful are those states to the target?"]
]);

section("Epameinondas","Fidelity and teleportation",[
 ["estimator","atlas","How close is an accepted state to the target?",
  "Fidelity is the overlap probability with the ideal pure state. The verification circuit pairs a noisy state with an ideal partner. When the ideal phases cancel, an unexpected X readout reveals residual infidelity.",
  "Simulated · verification circuit","Team Figure 10 estimator · Ismail et al., App. C.2","estimate",
  "Here F = ⟨ψ_target|ρ|ψ_target⟩ and infidelity is 1 − F. Apply an ideal transversal CNOT and read the two blocks in X and Z. Retain the cancellation branch Z_L = +1. Count X_L = −1 only among retained shots. This is a diagnostic on a prepared state. The next gate demonstration instead acts on computational data."],
 ["fits","chart","How closely do the fidelity fits match the paper?",
  "At fixed exponent 4/3 the fitted bicycle coefficient is <mark>0.67</mark>, against 0.68 in the paper. Surface gives 0.89 against 0.79. Its larger point difference remains unresolved.",
  "Simulated · joint-MLE fit","Team matched-shot decoder sweep · Ismail et al., App. C","decode",
  "Both fits use p = 0.001, M = 3 and θ/π from 1/256 to 1/16. Joint most-likely-error decoding counts a Y as one physical Pauli affecting both readouts. Separate decoding can count both components independently. Compared with BP+OSD on matched shots, bicycle errors fall from 219 to 182 and surface from 203 to 202. Approximate fit intervals condition on retained counts and the fixed exponent. Both paper values fall within the respective intervals. A discrepancy in point estimates alone does not establish a systematic difference."],
 ["ladder","process","A wrong sign tells us the next angle",
  "A logical CNOT couples data to the resource. A Z measurement on the resource selects +θ or −θ with equal probability. If the sign is wrong, a +2θ correction would bring the net rotation back to θ.",
  "Analytical · repeat-until-success","Ismail et al., Fig. 9 and App. C.4 · team gate model","rus",
  "Click through the example. A first −θ leaves +2θ to do. Another wrong sign gives −3θ accumulated, so +4θ finishes the gate. The ideal sign ladder reaches levels with probabilities 1, 1/2, 1/4 and so on. Each level may itself need several factory attempts before an accepted state is available. The model folds Clifford angles and prices preparation and teleportation separately."],
 ["gatecost","compare","Fewer cycles can still take a similar time",
  "At θ = 0.01 rad, bicycle needs 13.2 expected syndrome cycles and surface needs 24.0. With assumed durations of 2 ms and 1 ms respectively, the modeled serial gate takes <mark>26.4 vs 24.0 ms</mark>.",
  "Modeled · team fits and paper CNOT errors","Team RUS reconstruction · Ismail et al., App. C.4","rus",
  "At p = 0.001, team fits predict bicycle gate error 2.93 × 10⁻⁵ and surface 4.21 × 10⁻⁵. The model imports teleportation-CNOT errors of 10⁻⁷ and 4 × 10⁻⁶ respectively and adds a syndrome cycle per teleportation. We have not independently simulated the logical CNOTs. Handoff to Elizabeth: the next comparison runs many such rotations and includes the hardware that supplies their resource states."]
]);

section("Elizabeth","System reconstruction",[
 ["account","ledger","Why 896 memory atoms become 1,904 system atoms",
  "The memory count covers one 64-logical register. The one-factory system model provisions <mark>two simultaneous bicycle instances</mark> and a shared factory, with ancilla space included.",
  "Modeled · one factory","Team end-to-end reconstruction · Ismail et al., App. D.5","factories",
  "Each instance contributes 448 data atoms for memory and half a 56-data-atom factory, or 28. Doubling for check ancillas and doubling for parallel instances gives 1,904. Surface uses one instance, 64 × 81 data atoms and 81 factory data atoms. Doubling gives 10,530. Its equal-data-and-ancilla approximation uses 162 atoms per patch while the exact circuit count is 161."],
 ["factory","chart","Factories exchange atoms for throughput",
  "At the 73-step Ising benchmark, increasing bicycle factories from one to sixteen raises the footprint from 1,904 to 3,584 atoms and reduces modeled time per shot from 103.3 to 7.1 seconds.",
  "Modeled · paper-derived inputs","Team factory sweep · Ismail et al., Fig. 5 and App. D.5","factories",
  "Per-shot time is throughput-normalized across the two bicycle instances. We use the paper’s rotation fits, assumed factory sizes and slots, one cycle per Clifford layer and zero extra shift cycles. The paper gives 8–116 seconds across the same bicycle footprint. These totals apply at T* = 2/(zJ), distinct from the abstract’s longer evolution."],
 ["budget","data","Where the circuit-error reconstruction differs",
  "The probability of at least one modeled gate failure is <mark>0.424 for bicycle and 0.530 for surface</mark>. The surface value is seven percentage points above the paper’s main-text estimate.",
  "Modeled · independent gate failures","Team error budget · Ismail et al., §III and App. D.3","budget",
  "The rotation and Clifford columns accumulate each gate class separately. Combine their survival probabilities. The Trotter approximation bound is a separate mathematical error budget of 0.01 and is excluded here. Both reconstructions reuse paper-derived inputs. The surface Clifford contribution is appreciable and results are sensitive to how logical Clifford errors are charged. That sensitivity does not establish the cause of the discrepancy. No full noisy Ising trajectory or transport experiment was run. Handoff to Adrian: which conclusions survive these assumptions?"]
]);
section("Adrian","Conclusion",[
 ["conclusions","data","Does the bicycle-chain code improve STAR?",
  "At the selected configurations, the bicycle chain cuts the atom footprint and reproduces the paper’s magic-state coefficient closely. <u>Matched memory reliability and physical transport cost remain open.</u>",
  "Synthesis · component reproduction and conditional system model","Team hardware, preparation, decoder and RUS results · Ismail et al., Fig. 5","resources",
  "Read the architectural trade-off across the rows. Eight logicals per block buy an 11.5-fold memory saving. Assumed timing cuts the per-round atom-time saving to 5.75-fold. The fitted resource states look promising, but the serial gate takes comparable milliseconds, and the smaller bicycle memory pilot cannot rank the full STAR blocks at matched reliability. This is a component-level numerical reproduction and a conditional end-to-end reconstruction. Stop here for questions. The index gives access to backup calculations and the final references page."]
]);

section("Harman","Backup · workload and codes",[
 ["gatecount","ledger","Counting gates at the Figure 5 operating point","The periodic lattice has 64 field terms and 128 bond terms. Adjacent half-field steps merge, leaving 74 field layers and 73 bond layers.","Analytical","Team TFIM compiler · Ismail et al., App. D.2","tfim","Each bond needs one Z rotation and two CNOTs. Each field term needs one Z rotation and two Hadamards. The 73-step bound is 0.010008 with budget 0.01. A 0.1% relative tolerance reproduces 73 and a strict threshold gives 74."],
 ["surfaceCheck","data","Surface preparation with and without idle noise","At θ = 0, preparation acceptance isolates initialization. The paper’s fit falls between the two simulated idle settings at all four distances.","Simulated · initialization","Team surface preparation · 20,000 shots per setting, seed 23","surfaceStar","Run estimate_p_init(d, 0.001, 20000, 23, idle) with idle equal to zero or p. The analytic middle column is exp(−5 × 3d² × p). Harman implemented and tested the surface version of Figure 11."]
]);
section("Epameinondas","Backup · code validation",[
 ["distanceCheck","compare","An exhaustive check on [[42,6,6]]","Enumerating physical supports found the first nontrivial logical operators at weight six in the smaller bicycle memory block.","Analytical · exhaustive enumeration","Team bicycle-chain code construction","code","The self-dual check matrices give equal X and Z distances. The larger [[56,8,6]] STAR block has rank 24 for each check matrix and therefore k = 56 − 24 − 24 = 8. The exhaustive counts displayed here apply only to the 42-data-qubit block."]
]);
section("Adrian","Backup · memory evidence",[
 ["crossCheck","compare","Two independent surface sweeps","At d = 7, p = 0.001 and 21 rounds, the Z-memory runs agree within their nominal uncertainty. Twelve configurations were shared across both sweeps.","Simulated · Monte Carlo","Adrian’s independent run · Elizabeth’s primary sweep","cross","All twelve pairs of 95% intervals overlap. The runs use different sampling seeds and grids. The project retains the two CSVs separately to preserve independence."],
 ["bound","ledger","A zero count still has an upper bound","A two-sided 95% Wilson interval on block failures gives the fixed-shot Z pilot an upper endpoint of 5.92 per million logical-qubit rounds.","Statistical calculation","Team fixed-shot bicycle pilot · Wilson score interval","pilot","The block failure count is zero out of 6,000. First bound the block-level probability, then divide both endpoints by kR = 108. For the surface runs and interim checkpoint the intervals are nominal because sampling uses stopping rules or interim inspection."],
 ["costCurve","chart","Which error-versus-atoms points were measured?","Surface distances 3–7 use the sum of sampled X and Z rates. The d = 9 point is extrapolated. The bicycle point is a paper input from the project model.","Mixed · simulated, fitted and paper input","Team proposal-goal comparison · p = 0.001","goals","The plotted bicycle reference of 10⁻⁷ is imported from Appendix C.4 and is used for the CNOT gadget in the RUS model. Treat it as a reference assumption, not a measured bicycle-memory rate or proof of an equal-reliability advantage."],
 ["encoding","chart","How much storage survives ancilla accounting?","Across these code sizes, the number of logical qubits per physical atom includes both data and check ancillas. This differs from the data-only rate k/n on the code comparison slide.","Analytical","Team encoding-efficiency comparison · proposal goal 2","goals","For [[56,8,6]], eight logicals over 112 total atoms gives 0.0714, compared with 8/56 = 0.1429 over data alone. The plotted distance-six bicycle codes coincide at this resolution."]
]);
section("Epameinondas","Backup · estimation and retries",[
 ["conditional","ledger","The fidelity estimator’s denominator","Condition on successful state preparation and the retained teleportation branch before estimating the probability of an unexpected logical X outcome.","Statistical calculation","Team Figure 10 estimator · Ismail et al., App. C.2","estimate","Including rejected preparations would mix a yield measurement into a state-quality measurement. In the ideal cancellation branch the decoded Z outcome is +1 and X should be +1."],
 ["retrycost","ledger","Expected cost of repeat-until-success","Level j is reached with probability 2⁻ʲ. A resource with acceptance sⱼ takes 1/sⱼ attempts on average. Weight each level’s preparation and teleportation cost by its chance of being reached.","Analytical · modeled cycle cost","Team RUS calculation · Ismail et al., App. C.4","rus","The ideal infinite sign ladder has expected depth two. The implementation folds free Clifford endpoints, so the cost sum runs over levels requiring injection. This is a conditional gate-time calculation."]
]);
section("All five presenters","Sources",[
 ["references","references","References","The paper, the team’s circuit implementations, measured counts and the assumptions behind the system reconstruction.","Sources","Team reproduction · December 2026","paper","Each slide includes a visible source and a link to the detailed evidence. The immutable bicycle CSV is the exact input to the provisional table."]
]);
