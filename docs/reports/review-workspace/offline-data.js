'use strict';
// Classic scripts can load adjacent files from a locally extracted ZIP.
// Only the known viewer API paths are adapted; no server or remote script is needed.
(() => {
  const original=window.fetch.bind(window), pending=new Map(), requests=new Map();
  window.cfReviewPart=(name,value)=>{const accept=pending.get(name);if(accept)accept(value)};
  function read(name){
    if(!requests.has(name)){
      const promise=new Promise((resolve,reject)=>{
        const s=document.createElement('script');
        let value;
        pending.set(name,v=>{value=v});
        const finish=()=>{
          pending.delete(name);s.remove();
          if(typeof value==='string')resolve(value);else reject(Error('Review file unavailable: '+name));
        };
        s.onload=s.onerror=finish;s.src='assets/'+name+'.js';document.head.append(s);
      }).finally(()=>requests.delete(name));
      requests.set(name,promise);
    }
    return requests.get(name);
  }
  window.fetch=async(input,init)=>{
    if(typeof input!=='string'||!input.startsWith('/api/'))return original(input,init);
    const json=x=>new Response(JSON.stringify(x),{headers:{'Content-Type':'application/json'}});
    if(input==='/api/me')return json(window.cfReviewIndex.session);
    const m=/^\/api\/case\/([1-9])(?:\/(model|metrics)\/([ABC])|\/map\/(full|half1|half2)\/(\d+))?$/.exec(input);
    if(!m)return new Response(null,{status:404});
    const scene=window.cfReviewIndex.cases[m[1]-1];
    if(!m[2]&&!m[4])return json(scene);
    if(m[4]&&Number(m[5])>scene.windows.length)return new Response(null,{status:404});
    const name='case'+m[1]+'/'+(m[2]?m[2]+'-'+m[3]:m[4]+'-'+m[5]);
    const bytes=Uint8Array.from(atob(await read(name)),c=>c.charCodeAt(0));
    return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')));
  };
})();
