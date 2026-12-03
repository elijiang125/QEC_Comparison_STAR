"""qec_star: small, readable tools for replicating QuEra's STAR paper.

Layout
------
gf2.py        : linear algebra over GF(2) (bits, with XOR as addition), shared by all.
qec_codes/    : the two codes compared. codes, layout, circuits (bicycle chain)
                and surface (rotated surface code baseline).
magic_states/ : STAR layer. star (injection model) and
                resource_state_preparation (Fig. 11 of App. C).
hardware/     : noise, timing, scenarios and resource accounting.
simulation/   : simulate, the noisy memory sweeps for both codes.

The old flat paths (qec_star.codes, qec_star.surface, qec_star.star, ...)
still work: each is a small stub that points to the module's new home.
"""
