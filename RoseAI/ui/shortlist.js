/* Portable snapshots only. This is a Rosebot format, not an FM shortlist. */
const ShortlistTools = (() => {
  function decode(text) {
    if(text.length>2*1024*1024) throw Error('Shortlist exceeds the 2 MB limit.');
    let file; try { file=JSON.parse(text); } catch { throw Error('Choose a valid Rosebot shortlist JSON file.'); }
    if(file?.format!=='rosebot-shortlist'||file.version!==1||!Array.isArray(file.players)||file.players.length>500) throw Error('Expected a Rosebot v1 shortlist with at most 500 players.');
    const seen=new Set();
    const numeric=(v,min,max)=>v==null?null:(typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max?v:(()=>{throw Error('Shortlist contains an invalid numeric value.');})());
    const string=(v,max)=>typeof v==='string'?v.slice(0,max):'';
    return file.players.map(p=>{
      if(!p||typeof p!=='object'||typeof p.key!=='string'||!/^[a-f0-9]{24}$/.test(p.key)||seen.has(p.key)) throw Error('Shortlist contains an invalid or duplicate player identity.');
      seen.add(p.key);
      const map=(value,min,max)=>{
        if(value==null)return {};
        if(typeof value!=='object'||Array.isArray(value)||Object.keys(value).length>100)throw Error('Invalid player attribute data.');
        return Object.fromEntries(Object.entries(value).map(([k,v])=>{
          if(!/^[A-Za-z][A-Za-z0-9 ]{0,50}$/.test(k))throw Error('Invalid attribute name.');
          return [k,min===1&&v===0?null:numeric(v,min,max)];
        }));
      };
      const uid=numeric(p.uid,0,4294967295);
      if(!Number.isInteger(uid))throw Error('Invalid player UID.');
      return {key:p.key,uid,name:string(p.name,150)||`uid ${uid}`,club:string(p.club,100),
        ca:numeric(p.ca,0,200),pa:numeric(p.pa,0,200),age:numeric(p.age,0,120),
        value:numeric(p.value,0,1e12),wage:numeric(p.wage,0,1e9),expiry:string(p.expiry,10),
        model_version:string(p.model_version,100),model:string(p.model,40),captured:string(p.captured,40),attributes:map(p.attributes,1,20),raw:map(p.raw,1,100),
        positions:map(p.positions,0,20),meta:map(p.meta,0,Infinity),meta_scale:string(p.meta_scale,100),
        meta_snapshot:string(p.meta_snapshot,64),imported:true};
    });
  }
  function encode(players, scope) {
    if(players.length>500)throw Error('Export at most 500 targets at a time.');
    const file=JSON.stringify({format:'rosebot-shortlist',version:1,scope,exported:new Date().toISOString(),players},null,2);
    decode(file); return file;
  }
  function commitment(p,years=3) { return p.value==null||p.wage==null?null:p.value+52*p.wage*years; }
  function delta(player,reference,attribute) {
    const value=player.attributes?.[attribute], base=reference?.attributes?.[attribute];
    if(value==null||base==null)return null;
    const difference=value-base, lower=['InjuryProneness','Dirtiness','Controversy'].includes(attribute);
    return {difference,preferred:lower?difference<0:difference>0};
  }
  return {decode,encode,commitment,delta};
})();
if(typeof module!=='undefined')module.exports=ShortlistTools;
