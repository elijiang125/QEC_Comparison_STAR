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

function show(index, replay=false) {
  if (index<0 || index>=slides.length || (index===active && !replay)) return;
  const backwards = index < active;
  const leaving = stage.querySelector(".current");
  stage.querySelectorAll(".leaving").forEach(el=>el.remove());
  if (leaving) {
    leaving.classList.remove("current","enter");
    leaving.classList.add("leaving");
    leaving.inert=true;
    leaving.setAttribute("aria-hidden","true");
    if (replay || still) leaving.remove();
    else setTimeout(()=>leaving.remove(),270);
  }
  document.body.style.setProperty("--step",backwards?"-16px":"16px");
  active=index;
  const s=slides[index], article=document.createElement("article");
  article.className="current sheet enter"+(index===0?" cover":"");
  article.setAttribute("aria-labelledby","title-"+index);
  const team=index===0?'<div class="cover-team">Harman · Udaya · Adrian · Elizabeth · Epameinondas</div>':"";
  article.innerHTML=`<header><div class="mast"><span>STAR FIELD GUIDE / ${s.section}</span><span class="author">${number(index+1)} / ${number(slides.length)} &nbsp;·&nbsp; ${s.speaker}</span></div><div class="rule"></div><h1 id="title-${index}" class="page-title">${s.title}</h1></header>
    <div class="spread"><section class="copy"><h2>${s.heading}</h2><p>${s.body}</p>${team}</section>
    <figure class="plate-wrap"><div class="plate-frame"><span class="figure-code">FIG_${String(index+1).padStart(3,"0")}</span>${drawings[s.fig]()}</div><figcaption class="cap">[ ${s.label} ]</figcaption><button class="replay" aria-label="Replay this figure">Replay</button></figure></div>
    <footer class="folio">${s.takeaway}</footer>`;
  article.querySelector(".replay").addEventListener("click",()=>{
    const frame=article.querySelector(".plate-frame");
    for(const animation of frame.getAnimations({subtree:true})) animation.currentTime=0;
  });
  stage.append(article);
  button("prev").disabled=index===0;
  button("next").disabled=index===slides.length-1;
  button("counter").textContent=number(index+1)+" / "+number(slides.length);
  document.title=s.title+" — Building STAR";
}
function go(index) {
  if(index>=0 && index<slides.length && index!==active) location.hash=String(index+1);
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
