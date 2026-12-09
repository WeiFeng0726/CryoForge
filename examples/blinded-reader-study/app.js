'use strict';
const el=id=>document.getElementById(id), models=[...document.querySelectorAll('[data-model]')];
const controls=[el('case'),el('window'),el('map'),el('color'),el('reset'),...models];
const dimensions=['Overall fidelity','Experimental density fidelity','Stereochemical plausibility','Local connectivity & interpretability','Expert readiness','Report utility'];
const groups=models.map(b=>'Model '+b.dataset.model);
const inputs=new Map();
let prefix='',assignment='';
let storageAvailable=true;
function draftStatus(){
  const cells=[...inputs.values()],filled=cells.filter(input=>input.value&&input.validity.valid).length;
  const invalid=cells.some(input=>!input.validity.valid);
  el('export').disabled=invalid||filled===0;
  if(invalid){el('draft-status').textContent='Enter a score from 1 to 5.';return}
  el('draft-status').textContent=filled+' / '+inputs.size+(storageAvailable?(filled?' scored \u00b7 Saved in this browser':' scored'):' scored \u00b7 Not saved in this browser');
}
function buildRubric(session){
  if(!/^[a-f0-9]{64}$/.test(session))throw Error('Assessment unavailable');
  assignment=session;prefix='cryoforge:blind:nine-cases:v2:'+session+':';
  for(const name of dimensions){
  const row=el('rubric').insertRow(), title=document.createElement('th');
  title.scope='row';title.textContent=name;row.append(title);
  for(const group of groups){
    const cell=row.insertCell();
    const key=prefix+name+':'+group, input=document.createElement('input');
    input.type='number';input.min='1';input.max='5';input.step='any';input.inputMode='decimal';
    input.setAttribute('aria-describedby','score-scale');
    input.setAttribute('aria-label',name+' / '+group);inputs.set(key,input);cell.append(input);
    try{input.value=localStorage.getItem(key)||''}catch{storageAvailable=false}
    input.oninput=()=>{
      if(!input.validity.valid){draftStatus();return}
      try{if(input.value)localStorage.setItem(key,input.value);else localStorage.removeItem(key);storageAvailable=true}
      catch{storageAvailable=false}
      draftStatus();
    };
  }
  }
  draftStatus();
}
window.addEventListener('storage',e=>{
  if(e.key===null){for(const input of inputs.values())input.value=''}
  else if(inputs.has(e.key))inputs.get(e.key).value=e.newValue||'';
  draftStatus();
});
el('export').onclick=()=>{
  const rows=[['Evaluation dimension',...groups],...dimensions.map(d=>[d,...groups.map(g=>inputs.get(prefix+d+':'+g).value)])];
  const csv=rows.map(row=>row.map(v=>'"'+v.replaceAll('"','""')+'"').join(',')).join('\r\n')+'\r\n';
  const url=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'})), a=document.createElement('a');
  a.href=url;a.download='CryoForge_blinded_assessment_'+assignment.slice(0,16)+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
for(const [key,s] of Object.entries(window.metricStyles))el('color').add(new Option(s.label,key));
const viewer=new ReviewScene();
let n=1,m='A',w=0,data,busy=false;
let sessionReady=false,viewerStarted=false;
function switchView(){
  const overall=location.hash==='#assessment';
  el('case-view').hidden=overall;el('overall-view').hidden=!overall;
  for(const a of document.querySelectorAll('.review-nav a')){
    if(a.hash===(overall?'#assessment':'#cases'))a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  if(!overall && sessionReady){
    if(!viewerStarted){
      viewerStarted=true;
      run(async()=>{await viewer.init(el('canvas'),text=>el('atom').textContent=text);await openCase()});
    }else requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')));
  }
}
window.addEventListener('hashchange',switchView);
switchView();
function legend(){
  const s=window.metricStyles[el('color').value];el('legend').replaceChildren();
  if(!s)return;
  for(const [i,label] of [...s.labels,'N/A'].entries()){
    const chip=document.createElement('span'),swatch=document.createElement('i');
    swatch.style.backgroundColor='#'+(s.colors[i]??0xbfc3c7).toString(16).padStart(6,'0');
    chip.append(swatch,label);el('legend').append(chip);
  }
}
async function draw(focus){
  for(const b of models)b.setAttribute('aria-pressed',String(b.dataset.model===m));
  el('atom').textContent='';el('status').textContent='Loading structure and density...';legend();
  const key=el('map').value, reg=w?data.windows[w-1]:data.whole;
  const has=await viewer.show(n,m,w,key,data,focus,el('color').value);
  el('status').textContent=(has?(w?'Local window '+w:'Whole structure'):'No modeled residues in this window')+(key?' | Contour '+Number(reg.levels[key]).toPrecision(3):'');
}
async function openCase(){
  const resp=await fetch('/api/case/'+n);if(!resp.ok)throw Error('Case unavailable');
  data=await resp.json();m='A';w=0;
  const link=el('case-download');
  link.hidden=!data.download;
  if(data.download)link.href=data.download;else link.removeAttribute('href');
  el('window').replaceChildren(new Option('Whole structure','0'),...data.windows.map((_,i)=>new Option('Window '+String(i+1).padStart(2,'0'),i+1)));
  await viewer.clear();await draw(true);
}
async function run(task){
  if(busy)return;busy=true;controls.forEach(c=>c.disabled=true);document.body.dataset.ready='loading';
  try{await task();document.body.dataset.ready='yes'}
  catch(e){document.body.dataset.ready='error';el('status').textContent=e.message;console.error(e)}
  finally{controls.forEach(c=>c.disabled=false);busy=false}
}
for(const b of models)b.onclick=()=>run(async()=>{m=b.dataset.model;await draw(false)});
el('case').onchange=()=>run(async()=>{n=Number(el('case').value);await openCase()});
el('window').onchange=()=>run(async()=>{w=Number(el('window').value);await draw(true)});
el('color').onchange=el('map').onchange=()=>run(()=>draw(false));
el('reset').onclick=()=>run(()=>draw(true));
(async()=>{const resp=await fetch('/api/me');if(!resp.ok)throw Error('Preview unavailable');
  const {completed,session,aggregateAssignment}=await resp.json();
  if(aggregateAssignment===true)buildRubric(session);
  else el('draft-status').textContent='Scoring unavailable until the updated preview is restarted.';
  el('case').replaceChildren(...completed.map((_,i)=>new Option('Case '+String(i+1).padStart(2,'0'),i+1)));
  sessionReady=true;switchView();
})().catch(e=>{document.body.dataset.ready='error';el('draft-status').textContent=e.message;el('status').textContent=e.message});
