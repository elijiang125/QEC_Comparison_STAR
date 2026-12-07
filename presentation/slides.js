// In speaking order. Each figure key names a drawing in figures.js or an exported plot.
const slides = [
  {
    section: "Opening", speaker: "Harman", title: "Building STAR",
    heading: "How much quantum hardware does a small rotation need?",
    body: "An 8 × 8 spin lattice needs thousands of small rotations. We put two quantum error-correcting codes underneath the same STAR protocol and follow the cost from a single check to the full circuit.",
    fig: "stack", label: "Anatomy of a STAR computation",
    takeaway: "Rotated surface code and bicycle-chain qLDPC on neutral atoms.",
    notes: "Open with the question: if two machines execute the same spin dynamics, why would one need thousands fewer atoms? STAR stands for Space-Time efficient Analog Rotation. The layers in the drawing are conceptual. Harman covers the workload and codes, Udaya the hardware, Adrian the memory experiments, Elizabeth state preparation, and Epameinondas fidelity and teleportation.",
    source: ["Ismail et al. · Sections II–III","https://arxiv.org/html/2606.25011v1"]
  },
  {
    section:"Workload",speaker:"Harman",title:"A lattice of small rotations",
    heading:"One spin per site. One interaction per bond.",
    body:"The transverse field rotates each spin about X. The Ising coupling rotates neighboring pairs about ZZ. A second-order Trotter step alternates these layers across the periodic square lattice.",
    fig:"lattice",label:"Periodic 8 × 8 transverse-field Ising model",
    takeaway:"At the paper’s 73-step point we count 14,080 rotations and 28,160 Clifford gates.",
    notes:"The Hamiltonian is H = −g ΣXᵢ − J ΣZᵢZⱼ with J = g = 1. The 64 sites have 128 distinct periodic bonds. Hadamards convert an X rotation into a Z rotation; a pair of CNOTs does the same for a ZZ rotation. The two rotation angles are 0.00685 and 0.01370 radians. Strict application of the printed Trotter budget gives 74 steps. The paper’s point follows with 0.1% relative tolerance.",
    source:["Gate count · tfim.py","../src/qec_star/magic_states/tfim.py"]
  },
  {
    section:"Code construction",speaker:"Harman",title:"Why a bicycle chain?",
    heading:"A lattice translation can act directly on stored information.",
    body:"On each half of the bicycle block, a whole row supports one logical qubit. A cyclic shift permutes the rows while preserving the checks. Disjoint rows also let several rotation states be prepared together.",
    fig:"rows",label:"Row supports in a [[56,8,6]] bicycle chain",
    takeaway:"The 4 × 7 layout has two halves, eight logical rows, and weight-eight checks.",
    notes:"The code is a self-dual CSS construction with Hx = Hz = [A | Aᵀ]. Each row has seven data atoms. The shift along the four-row direction preserves the stabilizer row space; shifting along the row fixes that logical. Array translations in the proposed neutral-atom layout implement the permutations. Surface patches provide the local-check baseline. Parallel preparation still pays the acceptance cost when more rows rotate.",
    source:["Logical supports and shifts · construction checks","../notes/02-bicycle-chain-findings.md"]
  },
  {
    section:"Hardware",speaker:"Udaya",title:"What one block buys",
    heading:"Count the check ancillas alongside the data atoms.",
    body:"A distance-nine surface patch stores one logical qubit. A distance-six bicycle block spreads eight across the same set of checks. Each round needs twice as many entangling layers on the bicycle block.",
    fig:"block",label:"Memory hardware per allocated block",
    takeaway:"Full-block cost is 161 atoms per logical for surface and 14 for bicycle.",
    notes:"The [[56,8,6]] notation counts data atoms, encoded qubits, and distance. The surface patch contains 81 data and 80 check ancillas; bicycle contains 56 of each. Four and eight gate layers give assumed cycle times of 1 and 2 milliseconds in the paper. Spare atoms, routing lanes, factories and atom replacement are outside this memory count. Distances are the paper’s chosen operating points.",
    source:["Block accounting · hardware/resources.py","../src/qec_star/hardware/resources.py"]
  },
  {
    section:"Hardware",speaker:"Udaya",title:"Inside a syndrome round",
    heading:"Lift away the readout to see what the checks touch.",
    body:"A check ancilla interacts with several neighboring data atoms. Measuring it reveals their joint parity while the encoded data stay in the array. Comparing the result across rounds exposes changes.",
    fig:"anatomy",label:"One four-body surface check · exploded schematic",
    takeaway:"The layers separate operations in time. One ancilla reads the parity of four data atoms.",
    notes:"Let the cover lift and the labels settle before speaking. The four atoms represent one interior surface-code stabilizer and the central dot represents its check ancilla. The drawing separates interaction, measurement and data to make their roles visible. The layers are conceptual; we are not proposing a vertical stack of atoms or four simultaneous CNOTs. Boundary checks can have lower weight.",
    source:["Surface syndrome circuit","../src/qec_star/qec_codes/surface.py"]
  },
  {
    section:"Hardware",speaker:"Udaya",title:"Where faults enter",
    heading:"Two-qubit gates dominate the bicycle fault budget.",
    body:"At physical error probability p = 0.001, we apply depolarizing noise to preparations and gates, flip readout bits, and charge idle atoms during entangling layers. Every bicycle atom participates in each such layer.",
    fig:"faults",label:"Expected physical faults per logical qubit per round",
    takeaway:"Doubling only two-qubit noise raises expected faults by 56% for surface and 80% for bicycle.",
    notes:"Read each column in the figure as a location count divided by the encoded capacity and multiplied by p. The comparison is loss-free and excludes transport noise. Readout and preparation total 0.160 for surface and 0.014 for bicycle. Duration-dependent dephasing is a separate sensitivity scenario. Physical fault counts alone cannot establish logical reliability.",
    source:["Circuit census · analytic.json","../docs/udaya/figures/analytic.json"]
  },
  {
    section:"Memory",speaker:"Adrian",title:"From syndromes to error rates",
    heading:"A shot fails if any encoded observable comes back wrong.",
    body:"Prepare X or Z memory, repeat the syndrome checks for three times the code distance, then read out. PyMatching decodes the surface circuits; Tesseract with beam 5 decodes the bicycle circuit.",
    fig:"syndrome",label:"Detector history across repeated rounds",
    takeaway:"Reported rate = failing shots ÷ (retained shots × logical qubits × rounds).",
    notes:"A detector compares measurements that agree without faults. The diagram shows example detection events, not a sampled shot. Each basis is a separate experiment. The bicycle [[42,6,6]] memory has six logicals and 18 rounds, so divide the block failure fraction by 108. This normalization is the project’s small-error metric. The memory decoder uses the time history; joint MLE later in the talk handles final readouts in the fidelity experiment.",
    source:["Memory pipeline · simulate.py","../src/qec_star/simulation/simulate.py"]
  },
  {
    section:"Memory",speaker:"Adrian",title:"Distance suppresses memory errors",
    heading:"Two independent surface runs tell the same story.",
    body:"At p = 0.001, the Z-memory rate falls from 2.92 × 10⁻⁴ at distance three to 1.37 × 10⁻⁶ at distance seven. Adrian’s independent distance-seven estimate is 1.32 × 10⁻⁶.",
    fig:"memory",label:"Surface memory · PyMatching · nominal 95% Wilson intervals",
    takeaway:"The two runs’ intervals overlap at all 12 shared configurations.",
    notes:"The graph uses Elizabeth’s primary data, with X and Z shown separately and small horizontal offsets for visibility. Each point has about 100 failures. Adrian’s Windows run is a cross-check and is not pooled. The intervals are nominal because collection stops on a target failure count. A distance-nine value at p = 0.001 in the goals analysis is extrapolated from higher p.",
    source:["Independent run and comparison","../results/adrian/README.md"]
  },
  {
    section:"Memory",speaker:"Adrian",title:"The bicycle measurement",
    heading:"Rare failures set the sampling time.",
    body:"The fixed-shot pilot at p = 0.001 saw one X failure and zero Z failures in 6,000 shots per basis. The follow-up measures two higher noise levels on the same six-logical block.",
    fig:"sweep",label:"[[42,6,6]] memory · failures / shots",
    takeaway:"A zero count still has a nonzero upper bound. The pilot cannot rank the two memories.",
    notes:"Udaya’s Mac runs the team’s four requested cells on 12 workers, stopping each at 20 failures or one million shots. The dated snapshot is deliberately frozen for reproducibility. The earlier Z pilot’s two-sided Wilson upper bound is about 5.9 × 10⁻⁶ per logical per round. The 42-data memory block and the 56-data STAR block have the same full-block rate and different capacities. A matched-reliability resource comparison remains open.",
    source:["Fixed-shot pilot · archived measurements","../results/udaya/validation_tesseract.jsonl"]
  },
  {
    section:"State preparation",speaker:"Elizabeth",title:"Making the rotation state",
    heading:"A small logical angle comes from a few physical Pauli rotations.",
    body:"Prepare logical |+⟩ and correct its initial syndrome. Split a logical Z string into M groups, rotate each group, then measure the stabilizers. Keep the attempts that pass the syndrome checks.",
    fig:"tmr",label:"Transversal multi-rotation · three groups on one logical row",
    takeaway:"The physical angle θ★ is chosen so that |tan(θ/2)| = tan(θ★/2)ᴹ.",
    notes:"For the seven-site row we illustrate a 3 + 2 + 2 partition. Each grouped rotation is compiled into a CNOT ladder, an RZ, and its inverse ladder. Clifft samples non-Clifford rotations in the team’s Figure 11 preparation. Acceptance for N simultaneous rotations factors as p_init times p_TMR raised to N. Failed attempts must be repeated.",
    source:["Figure 11 preparation circuit","../src/qec_star/magic_states/resource_state_preparation.py"]
  },
  {
    section:"State preparation",speaker:"Elizabeth",title:"How often is preparation accepted?",
    heading:"Preparation quality and preparation yield are separate measurements.",
    body:"At p = 0.001, the fitted initialization factor is 0.426 for bicycle and 0.326 for surface. The angle-dependent projection cost further reduces the probability of accepting a full attempt.",
    fig:"accept",label:"Initialization and one-rotation preparation yield",
    takeaway:"At θ = π/16 and M = 3, the model gives 0.120 versus 0.062 accepted states per syndrome cycle.",
    notes:"The yield row is for one rotated logical and uses two cycles per bicycle attempt and three per surface attempt. The p_init estimates factor out p_TMR. With two parallel bicycle rotations the reported yield is 0.136 states per cycle; with all eight it falls to 0.018 because all must pass together. Harman’s independent surface check also confirmed the noiseless angle convention.",
    source:["Acceptance fits and parallel yield","../docs/magic_states/figures/surface_comparison.md"]
  },
  {
    section:"Fidelity estimation",speaker:"Epameinondas",title:"Measuring the rotation error",
    heading:"Use an ideal partner block to cancel the intended rotation.",
    body:"Pair the noisy prepared state with the opposite ideal rotation. Apply a transversal CNOT, read one block in X and one in Z, then decode both readouts. The cancellation branch turns residual rotation error into a count.",
    fig:"estimator",label:"Teleportation-based fidelity estimator · Fig. 10",
    takeaway:"Infidelity estimate = Xₗ = −1 outcomes among the retained Zₗ = +1 outcomes.",
    notes:"The state, TMR and syndrome projection on block A are noisy. The partner block, verification CNOT and readout are ideal in this estimator. Discard the branch where the angles add. Joint MLE solves a minimum-weight Pauli problem across both readouts, so a Y error is charged once. This verification CNOT and the noisy teleportation CNOT assumed in the gate cost are distinct.",
    source:["Figure 10 estimator · fidelity_estimator.py","../src/qec_star/magic_states/fidelity_estimator.py"]
  },
  {
    section:"Fidelity estimation",speaker:"Epameinondas",title:"What changed with joint decoding?",
    heading:"The bicycle fit moves close to the paper’s value.",
    body:"With three partitions, we fit the small-angle infidelity to ε = C(3) p |θ|⁴ᐟ³. Re-decoding the same shots lowers the fitted bicycle coefficient from 0.81 to 0.67. The surface coefficient changes only slightly.",
    fig:"fit",label:"Fitted C(3) · fixed exponent · the same shots per decoder",
    takeaway:"The surface joint-MLE fit is 0.89 against the paper’s 0.79. The residual gap is unresolved.",
    notes:"BP+OSD, separate MLE and joint MLE are applied to identical seeded shots within each code in the decoder comparison. At M = 3 the bicycle error counts are 219, 183 and 182 respectively, and the surface counts are 203, 203 and 202. A circuit difference is a hypothesis for the remaining surface gap. We have not established its cause.",
    source:["Matched-shot decoder comparison","../docs/magic_states/figures/decoder_comparison.md"]
  },
  {
    section:"Teleportation",speaker:"Epameinondas",title:"When the rotation has the wrong sign",
    heading:"One more injection can correct the sign.",
    body:"Teleporting a prepared state applies either +θ or −θ with equal probability. After −θ, request a 2θ correction. Another wrong sign leads to a 4θ request. Each extra level is reached half as often.",
    fig:"ladder",label:"Repeat-until-success ladder · before Clifford folding",
    takeaway:"One logical rotation visits two levels on average in the ideal untruncated sign ladder.",
    notes:"Wrong-sign compensation works because −θ + 2θ = θ. The implementation folds each requested angle onto free Clifford rotations. Bicycle folds by π, surface by π/2 and charges the transversal S error where appropriate. The probability of reaching level j is 2⁻ʲ. Eight logical ladders running together have an expected maximum depth of 4.42 levels.",
    source:["Repeat-until-success gate model","../src/qec_star/magic_states/rus.py"]
  },
  {
    section:"Gate comparison",speaker:"Harman",title:"The cost of one small rotation",
    heading:"Fewer cycles can still mean comparable wall time.",
    body:"At θ = 0.01 radians and p = 0.001, the bicycle gate has lower estimated error and uses 13.2 syndrome cycles. Each of those cycles takes twice as long in the hardware model.",
    fig:"gate",label:"Expected RZ cost using the team’s joint-MLE fits",
    takeaway:"Converting cycles to time gives 26.4 ms for bicycle and 24.0 ms for surface.",
    notes:"These are model expectations, not direct hardware measurements. Teleportation CNOT errors come from the paper: 10⁻⁷ bicycle and 4 × 10⁻⁶ surface. We assume one extra syndrome cycle per teleportation. The resulting small-angle error floors are about 2 × 10⁻⁷ and 8 × 10⁻⁶. Noisy teleportation gates would need separate validation.",
    source:["Gate estimates and assumptions","../docs/magic_states/figures/rus_summary.md"]
  },
  {
    section:"System resources",speaker:"Udaya",title:"From memory to a full STAR machine",
    heading:"Factories spend atoms to buy rotation throughput.",
    body:"Memory alone takes 896 bicycle atoms or 10,304 surface atoms for 64 logical qubits. The full Ising calculation adds rotation factories. The bicycle design also runs two instances side by side.",
    fig:"factory",label:"8 × 8 Ising workload · estimated factory trade-off",
    takeaway:"The bicycle model spans 1,904–3,584 atoms and 7.1–103.3 seconds per shot. The paper reports 8–116 seconds.",
    notes:"The resource sweep uses paper rotation fits, assumed factory sizes, one cycle per Clifford layer and zero added shift cycles. A bicycle factory shares four slots per instance; a surface factory has one. Time per shot is throughput-normalized across the two bicycle instances. Full-system endpoint footprint ratios are 5.53× at one factory per architecture and 5.79× at full provisioning. The memory-only 11.5× space ratio becomes 5.75× in atom-seconds per syndrome round under the assumed times.",
    source:["End-to-end factory sweep","../src/qec_star/magic_states/end_to_end.py"]
  },
  {
    section:"Conclusions",speaker:"Adrian",title:"What survives at circuit scale?",
    heading:"Bicycle STAR saves atoms in this workload. The error budget is a harder test.",
    body:"Combining 14,080 rotation errors and 28,160 Clifford errors gives a bicycle circuit error of 0.424 using paper fits. The surface estimate is 0.530. The paper reports 0.43 and 0.46 in its main text.",
    fig:"budget",label:"Modeled failure probability · independent gate errors",
    takeaway:"The next checks are matched memory reliability, the surface injection fit, and transport and loss on hardware.",
    notes:"Conclude that the most robust result is the exact storage advantage at the named code sizes, followed by the close bicycle injection fit. Gate failure probabilities combine as 1 − product(1 − pᵢ). The full resource projection depends on hardware cycle times, factories, logical Clifford errors and parallelism. Fermi–Hubbard is also benchmarked in the paper; our reconstructed gate counts and factory sweep here are for TFIM. Invite questions about which assumptions would change the comparison.",
    source:["Algorithm error budget · error_budget.py","../src/qec_star/magic_states/error_budget.py"]
  }
];
