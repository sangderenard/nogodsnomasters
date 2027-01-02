/* Share the saved scene and the device being inspected across the desk pages. */
(() => {
  const hash = () => /^#[a-z0-9][a-z0-9-]{0,47}$/.test(location.hash) ? location.hash.slice(1) : '';
  const query = new URLSearchParams(location.search);
  let kept = {};
  try { kept = JSON.parse(sessionStorage.getItem('dark-table-view') || '{}'); } catch {}
  let scene = {
    table: query.get('table') || (location.pathname === '/' ? hash() : '') || kept.table || '',
    part: query.get('part') || kept.part || '',
    side: query.get('side') || kept.side || 'top',
  };
  function href(path){
    if(!scene.table)return path;
    const params=new URLSearchParams({table:scene.table,side:scene.side});
    if(scene.part)params.set('part',scene.part);
    return path+'?'+params.toString();
  }
  function paint(){
    document.querySelectorAll('[data-desk-nav]').forEach(bar=>{
      bar.replaceChildren(...[
        ['Assembly',href('/')],['Rays',href('/rays')],['Diagram',href('/tuner')],
        ['Studio exposures','/tuner#studio'],['Head mesh','/tuner#mining'],
        ['Original mount','/tuner#original'],['Receiver tuner','/tuner']
      ].map(([label,url])=>{
        const link=document.createElement('a');
        link.href=url;link.textContent=label;
        link.onclick=e=>{
          if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
          const next=new URL(link.href);
          if(next.pathname===location.pathname&&next.search===location.search&&next.hash!==location.hash){
            e.preventDefault();location.hash=next.hash;location.reload();
          }
        };
        return link;
      }));
    });
  }
  window.deskNav={
    get scene(){return {...scene}},
    set(changes){
      scene={...scene,...changes};
      try {sessionStorage.setItem('dark-table-view',JSON.stringify(scene));} catch {}
      paint();
    },
    href
  };
  paint();
})();
