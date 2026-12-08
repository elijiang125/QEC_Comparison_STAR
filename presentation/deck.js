const stage = document.querySelector("#stage");
const panel = document.querySelector("#panel");
const panelBody = document.querySelector("#panel-body");
const button = id => document.getElementById(id);
let active = -1;
let panelMode = "";
let still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function slideNumber() {
  const match = location.hash.match(/^#(\d+)$/);
  return match ? Math.max(0, Math.min(slides.length-1, Number(match[1])-1)) : 0;
}
function number(n) { return String(n).padStart(2,"0"); }

function show(index) {
  if(index<0 || index>=slides.length || index===active)return;
  const slide=slides[index],article=document.createElement("article");
  active=index;
  article.className="current sheet "+slide.layout;
  article.dataset.scene=slide.scene;
  article.setAttribute("aria-labelledby","title-"+index);
  article.innerHTML=`<header><div class="mast"><span>${slide.section}</span><span>${number(index+1)} / ${number(slides.length)}</span></div>
    <h1 id="title-${index}" class="page-title">${slide.title}</h1></header>
    <p class="lead">${slide.lead}</p><section class="scene" aria-label="${slide.title}">${scenes[slide.scene]()}</section>
    <div class="page-foot"><p class="caption"><b>${slide.evidence}</b> · <a href="${slide.source[1]}" target="_blank" rel="noopener">${slide.citation}</a></p></div>`;
  stage.replaceChildren(article);
  const scene=article.querySelector(".scene");
  const replay=document.createElement("button");
  replay.className="replay";replay.textContent="Replay figure";
  replay.onclick=()=>{
    // Restart even finished CSS animations, keeping the presenter's selected settings.
    scene.classList.add("reset-motion");
    void scene.offsetWidth;
    scene.classList.remove("reset-motion");
  };
  (article.querySelector(".design-credit") || article.querySelector(".page-foot")).append(replay);
  if(slide.scene==="sweep")scene.addEventListener("click",e=>{
    const choice=e.target.closest("button[data-memory]");
    if(!choice)return;
    for(const item of scene.querySelectorAll("[data-memory]"))item.setAttribute("aria-pressed",String(item===choice));
    scene.querySelector(".memory-result").innerHTML=memoryEvidence(Number(choice.dataset.memory));
  });
  const instrument=article.querySelector("[data-instrument]");
  if(instrument)instrument.addEventListener("click",e=>{
    const choice=e.target.closest("button[data-value]");
    if(!choice)return;
    for(const b of instrument.querySelectorAll("button")) b.setAttribute("aria-pressed",String(b===choice));
    instrument.querySelector(".instrument-result").innerHTML=instrumentResult(instrument.dataset.instrument,Number(choice.dataset.value));
  });
  if(slide.scene==="ladder")article.querySelector(".scene").addEventListener("click",e=>{
    const action=e.target.closest("[data-sign]");
    if(!action)return;
    const walk=action.closest(".sign-walk");
    const next=action.dataset.sign==="reset"?0:Math.min(3,Number(walk.dataset.stage)+1);
    walk.outerHTML=signWalk(next);
    article.querySelector(next===3?'[data-sign="reset"]':'[data-sign="next"]').focus();
  });
  button("prev").disabled=index===0;
  button("next").disabled=index===slides.length-1;
  button("counter").textContent=number(index+1)+" / "+number(slides.length);
  button("speaker").textContent=slide.speaker;
  document.title=slide.title+" — Building STAR";
}
function go(index) {
  if(index>=0 && index<slides.length && index!==active){location.hash=String(index+1);show(index);}
}
function overlay(mode) {
  if(panel.open && mode===panelMode){panel.close();return;}
  panelMode=mode;
  const s=slides[active];
  if(mode==="index") {
    button("panel-title").textContent="Slide index";
    panelBody.innerHTML="<ol>"+slides.map((s,i)=>`<li><button data-jump="${i}">${number(i+1)} &nbsp;${s.title} <small>· ${s.speaker}</small></button></li>`).join("")+"</ol>";
    panelBody.querySelectorAll("[data-jump]").forEach(b=>b.onclick=()=>{panel.close();go(Number(b.dataset.jump));});
  } else {
    button("panel-title").textContent=s.speaker+" · speaker notes";
    panelBody.innerHTML=`<p>${s.notes}</p><div class="sources"><a href="${s.source[1]}" target="_blank" rel="noopener">${s.source[0]} ↗</a><a href="https://arxiv.org/html/2606.25011v1" target="_blank" rel="noopener">Primary paper ↗</a></div>`;
  }
  if(!panel.open)panel.showModal();
}
function setMotion() {
  document.body.classList.toggle("still",still);
  button("motion").textContent=still?"Enable motion":"Pause motion";
  button("motion").setAttribute("aria-pressed",String(still));
}
async function fullscreen() {
  try {
    if(document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { /* The deck remains usable in browsers that restrict fullscreen. */ }
}
button("next").onclick=()=>go(active+1);
button("prev").onclick=()=>go(active-1);
button("index").onclick=()=>overlay("index");
button("notes").onclick=()=>overlay("notes");
button("motion").onclick=()=>{still=!still;setMotion();};
button("close").onclick=()=>panel.close();
button("full").onclick=fullscreen;
window.addEventListener("hashchange",()=>show(slideNumber()));
window.addEventListener("keydown",e=>{
  if(e.altKey||e.metaKey||e.ctrlKey||panel.open)return;
  if(e.key===" " && document.activeElement?.tagName==="BUTTON")return;
  switch(e.key.toLowerCase()){
    case "arrowright":case "pagedown":case " ":go(active+1);break;
    case "arrowleft":case "pageup":go(active-1);break;
    case "home":go(0);break;
    case "end":go(slides.length-1);break;
    case "i":case "n":overlay(e.key.toLowerCase()==="i"?"index":"notes");break;
    case "m":button("motion").click();break;
    case "f":fullscreen();break;
    default:return;
  }
  e.preventDefault();
});
let touchStart=null;
stage.addEventListener("touchstart",e=>{touchStart=e.touches.length===1?[e.touches[0].clientX,e.touches[0].clientY]:null;},{passive:true});
stage.addEventListener("touchend",e=>{
  if(!touchStart || !e.changedTouches.length)return;
  const dx=e.changedTouches[0].clientX-touchStart[0],dy=e.changedTouches[0].clientY-touchStart[1];
  if(Math.abs(dx)>65 && Math.abs(dx)>1.7*Math.abs(dy))go(active+(dx<0?1:-1));
  touchStart=null;
},{passive:true});
setMotion();show(slideNumber());
