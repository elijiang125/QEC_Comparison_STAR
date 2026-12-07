# Building STAR

Open [Building_STAR.html](Building_STAR.html) in a browser to present. This single file includes the figures, fonts, animations and speaker notes and works offline. The links in the notes point to the underlying project files and primary paper. The editable version starts at [index.html](index.html).

Use ← and → to navigate, **F** for fullscreen, **I** for the index, **N** for notes, and **M** to pause motion. The first view respects the device’s reduced-motion preference. On a phone, swipe horizontally or use the arrows. **Replay** restarts the figure on the current slide.

## Speaking order

| Slides | Speaker | Subject |
|---|---|---|
| 1–3 | Harman | Research question, Ising workload and bicycle-code construction |
| 4–6 | Udaya | Block resources, syndrome extraction and physical noise |
| 7–9 | Adrian | Memory pipeline, surface validation and bicycle measurements |
| 10–11 | Elizabeth | Preparing STAR states and measuring acceptance |
| 12–14 | Epameinondas | Fidelity estimator, decoder comparison and teleportation |
| 15 | Harman | Rotation error, cycles and wall time |
| 16 | Udaya | Full-system footprint and factory throughput |
| 17 | Adrian | Circuit error budget, limitations and conclusions |

## Update the deck

Edit prose, notes and evidence links in [slides.js](slides.js), diagrams in [figures.js](figures.js) and shared typography and motion in [style.css](style.css). Navigation lives in [deck.js](deck.js). From the repository root, run the following to refresh the plots and the packaged file.

```sh
.venv/bin/python presentation/refresh_figures.py
python3 presentation/package.py
```

The memory plot uses the primary surface CSV. The factory plot runs the project’s end-to-end model with its default paper fits. When the bicycle CSV is available, the refresh script records the four accumulated counts and a timestamp in [checkpoint.js](checkpoint.js). The presentation shows this fixed snapshot during a talk. The separate live simulation can keep sampling. The full-system estimates apply to the 8 × 8 transverse-field Ising workload.

## Reference motion

The visual reference is Dan Hollick’s [Making Software](https://www.makingsoftware.com/). The live homepage, a chapter, and the public [login illustration](https://www.makingsoftware.com/log-in?redirect=%2Fprofile) were inspected on December 7, 2026. REA captured the page structure and shipped scripts from an isolated Chrome instance. Browser inspection supplied the per-element timing, transform values and rendered frames. The lecture drawings depict the team’s own code and experiments.

| Reference element | Observed behavior | Lecture application |
|---|---|---|
| Paragraphs | 500 ms opacity, mask and four-pixel blur reveal. Successive paragraphs start 150 ms apart. | Reading order on every slide. The 300 ms directional page change is an adaptation for a deck. |
| FIG_001, floppy disk | SVG groups translate in stages. The first group starts at 1.5 s, others at 2 s. The labels fade in at 3 s. | The opening diagram resolves into three annotated computational layers. |
| FIG_006, CRT | Three SVG paths move their dash offset from +16 to −16 over one second, repeating. Separate 150 ms opacity changes modulate the beam and its gradient. | Moving dashes carry the detector signal. A small event marker uses a restrained opacity change. |
| FIG_007, hard drive | A two-second linear revolution runs alongside a three-second eased actuator oscillation of a few degrees. | The rotation-cost dial layers a rotating arc and a separately timed pointer. The dial is schematic. |
| Login mouse | SVG starts the four-second sequence after 0.5 s. Parts hold, separate along the vertical axis, and hold again. Guide lines lengthen and annotation opacity rises. The final state freezes with the pointer away. | An exploded parity-check diagram exposes its ancilla and four data atoms. Replay repeats the sequence on demand. |

The site’s measured paper color is #FBFBFB. Departure Mono sets its technical labels. Its live prose stack uses Arizona and lists EB Garamond as a fallback. This deck uses a local copy of Arizona when installed and bundles EB Garamond and Departure Mono under their included SIL Open Font Licenses.

REA runtime records for the observed homepage DOM and login-page capture were `ev_efd8ed31d2056a7933320944834f4efc22feaa3f9a24301adb3a813a61d12c8a` and `ev_2833fb1fc35f1cdd078c8473674cf2c9aa3003597840bcac9c23b9890880fcf7`.
