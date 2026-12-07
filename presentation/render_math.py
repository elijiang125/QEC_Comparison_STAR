"""Compile editable TeX formulas into offline, browser-native MathML."""
import json
from pathlib import Path
from latex2mathml.converter import convert

here = Path(__file__).resolve().parent
formulas = {}
for line in (here / "equations.txt").read_text().splitlines():
    if line.strip():
        name, expression = line.split(" | ", 1)
        formulas[name] = convert(expression, display="block")
(here / "math.js").write_text("const formulas = " + json.dumps(formulas, indent=2) + ";\n")
