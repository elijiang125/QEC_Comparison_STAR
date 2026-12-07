// Interpolate a real figure contour (or a comparison rule) in viewport coordinates.
// Sampling both shapes by arc length also works when their SVG commands differ.
const svgNS = "http://www.w3.org/2000/svg";
const traceSamples = 52;
let cancelTransform = () => {};

function contour(article) {
  const object=article.querySelector(".scene [data-object]");
  const shape=object?.querySelector(".strong, .signal, polygon, path.guide, .diagram line");
  if(shape?.getTotalLength && shape.getScreenCTM()){
    const length=shape.getTotalLength(), matrix=shape.getScreenCTM();
    return Array.from({length:traceSamples},(_,i)=>{
      const point=shape.getPointAtLength(i*length/(traceSamples-1)).matrixTransform(matrix);
      return [point.x,point.y];
    });
  }
  const rule=object?.querySelector(".metric,.working,.step,th,a,.formula") || object || article.querySelector("h1");
  const rect=rule.getBoundingClientRect();
  return Array.from({length:traceSamples},(_,i)=>[rect.left+(i/(traceSamples-1))*rect.width,rect.top]);
}

function transformPage(previous, current, from, oldBox) {
  const destination=current.querySelector(".scene [data-object]") || current.querySelector(".scene");
  const nextBox=destination.getBoundingClientRect();
  const to=contour(current);
  const duration=680, ease="cubic-bezier(.29,.04,.17,1)";
  const dx=oldBox.left-nextBox.left,dy=oldBox.top-nextBox.top;
  const sx=oldBox.width/Math.max(1,nextBox.width),sy=oldBox.height/Math.max(1,nextBox.height);
  const firstFrame=`translate(${dx}px,${dy}px) scale(${sx},${sy})`;
  const finalFrame=`translate(${-dx}px,${-dy}px) scale(${1/sx},${1/sy})`;
  const oldScene=previous.querySelector(".scene [data-object]") || previous.querySelector(".scene");
  for(const child of previous.querySelector(".scene").children){
    if(child!==oldScene && !child.contains(oldScene))child.style.visibility="hidden";
  }
  if(oldScene.parentElement.classList.contains("visual-spread")){
    for(const sibling of oldScene.parentElement.children)if(sibling!==oldScene)sibling.style.visibility="hidden";
  }
  previous.inert=true;
  previous.setAttribute("aria-hidden","true");
  previous.style.pointerEvents="none";
  previous.style.background="transparent";
  previous.style.zIndex="1";
  oldScene.style.transformOrigin=destination.style.transformOrigin="top left";
  // The page furniture stays in place. The evidence itself moves to its new bounds.
  const animations=[
    oldScene.animate([{transform:"none",opacity:1},{transform:finalFrame,opacity:0}],{duration:duration*.74,easing:ease,fill:"forwards"}),
    destination.animate([{transform:firstFrame,opacity:.35},{transform:"none",opacity:1}],{duration,easing:ease})
  ];
  for(const el of previous.querySelectorAll("header,.lead,.page-foot")) el.style.visibility="hidden";
  const overlay=document.createElementNS(svgNS,"svg");
  overlay.setAttribute("aria-hidden","true");
  overlay.classList.add("trace-overlay");
  const ink=document.createElementNS(svgNS,"path");
  overlay.append(ink);
  document.body.append(overlay);
  let frame=0;
  const start=performance.now();
  function clean(){
    cancelAnimationFrame(frame);
    animations.forEach(a=>a.cancel());
    previous.remove();
    overlay.remove();
  }
  function draw(now){
    const t=Math.min(1,(now-start)/duration),blend=t*t*(3-2*t);
    ink.setAttribute("d",from.map(([x,y],i)=>{
      const [u,v]=to[i];
      return (i?"L":"M")+(x+(u-x)*blend).toFixed(1)+" "+(y+(v-y)*blend).toFixed(1);
    }).join(" "));
    ink.style.opacity=String(Math.min(1,t*12,(1-t)*8));
    if(t<1) frame=requestAnimationFrame(draw); else clean();
  }
  frame=requestAnimationFrame(draw);
  cancelTransform=clean;
}
