"""Moved to qec_star/magic_states/resource_state_preparation.py. This stub keeps the old path `qec_star.resource_state_preparation` working."""
import sys
from importlib import import_module

_NEW = "qec_star.magic_states.resource_state_preparation"
if __name__ == "__main__":
    import runpy
    runpy.run_module(_NEW, run_name="__main__")
else:
    sys.modules[__name__] = import_module(_NEW)
