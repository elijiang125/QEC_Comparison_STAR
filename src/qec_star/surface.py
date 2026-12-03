"""Moved to qec_star/qec_codes/surface.py. This stub keeps the old path `qec_star.surface` working."""
import sys
from importlib import import_module

_NEW = "qec_star.qec_codes.surface"
if __name__ == "__main__":
    import runpy
    runpy.run_module(_NEW, run_name="__main__")
else:
    sys.modules[__name__] = import_module(_NEW)
