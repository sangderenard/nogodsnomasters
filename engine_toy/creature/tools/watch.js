const {chromium}=require('playwright');const D=__dirname;(async()=>{const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:1000,height:700}});p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('file://'+D+'/live.html');await p.waitForFunction(()=>window.HERDED&&HERDED.slice(0,14).filter(o=>o.s).length>5,null,{timeout:60000});await p.waitForTimeout(4000);
console.log(await p.evaluate(()=>HERDED.map(o=>o.name+(o.s?'*':'')).join(', ')));
for(const v of (process.argv[2]||'0.4,0.6').split(',')){
 await p.click('#up');await p.waitForTimeout(3000);await p.fill('#hard',v);
 await p.evaluate(()=>{window.LOG={};HERDED.forEach(o=>{if(!o.s)return;const base=[o.s.shift[4],o.s.stride[4],o.s.leap[4]];LOG[o.name]={o,base,tip:0,both:0,sh:0,ca:0,le:0,air:0}});clearInterval(window.TT);window.TT=setInterval(()=>{for(const l of Object.values(LOG)){const s=l.o.s;l.tip=Math.max(l.tip,s.tip[1]);if(s.shift[1]>.5&&s.stride[1]>.5)l.both++;l.sh=s.shift[4]-l.base[0];l.ca=s.stride[4]-l.base[1];l.le=s.leap[4]-l.base[2]}},5)});
 await p.click('#all');await p.waitForTimeout(14000);
 console.log('SHOVE',v,await p.evaluate(()=>Object.values(LOG).map(l=>`${l.o.name}: shift ${l.sh} hop ${l.ca} third ${l.le} tip ${l.tip.toFixed(2)} ${l.o.word.textContent}`).join(' | ')))}
await p.screenshot({path:D+'/after.png'});await b.close()})()
