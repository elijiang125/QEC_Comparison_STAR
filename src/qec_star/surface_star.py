"""Moved to qec_star/magic_states/surface_star.py. This stub keeps the old path `qec_star.surface_star` working."""
import sys
from importlib import import_module

_NEW = "qec_star.magic_states.surface_star"
if __name__ == "__main__":
    import runpy
    runpy.run_module(_NEW, run_name="__main__")
else:
    sys.modules[__name__] = import_module(_NEW)
