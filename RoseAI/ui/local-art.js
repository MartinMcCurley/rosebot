const LocalArt = (() => {
  function place(host,kind,uid,css) {
    if(!Number.isInteger(uid) || uid<=0 || uid>=0xffffffff) return Promise.resolve(null);
    const image=new Image();
    image.alt='';image.className=css;
    return new Promise(resolve=>{
      image.onload=()=>{
        if(host.isConnected)host.prepend(image);
        resolve(image);
      };
      image.onerror=()=>resolve(null);
      image.src='/api/art/'+kind+'/'+uid;
    });
  }
  let observer;
  function clubs(root,available) {
    observer?.disconnect();
    if(!available?.size)return;
    const nodes=[...root.querySelectorAll('[data-club-uid]')].filter(b=>available.has(Number(b.dataset.clubUid)));
    const show=button=>place(button,'club',Number(button.dataset.clubUid),'club-crest');
    if(!window.IntersectionObserver){nodes.forEach(show);return;}
    observer=new IntersectionObserver(entries=>{
      for(const entry of entries)if(entry.isIntersecting){observer.unobserve(entry.target);show(entry.target);}
    });
    nodes.forEach(b=>observer.observe(b));
  }
  return {portrait:(host,uid)=>place(host,'player',uid,'player-portrait'),clubs};
})();
