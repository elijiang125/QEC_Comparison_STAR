# Building STAR

[Live presentation](https://app.udsy.com/building-star/) · [Live PDF](https://app.udsy.com/building-star/Building_STAR.pdf)

Push presentation edits to the team’s `slide` branch. The **Publish STAR slides** GitHub Actions workflow rebuilds the deck and publishes it to GitHub Pages. The [deployed revision](https://app.udsy.com/building-star/revision.txt) identifies the source commit. Refresh an open presentation after deployment to load the updated version.

Open [Building_STAR.html](Building_STAR.html) in a browser to present. This single file includes the figures, fonts, animations and speaker notes and works offline. The links in the notes point to the underlying project files and primary paper. The editable version starts at [index.html](index.html).

Use ← and → to navigate, **F** for fullscreen, **I** for the index, **N** for notes, and **M** to pause motion. The first view respects the device’s reduced-motion preference. On a phone, swipe horizontally or use the arrows. **Replay figure** repeats the current animation and retains the selected register size, noise comparison or retry step. The plot traces follow exported data paths while the measured points and uncertainty intervals remain visible.

## Speaking order

The main talk ends on slide 28. Slides 29–37 are backups for questions, and slide 38 lists references. The [static PDF](Building_STAR.pdf) covers all 38 slides and shows all allocation, cycle-time and preparation choices together. The footer on each results slide identifies the evidence and links to its source.

| Slides | Speaker | Question to answer | Handoff |
|---|---|---|---|
| 1–7 | Harman | Why does this Hamiltonian favor STAR and a shiftable code? | What happens when we count every atom needed for error correction? |
| 8–12 | Udaya | What do the selected codes cost in atoms, faults and time? | Fewer atoms buy space. How much reliability do they buy? |
| 13–16 | Adrian | What do decoded memory shots establish? | A computation also needs usable rotation states. |
| 17–20 | Elizabeth | How many rotation states survive preparation? | How close are the survivors to the target? |
| 21–24 | Epameinondas | How do state infidelity and retries affect a gate? | How many factories does the whole workload require? |
| 25–27 | Elizabeth | What does the conditional Ising reconstruction predict? | Which conclusions survive its assumptions? |
| 28 | Adrian | What was reproduced, what differed and what is still open? | Take questions. Use the index for backup material. |

On slide 8, compare one and 64 logical qubits. On slide 12, compare the 2× timing assumption with the 11.5× break-even point. On slide 16, select either physical noise level to compare bicycle and surface d = 7 with their nominal intervals. On slide 20, compare one, two and eight rotated rows. On slide 23, advance through two wrong signs and one correction. Presenter notes credit the team’s implementations and include rehearsal cues.

## Evidence and reproducibility

- The team’s surface circuit and STAR preparation checks are in `ffe4e2f` and `274eb53` (Harman). The hardware integration and validation are in `8dd53a5` and `6baa25a` (Udaya).
- The injection circuit, workload model and primary surface sweep are in `9e068ac`, `edc3872` and `d2ac475` (Elizabeth). The bicycle code, fidelity estimator, joint decoding and RUS model are in `b1e49d2`, `a1251fb`, `8bfa5cc` and `d04f499` (Epameinondas).
- The simulation pipeline, Tesseract option and independent surface run are in `c18d7f9`, `aa8b758` and `79df6b4` (Adrian). Slide 14 shows Elizabeth’s primary curves. Slide 32 compares the runs.
- Slide 16 uses the [archived raw bicycle batches](data/bicycle-20261207T233216-0500.csv) from Udaya’s Mac. The Tesseract beam-5 run uses the merged simulation code at `79df6b4`, three times the distance in rounds, two bases and two physical noise levels. All four settings reached the stopping target. [Memory report on main](https://github.com/elijiang125/QEC_Comparison_STAR/blob/4920c7e1a8aca953cffbf1fb2e2edda727380e88/docs/udaya/presentation/memory/README.md) [checkpoint.js](checkpoint.js) records the exact source commit, checksum, event counts and normalized Wilson intervals. To reproduce the run, use the command below with a fresh output path for independent samples.

```sh
python -m qec_star.simulation.simulate run --bicycle 3x7 --bicycle-decoder tesseract --p 1.8e-3 3.2e-3 --max-errors 20 --workers 12 --out new-bicycle.csv
```

Slide 22 plots joint-MLE shot counts at five angles from [the decoder sweep](../results/magic_states/decoders.jsonl). Points carry Wilson intervals. The table gives approximate 95% Poisson counting intervals on the coefficient, conditional on retained-shot exposure, the fixed 4/3 exponent and the fitted form. The relative differences on screen use the displayed rounded coefficients. The intervals exclude model uncertainty.

## Rebuild

Edit [slide text and sources](slides.js), [figures](figures.js) and [TeX equations](equations.txt). The refresh reads the most recent timestamped, committed CSV in `presentation/data/`. To publish a newer checkpoint, save complete CSV records with the same timestamp convention and commit the file first so the citation resolves to immutable data. The final archived CSV matches the completed run on main byte for byte.

```sh
.venv/bin/python presentation/render_math.py
.venv/bin/python presentation/refresh_figures.py
python3 presentation/package.py
.venv/bin/python presentation/export_pdf.py
```

Math rendering uses latex2mathml. PDF export uses Playwright, installed Chrome and Poppler’s pdfunite. The PDF preserves selectable text, completed figures, presenter names and scientific citations.

## Reference motion

The visual reference is Dan Hollick’s [Making Software](https://www.makingsoftware.com/). The live homepage, a chapter, and the public [login illustration](https://www.makingsoftware.com/log-in?redirect=%2Fprofile) were inspected on December 7, 2026. REA captured the page structure and shipped scripts from an isolated Chrome instance. Browser inspection supplied the per-element timing, transform values and rendered frames. The lecture drawings depict the team’s own code and experiments.

| Reference element | Observed behavior | Lecture application |
|---|---|---|
| Paragraphs | 500 ms opacity, mask and four-pixel blur reveal. Successive paragraphs start 150 ms apart. | The revised lecture keeps prose and numerical results visible throughout. Slides switch immediately. |
| FIG_001, floppy disk | SVG groups translate in stages. The first group starts at 1.5 s, others at 2 s. The labels fade in at 3 s. | The opening diagram resolves into three annotated computational layers. |
| FIG_006, CRT | Three SVG paths move their dash offset from +16 to −16 over one second, repeating. Separate 150 ms opacity changes modulate the beam and its gradient. | A scan line travels through the syndrome history and lights the two example detector events. |
| FIG_007, hard drive | A two-second linear revolution runs alongside a three-second eased actuator oscillation of a few degrees. | Two separately timed clock hands visualize the assumed 1 ms and 2 ms syndrome cycles in slow motion. |
| Login mouse | SVG starts the four-second sequence after 0.5 s. Parts hold, separate along the vertical axis, and hold again. Guide lines lengthen and annotation opacity rises. The final state freezes with the pointer away. | An exploded parity-check diagram exposes its ancilla and four data atoms. Replay repeats the sequence on demand. |

The site’s measured paper color is #FBFBFB. Departure Mono sets its technical labels. Its live prose stack uses Arizona and lists EB Garamond as a fallback. This deck uses a local copy of Arizona when installed and bundles EB Garamond and Departure Mono under their included SIL Open Font Licenses.

REA runtime records for the observed homepage DOM and login-page capture were `ev_efd8ed31d2056a7933320944834f4efc22feaa3f9a24301adb3a813a61d12c8a` and `ev_2833fb1fc35f1cdd078c8473674cf2c9aa3003597840bcac9c23b9890880fcf7`.
