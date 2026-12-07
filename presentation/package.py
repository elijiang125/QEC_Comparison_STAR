"""Bundle the deck, fonts and plots into one offline HTML file."""
import base64
import html
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
REPOSITORY = "https://github.com/elijiang125/QEC_Comparison_STAR/blob/79df6b4/"

def asset(filename, mime):
    data = (HERE / "assets" / filename).read_bytes()
    return "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")

def build():
    page = (HERE / "index.html").read_text()
    css = (HERE / "style.css").read_text()
    for filename, mime in (("DepartureMono-Regular.woff2", "font/woff2"), ("EBGaramond.ttf", "font/ttf")):
        css = css.replace("assets/" + filename, asset(filename, mime))
    page = page.replace('<link rel="stylesheet" href="style.css">', "<style>" + css + "</style>")
    pattern = r'<script src="([^"]+)" defer></script>'
    scripts = [(HERE / filename).read_text() for filename in re.findall(pattern, page)]
    js = "\n".join(scripts)
    for filename in ("noise-scenarios.svg", "factory-sweep.svg", "surface-memory.svg", "joint-fidelity.svg"):
        js = js.replace("assets/" + filename, asset(filename, "image/svg+xml"))
    for filename in ("sim/curves.png","elizabeth/goal1_error_vs_qubits.png","elizabeth/goal2_rate_vs_distance.png"):
        local_path = "../docs/" + filename
        encoded = base64.b64encode((HERE / local_path).read_bytes()).decode("ascii")
        js = js.replace(local_path, "data:image/png;base64," + encoded)
    js = js.replace('"../docs/', '"' + REPOSITORY + 'docs/').replace('"../src/', '"' + REPOSITORY + 'src/')
    js = js.replace('"../notes/', '"' + REPOSITORY + 'notes/').replace('"../results/', '"' + REPOSITORY + 'results/')
    page = re.sub(pattern, "", page)
    licenses = "\n\n".join(p.read_text() for p in sorted((HERE / "assets").glob("*LICENSE.txt")))
    page = page.replace("</body>", "<template id='font-licenses'>" + html.escape(licenses)
                        + "</template>\n<script>" + js + "</script>\n</body>")
    (HERE / "Building_STAR.html").write_text(page)

if __name__ == "__main__":
    build()
