// The graph page's own geometry: where it draws every table, cable and bud.
//   node portal_graph_geometry.mjs PAGE.html READING.json NAME OUT.json
// PAGE is the page as a server gives it, READING its /api/graph, NAME the instance in it ("" for the server's own). The page's script
// is run as it is, with nothing behind its elements, and its own functions are asked: no layout is made here.
import {readFileSync,writeFileSync} from 'node:fs'; import vm from 'node:vm';
const [,,page,reading,who,out]=process.argv, html=readFileSync(page,'utf8');
const scripts=[...html.matchAll(/<script(?![^>]*src=)[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
const ghost=()=>{ const f=function(){}; return new Proxy(f,{get:(t,k)=>k===Symbol.toPrimitive?()=>'':k===Symbol.iterator?function*(){}:k==='length'?0:k in t&&k!=='name'?t[k]:(t[k]=ghost()),set:(t,k,v)=>{t[k]=v;return true;},apply:()=>ghost(),construct:()=>ghost()}); };
const box={console,Math,JSON,Date,performance,Float32Array,Uint32Array,Uint8Array,Map,Set,Array,Object,Number,String,Promise,setTimeout:()=>0,setInterval:()=>0,clearTimeout(){},clearInterval(){},requestAnimationFrame:()=>0,cancelAnimationFrame(){},
  document:ghost(),localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},navigator:ghost(),fetch:()=>new Promise(()=>{}),matchMedia:()=>({matches:false,addEventListener(){}}),addEventListener(){},location:{href:'http://x/',hash:'',search:'',pathname:'/',origin:'http://x'},history:ghost(),URL,URLSearchParams,atob,btoa,WebAssembly,Response,Blob,crypto,structuredClone,queueMicrotask,TextDecoder,TextEncoder,ResizeObserver:class{observe(){}},IntersectionObserver:class{observe(){}},Image:class{},devicePixelRatio:1,innerWidth:1200,innerHeight:800};
box.window=box; box.self=box; box.globalThis=box; vm.createContext(box);
for(const s of scripts){ try{ vm.runInContext(s,box,{filename:'page.js'}); }catch(e){ /* what follows its functions looks for a screen */ } }
await new Promise(r=>setTimeout(r,300));
box.READING=readFileSync(reading,'utf8'); box.WHO=who;
const r=vm.runInContext(`(()=>{ const all=JSON.parse(READING); let p=all; if(WHO){ p=all.peers.find(q=>q.name===WHO||q.name.startsWith(WHO)); p.id=1; p.units=p.units||[]; p.kits=p.kits||[]; p.canvases.forEach((c,i)=>{ if(c.id===undefined) c.id=i; }); }
  // the part of the sphere a unit's shell covers, as its own function leaves it: each cell's middle, half its width, half its height, in radians
  const cellsOf=(g,p,lay)=>{ const ball=ballsOf(lay)[0], NL=180, NB=12, latitude=ball.sliceBand||BAND; shellOf(g,p,lay,ball); const on=new Uint8Array(graphGeometry.memory.buffer,graphGeometry.nodus_graph_shell_mask(),NL*NB), out=[];
    for(let i=0;i<NL;i++) for(let j=0;j<NB;j++) if(on[i*NB+j]) out.push([-Math.PI/2+(i+.5)*2*Math.PI/NL,-latitude+(j+.5)*2*latitude/NB,Math.PI/NL,latitude/NB]); return out; };
  prepare(p); kept.shape=null; const paths=pathsOf(p); const s=shapeOf(p,paths,{shape(){},buds:{shape(){}}}); const buds=budsOf(p,s.lay);
  return JSON.stringify({name:p.name||'this',run:p.run,ticks:p.ticks,nodes:p.all.map(t=>{ const l=s.lay.leaf.get(t.key); return {name:t.name,key:t.key,p:l&&l.p,core:l&&l.core||0,kids:t.kids.length,runs:t.runs,s:t.s,canvas:t.canvas}; }),
   balls:ballsOf(s.lay).map(b=>({c:b.c,r:b.r})), paths:paths.map((e,i)=>({a:e.a.key,b:e.b.key,pps:e.pps,on:e.on,bytes:e.bps||0,at:e.link?null:[e.wire?1:0,e.wire?-1:p.canvases.findIndex(c=>c.id===e.canvas),e.index],pts:s.curves[i]})), buds:buds.map(b=>({name:b.name,seat:b.seat,mid:b.mid,over:b.over||null,shell:!!b.g.shell,unit:b.g.unit?b.g.unit.key:null,tables:b.g.tables.map(t=>t.key),
     cells:b.g.shell?cellsOf(b.g,p,s.lay):[],lifted:b.lifted?[...b.lifted].map(([t,q])=>[t.key,q]):[],ball:typeof BALL==='number'?BALL:.12,strips:b.strips.map(x=>({pts:x.pts,b0:x.b0,b1:x.b1,col:x.col,w0:x.w0,w1:x.w1}))}))}); })()`,box);
writeFileSync(out,r); const g=JSON.parse(r); console.log(g.name,g.nodes.length,'nodes',g.nodes.filter(n=>!n.p).length,'unplaced',g.nodes.filter(n=>n.core).length,'in the nucleus',g.paths.length,'paths',g.buds.length,'buds');
