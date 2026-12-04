/* Appended to the original, source-checked official random-frame and actor functions. */
const completed=[];
for(let di=(tier-1)*5;di<tier*5;di++)for(let j=0;j<2;j++)for(let sh=0;sh<2;sh++){
 const scores=dayFrames(di,sh,seeds[j],n,0),pilots=dayFrames(di,sh,290117,screen,0);
 const cv=scores.map(()=>new Map()),tr=pilots.map(()=>new Map());
 function compare(key,f,m,pol,nova,cache){
  const p0=member(key,world.window[di],f.g,f.u,di),arm=hasSCC[p0]||hasSCC[f.p4];
  const manual=di===18&&(Boolean(data.profiles[p0].publication)||Boolean(data.profiles[f.p4].publication));
  if(m==='on'?!arm&&!manual:m==='legacy'?di!==18||!manual&&!arm:!manual)return {seen:false,turn:0,target:0,score:false,any:false};
  const tag=[p0,m,pol,nova].join('|');if(cache.has(tag))return cache.get(tag);
  const flags={};diff=flags;const left=arr(12);counts=left;
  const newer=participants(p0,f.p4,f,pol,di,m,nova);counts=null;diff=null;
  let score=false,changed=false;
  if(flags.turn||flags['ineligible-creature']){
    const right=arr(12);counts=right;
    const old=participants(p0,f.p4,f,pol,di,m+'-base',nova);counts=null;
    score=old[0]!==newer[0];changed=score||old.some((v,i)=>v!==newer[i])||right.some((v,i)=>v!==left[i]);
  }
  const out={seen:true,turn:flags.turn||0,target:flags['ineligible-creature']||0,score,any:changed};
  cache.set(tag,out);return out;
 }
 for(const k of plans.subjects){
  const site=plans.days[j][[k,di,sh].join('|')];if(!site)continue;
  const [pols,nova,tally]=site;
  for(let ix=0;ix<modes.length;ix++){
   const m=modes[ix],old=pols[ix];let actual=false,screened=0,checked=0,queued=0,turn=0,target=0;
   if(m==='on'||di===18){
    search:for(let t=0;t<pilots.length;t++)for(let q=0;q<4;q++){
      const r=compare(k,pilots[t],m,q,nova,tr[t]);screened+=Number(r.seen);turn+=r.turn;target+=r.target;
      if(r.score){actual=true;break search;}
    }
    // Outside the workshop the only change is a stricter payment gate. If no
    // reaction was paid in this actual confirmation, limiting it cannot change
    // the state. All four independently screened strategies were still checked.
    if(!actual&&!(m==='on'&&di!==18&&tally===0)){
      for(let t=0;t<scores.length;t++){
        const r=compare(k,scores[t],m,old,nova,cv[t]);checked+=Number(r.seen);queued+=Number(r.seen);turn+=r.turn;target+=r.target;
        if(r.any){actual=true;break;}
      }
    }
   }
   completed.push([k,di,sh,j,m,actual,screened,checked,queued,turn,target]);
  }
 }
}
fs.mkdirSync(path.dirname(args.out),{recursive:true});fs.writeFileSync(args.out+'.tmp',zlib.gzipSync(JSON.stringify({n,screen,rows:completed}),{level:4}));fs.renameSync(args.out+'.tmp',args.out);
