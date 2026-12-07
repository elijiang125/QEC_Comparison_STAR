// Original explanatory drawings. Geometry is in a common 600 × 360 figure space.
const line = (x,y,u,v,cls="") => `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" class="${cls}"/>`;
const dot = (x,y,r=4,cls="node") => `<circle cx="${x}" cy="${y}" r="${r}" class="${cls}"/>`;
const label = (x,y,text,cls="",anchor="start") => `<text x="${x}" y="${y}" class="${cls}" text-anchor="${anchor}">${text}</text>`;
const path = (d,cls="") => `<path d="${d}" class="${cls}"/>`;
const range = (n,fn) => Array.from({length:n},(_,i)=>fn(i)).join("");
const group = (cls,content) => `<g class="${cls}">${content}</g>`;
const svg = (name,content) => `<svg viewBox="0 0 600 360" class="diagram" role="img" aria-label="${name}">${content}</svg>`;

function plane(x,y,cols,rows,step,atoms=false) {
  const point=(a,b)=>[x+(a-b)*step,y+(a+b)*step*.43];
  let g = `<polygon class="plate" points="${[[0,0],[cols,0],[cols,rows],[0,rows]].map(([a,b])=>point(a,b).join(",")).join(" ")}"/>`;
  for(let i=0;i<=cols;i++) g+=line(...point(i,0),...point(i,rows),"fine");
  for(let j=0;j<=rows;j++) g+=line(...point(0,j),...point(cols,j),"fine");
  if(atoms) for(let i=0;i<=cols;i++) for(let j=0;j<=rows;j++) g+=dot(...point(i,j),2.65,"atom");
  return g;
}
function stack() {
  const leaders=path("M348 81 H403 L426 57 H467 M344 164 H416 L434 139 H467 M345 245 H410 L431 226 H467","guide");
  return svg("Exploded layers of the STAR architecture",group("guides",range(3,i=>line(117+i*94,65+i%2*36,117+i*94,270+i%2*36,"dotted")))+
    group("assemble layer-bottom",plane(220,189,5,5,22,true))+
    group("assemble layer-middle",plane(220,106,5,5,22)+range(5,i=>dot(220+(i-2)*22,139+i*9.5,4,"solid")))+
    group("assemble layer-top",plane(220,24,5,5,22)+path("M174 62 l59 25 65 -28","signal"))+
    group("ink-in",leaders+label(473,62,"ROTATIONS")+label(473,144,"CODE BLOCK")+label(473,231,"ATOM ARRAY"))+
    label(65,330,"CONCEPTUAL CROSS-SECTION","small"));
}
function lattice() {
  let g=plane(270,35,7,7,25,true);
  g+=path("M195 110 l100 43 100 -43","signal")+dot(270,143,6,"solid");
  return svg("Eight by eight spin lattice",g+path("M270 143 L376 206 H450 M347 89 H416 L435 72 H455","guide")+
    label(458,76,"SITE · X")+label(455,211,"BOND · ZZ")+label(69,279,"H = −g Σ Xᵢ − J Σ ZᵢZⱼ","equation")+
    label(70,315,"WRAPAROUND BONDS OMITTED IN DRAWING","small"));
}
function rows() {
  let g="";
  for(const [i,x] of [43,329].entries()) {
    g+=label(x,64,i?"RIGHT HALF":"LEFT HALF");
    for(let r=0;r<4;r++) {
      const y=110+r*43, active=r===1;
      g+=line(x,y,x+180,y,active?"strong":"fine");
      for(let c=0;c<7;c++) g+=dot(x+30*c,y,5,active?"solid":"node");
    }
    g+=path(`M${x+196} 110 q20 0 20 21 v85 q0 20 -18 20`,"signal");
  }
  return svg("Disjoint logical rows and cyclic shift",g+label(47,299,"7 ATOMS / ROW")+label(330,299,"4 ROWS / HALF"));
}
function table(headers,rows,foot="") {
  return `<div class="tabular"><table><thead><tr>${headers.map(v=>"<th scope='col'>"+v+"</th>").join("")}</tr></thead><tbody>${rows.map((row,i)=>`<tr style="--i:${i}"><th scope="row">${row[0]}</th>${row.slice(1).map(v=>"<td>"+v+"</td>").join("")}</tr>`).join("")}</tbody></table>${foot?`<p class="fig-note">${foot}</p>`:""}</div>`;
}
function faults() {
  let g=label(38,53,"PER LOGICAL QUBIT · p = 0.001");
  for(const [i,[name,two,other,tot]] of [["SURFACE",.288,.228,"0.516"],["BICYCLE",.056,.014,"0.070"]].entries()){
    const y=115+i*92;
    g+=label(38,y-14,name)+`<rect x="38" y="${y}" width="${two*830}" height="23" class="bar"/><rect x="${38+two*830}" y="${y}" width="${other*830}" height="23" class="rest"/>`+label(50+(two+other)*830,y+19,tot);
  }
  return svg("Two-qubit gate faults and other faults",g+dot(45,299,5,"solid")+label(59,303,"TWO-QUBIT")+dot(236,299,5)+label(250,303,"PREP, READOUT, IDLE"));
}
function syndrome() {
  let g=label(44,48,"ROUND")+label(511,48,"DECODE");
  for(let i=0;i<6;i++){
    const y=83+i*32;g+=line(48,y,457,y,"fine");
    for(let j=0;j<9;j++)g+=dot(62+j*48,y,2.6,"atom");
  }
  g+=path("M62 83 H158 V147 H254 V179 H350 L398 211 H450","signal");
  g+=dot(158,147,6,"solid beam-dot")+dot(350,179,6,"solid beam-dot")+path("M459 164 H506 m-9 -7 9 7 -9 7","guide");
  g+=label(505,191,"X / Z")+label(46,303,"TIME →")+label(235,303,"●  DETECTOR EVENT");
  return svg("Repeated syndrome measurements with a traveling signal",g);
}
function tmr() {
  let g=label(39,64,"LOGICAL Z SUPPORT")+line(59,148,530,148,"fine");
  for(let i=0;i<7;i++)g+=dot(71+70*i,148,12,"node")+label(71+70*i,153,String(i+1),"small","middle");
  for(const [i,[start,end]] of [[51,230],[261,370],[401,510]].entries()){
    g+=path(`M${start} 189 v14 H${end} v-14`,"guide")+label((start+end)/2,238,"θ★","equation","middle");
  }
  return svg("Three physical Pauli rotations on a partitioned Z row",g+label(38,300,"PREPARE  →  ROTATE  →  CHECK  →  KEEP / RETRY"));
}
function estimator() {
  let g=label(26,112,"A")+label(26,217,"B")+line(60,107,545,107)+line(60,212,545,212);
  for (const [y,t] of [[107,"NOISY +θ"],[212,"IDEAL −θ"]])
    g+=`<rect x="81" y="${y-23}" width="139" height="46" class="plate"/>`+label(151,y+5,t,"","middle");
  g+=dot(313,107,6,"solid")+line(313,107,313,212)+dot(313,212,14)+line(313,198,313,226)+line(299,212,327,212);
  for(const [y,t] of [[107,"X"],[212,"Z"]])g+=`<rect x="438" y="${y-20}" width="59" height="40" class="plate"/>`+label(468,y+5,t,"","middle");
  return svg("Noisy and ideal blocks in a transversal CNOT fidelity estimator",g+label(45,288,"KEEP Zₗ = +1")+label(307,288,"COUNT Xₗ = −1"));
}
function ladder() {
  let g="";
  for(let i=0;i<3;i++){
    const x=65+i*166,y=87+i*39;
    g+=`<rect x="${x}" y="${y}" width="109" height="52" class="plate"/>`+label(x+54,y+34,["θ","2θ","4θ"][i],"equation","middle");
    g+=path(`M${x+51} ${y+52} v42`,"guide")+label(x+51,y+115,"ACCEPT","","middle");
    if(i<2)g+=path(`M${x+109} ${y+25} h26 v39 h31`,"signal");
  }
  return svg("Angle-doubling ladder",g+label(60,310,"REACH")+label(144,310,"1")+label(301,310,"½")+label(465,310,"¼"));
}
function dial() {
  const g=range(32,i=>`<line x1="155" y1="67" x2="155" y2="${i%4?74:81}" transform="rotate(${i*11.25} 155 154)" class="fine"/>`);
  return svg("Rotation phase and gate cost",dot(155,154,91)+g+group("rotor",path("M155 78 A76 76 0 0 1 228 134","strong")+dot(155,78,5,"solid"))+
    group("seek",path("M155 154 l54 -34","strong")+dot(155,154,8,"solid"))+
    label(42,288,"RZ(0.01) · SCHEMATIC")+label(301,86,"BICYCLE")+label(301,130,"2.93 × 10⁻⁵","equation")+
    label(301,157,"13.2 CYCLES")+label(301,215,"SURFACE")+label(301,258,"4.21 × 10⁻⁵","equation")+label(301,286,"24.0 CYCLES"));
}
const drawings = {
  stack, lattice, rows, faults, syndrome, tmr, estimator, ladder, gate:dial,
  block:()=>table(["Per block","Surface d = 9","Bicycle d = 6"],[["Data atoms","81","56"],["Check ancillas","80","56"],["Logicals","1","8"],["Gate layers","4","8"],["Cycle time¹","1 ms","2 ms"]],"¹ Assumed syndrome-round durations."),
  memory:()=>'<img class="plot" src="assets/surface-memory.svg" alt="Surface memory X and Z error estimates decrease by about two orders of magnitude from distance 3 to 7.">',
  sweep:()=>table(["Basis","Noise","Failures","Shots"],checkpoint.rows.map(([b,p,e,n])=>[b,p,e,n.toLocaleString("en-US")]),(checkpoint.complete?"Completed":"Provisional")+" snapshot · "+checkpoint.stamp),
  accept:()=>table(["M = 3","Bicycle","Surface"],[["pᵢₙᵢₜ · team","0.426","0.326"],["pᵢₙᵢₜ · paper","0.429","0.297"],["Full acceptance¹","0.241","0.185"],["States / cycle¹","0.120","0.062"]],"¹ One rotated logical qubit at θ = π/16."),
  fit:()=>table(["Readout decoder","Bicycle","Surface"],[["BP+OSD","0.81","0.90"],["Separate MLE","0.68","0.90"],["Joint MLE","0.67","0.89"],["Paper","0.68","0.79"]],"[[56,8,6]] bicycle and distance-nine surface."),
  factory:()=>'<img class="plot" src="assets/factory-sweep.svg" alt="As factory count rises the bicycle curve runs from 1,904 atoms at 103.3 seconds to 3,584 at 7.1. The surface curve runs from 10,530 atoms at 377.2 seconds to 20,736 at 6.6.">',
  budget:()=>table(["Error contribution","Bicycle","Surface"],[["Rotations","0.423","0.489"],["Clifford gates","0.0028","0.0808"],["Combined","0.424","0.530"],["Paper · Sec. III","0.43","0.46"]],"73-step Ising workload · p = 0.001 · loss-free.")
};

drawings.anatomy = function anatomy() {
  const frame = (y, cls="") => path(`M97 ${y+60} l130 -60 130 60 -130 60 Z`,cls);
  const upper = frame(18,"plate")+frame(24,"fine")+
      range(5,i=>line(150+i*18,75-i*8,194+i*18,95-i*8,"fine"));
  const mid = frame(107,"ghost")+path("M227 167 l-73 -34 m73 34 73 -34 m-73 34 73 34 m-73 -34 -73 34","signal")+dot(227,167,9,"solid");
  const base = frame(197,"plate")+frame(204,"fine")+
      [[151,256],[227,221],[303,256],[227,291]].map(([x,y])=>dot(x,y,9,"atom")).join("");
  return svg("A cutaway reveals a check ancilla and four data atoms",
    group("reveal-base",base)+group("reveal-middle",mid)+group("reveal-lid",upper)+
    group("reveal-label",line(97,79,97,255,"dotted")+line(357,79,357,255,"dotted")+
      path("M305 54 H373 L393 34 H435 M240 167 H420 M303 256 H420","guide")+
      label(438,39,"READOUT")+label(426,172,"CHECK ANCILLA")+label(426,261,"DATA ATOMS")));
};
