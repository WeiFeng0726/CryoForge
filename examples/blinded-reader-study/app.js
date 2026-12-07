'use strict';
const el=id=>document.getElementById(id);
const dims={density:'Experimental density fidelity',geometry:'Stereochemical plausibility',connectivity:'Connectivity and interpretability',readiness:'Expert readiness'};
const controls=[el('case'),el('window'),el('map'),el('reset'),...document.querySelectorAll('[data-model]')];
let viewer,data,n=1,m='A',w=0,dirty=false,busy=false,counts=[],sessionTag='';
for(const [k,title] of Object.entries(dims)){
 const fs=document.createElement('fieldset'),legend=document.createElement('legend'),row=document.createElement('div');legend.textContent=title;row.className='choices';
 for(let i=1;i<=5;i++){const l=document.createElement('label'),a=document.createElement('input'),b=document.createElement('span');a.type='radio';a.name=k;a.value=i;a.required=true;b.textContent=i;l.append(a,b);row.append(l);}
 fs.append(legend,row);el('dims').append(fs);
}
async function req(path,body){
 const headers=path==='/api/score'?{'X-Review-Session':sessionTag}:{};
 const r=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json',...headers},body:JSON.stringify(body)});
 if(!r.ok){if(r.status===401&&!el('work').hidden){location.reload();}throw Error(r.status===429?'Too many attempts. Try again in a minute.':r.status===401?'This review link is not valid.':r.status===409?'This browser changed reviewers. Reopen your personal review link before saving.':'Request failed ('+r.status+').');}
 return r.json();
}
async function engine(){
 if(!window.ReviewScene)await new Promise((resolve,reject)=>{let s=document.createElement('script');s.src='/view.js';s.onload=resolve;s.onerror=()=>reject(Error('Viewer download failed.'));document.head.append(s);});
 viewer=new ReviewScene();await viewer.init(el('canvas'),label=>el('atom').textContent=label);
}
function controlsOn(enabled){for(const item of controls)item.disabled=!enabled;el('save').disabled=!enabled;}
function progress(){el('progress').textContent=counts.reduce((a,b)=>a+b,0)+' / 27 assessments saved';el('case').replaceChildren(...counts.map((v,i)=>new Option('Case '+String(i+1).padStart(2,'0')+' ('+v+'/3)',i+1)));el('case').value=n;}
function fields(){const s=data.scores[m]||{};el('form').reset();for(const k of Object.keys(dims)){const x=document.querySelector('input[name='+k+'][value="'+s[k]+'"]');if(x)x.checked=true;}
 el('mins').value=s.minutes??'';el('note').value=s.note||'';el('scoreTitle').textContent='Model '+m+' assessment';el('msg').textContent=s.density?'Saved':'';dirty=false;
}
async function draw(focus){for(const b of document.querySelectorAll('[data-model]'))b.setAttribute('aria-pressed',String(b.dataset.model===m));
 el('status').textContent='Loading structure and density...';el('atom').textContent='';
 const has=await viewer.show(n,m,w,el('map').value,data,focus);
 el('status').textContent=(has?(w?'Native-grid window '+w:'Whole structure'):'No modeled residues in this window')+(el('map').value?' | Contour '+Number((w?data.windows[w-1]:data.whole).levels[el('map').value]).toPrecision(3):'');document.body.dataset.ready='yes';
}
async function openCase(){data=await req('/api/case/'+n);w=0;m='A';el('window').replaceChildren(new Option('Whole structure',0),...data.windows.map((_,i)=>new Option('Window '+String(i+1).padStart(2,'0'),i+1)));await viewer.clear();fields();await draw(true);}
async function act(fn){if(busy)return;busy=true;controlsOn(false);document.body.dataset.ready='loading';try{await fn();}catch(e){el('status').textContent=e.message;document.body.dataset.ready='error';}finally{busy=false;controlsOn(true);if(document.body.dataset.ready==='error')el('save').disabled=true;}}
function leave(){return !dirty||confirm('Discard the unsaved assessment?');}
async function start(info){counts=info.completed;sessionTag=info.session;el('work').hidden=false;el('login').hidden=true;el('logout').hidden=false;progress();await act(async()=>{el('status').textContent='Loading 3D viewer...';await engine();await openCase();});}
el('form').oninput=()=>{dirty=true;el('msg').textContent='Unsaved';};
el('form').onsubmit=async ev=>{ev.preventDefault();if(!data||document.body.dataset.ready==='error')return;await act(async()=>{
 const x={case:n,model:m,minutes:el('mins').value===''?null:Number(el('mins').value),note:el('note').value};
 for(const k of Object.keys(dims))x[k]=Number(document.querySelector('input[name='+k+']:checked').value);
 await req('/api/score',x);data.scores[m]=x;dirty=false;el('msg').textContent='Saved';counts=(await req('/api/me')).completed;progress();document.body.dataset.ready='yes';});};
for(const b of document.querySelectorAll('[data-model]'))b.onclick=()=>{if(b.dataset.model!==m&&leave())act(async()=>{m=b.dataset.model;fields();await draw(false);});};
el('case').onchange=()=>{if(!leave()){el('case').value=n;return;}act(async()=>{n=Number(el('case').value);await openCase();});};
el('map').onchange=()=>act(()=>draw(false));el('window').onchange=()=>act(async()=>{w=Number(el('window').value);await draw(true);});
el('reset').onclick=()=>act(()=>draw(true));el('logout').onclick=async()=>{if(leave()){await req('/api/logout',{});dirty=false;location.reload();}};
window.addEventListener('beforeunload',ev=>{if(dirty){ev.preventDefault();ev.returnValue='';}});
window.addEventListener('hashchange',()=>{if(location.hash.startsWith('#review='))location.reload();});
(async()=>{
 const fragment=location.hash;
 if(fragment)history.replaceState(null,'',location.pathname);
 try{
  if(fragment){
   if(!window.isSecureContext)throw Error('Open your personal link using HTTPS.');
   const match=/^#review=([A-Za-z0-9_-]{32,128})$/.exec(fragment);
   if(!match)throw Error('This review link is incomplete.');
   await req('/api/login',{code:match[1]});
  }
  const r=await fetch('/api/me');
  if(r.status===401){el('loginMsg').textContent='Open the personal review link sent to you by the study organizer.';return;}
  if(!r.ok)throw Error('Cannot open the review. Reopen your original link to retry.');
  await start(await r.json());
 }catch(e){el('loginMsg').textContent=e.message;}
})();
