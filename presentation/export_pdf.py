"""Export the standalone deck in Chrome, preserving text and scientific figures."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1440, 810


def export():
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT},
                                      offline=True, reduced_motion="reduce")
        page = context.new_page()
        page.goto((HERE / "Building_STAR.html").as_uri())
        page.emulate_media(media="screen")
        page.add_style_tag(content="""
            @page {size: 1440px 810px;margin:0}
            html,body{width:1440px;height:810px;overflow:hidden}
            *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
            .controls button,.replay,.sweep-switches,.sign-walk .switches{display:none}
            .sheet{overflow:hidden}
        """)
        page.evaluate("document.fonts.ready")
        pages = []
        for index in range(page.evaluate("slides.length")):
            page.evaluate("i=>show(i)", index)
            page.evaluate("""() => {
                const scene=slides[active].scene;
                if(scene==="ladder"){
                  const walk=document.querySelector('.sign-walk');
                  walk.outerHTML=signWalk(3);
                }
                if(["allocation","yield","spacetime"].includes(scene)){
                  const options=scene==="allocation"?[1,9,32,64]:scene==="spacetime"?[1,2,11.5,15]:[1,2,4,8];
                  const rows=options.map(n=>{
                    const sample=document.createElement('div');
                    sample.innerHTML=instrumentResult(scene,n);
                    const values=Array.from(sample.querySelectorAll('.metric strong'),v=>v.textContent);
                    if(scene==="spacetime")return [n+"×",...values,sample.querySelector('.cycle-outcome').textContent];
                    return [n,...values];
                  });
                  const headings=scene==="allocation"?["Logical qubits","Surface atoms","Bicycle atoms"]:
                    scene==="spacetime"?["Cycle ratio","Surface atom-ms","Bicycle atom-ms","Per-round cost"]:["Rotated rows","Attempt acceptance","States per cycle"];
                  document.querySelector('[data-instrument]').outerHTML=dataTable(headings,rows);
                }
            }""")
            page.locator(".current img").evaluate_all("els=>Promise.all(els.map(e=>e.decode()))")
            page_path = Path(temp) / f"{index:02d}.pdf"
            page.pdf(path=page_path, prefer_css_page_size=True, print_background=True)
            pages.append(page_path)
        browser.close()
        target = Path(temp) / "complete.pdf"
        subprocess.run(["pdfunite", *pages, target], check=True)
        (HERE / "Building_STAR.pdf").write_bytes(target.read_bytes())


if __name__ == "__main__":
    export()
