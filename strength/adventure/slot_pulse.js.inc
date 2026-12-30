function inContact(audit,actorNames,mark) {
  const {at,target}=mark;
  const byWizard=e=>e.type==='native-step'&& e.boundary?.index===0 && e.boundary?.kind==='turn';
  const i=audit.findIndex(e=>byWizard(e)&&e.at===at);
  assert.ok(i>=0);
  const next=audit.findIndex((e,j)=>j>i&&byWizard(e));
  // Frozen before this turn. Count only actual harm from this turn until
  // the earlier of the next wizard turn or six elapsed seconds.
  const slice=audit.slice(i,next<0?undefined:next).filter(e=>e.at<at+6);
  const hit=slice.find(e=>e.type==='completion'&&e.actorId==='wizard'&&e.detail?.target===target&&
        ['Ray of Frost','Magic Missile'].includes(e.detail.action));
  assert.ok(hit);
  const shot=hit.detail;
  const burst=slice.filter(e=>e.at===at&&e.detail?.action==='Death Burst'&&e.detail.actorId===target&&
       e.boundary?.index===0).flatMap(e=>e.detail.targets).filter(t=>actorNames.includes(t.id));
  const retaliation=slice.filter(e=>e.type==='completion'&&e.actorId===target&&
        ['Scalding Breath','Bite','Multiattack'].includes(e.detail?.action));
  const harm=retaliation.flatMap(e=>e.detail.attacks??e.detail.targets).filter(t=>actorNames.includes(t.id));
  const sum=(xs,f)=>xs.reduce((n,x)=>n+f(x),0);
  const penalty=xs=>sum(xs,t=>Math.max(0,t.hpBefore-t.hpAfter));
  const ally=arr=>arr.filter(t=>t.id!=='wizard');
  const steps=slice.filter(e=>e.type==='native-step');
  const friends=actorNames.slice(1);
  const cost=(id,k)=>sum(steps,e=>{
    const a=e.before[id].state.hp,b=e.after[id].state.hp;
    return k==='down'?Number(a>0&&!b):Math.max(0,a-b);
  });
  const killed=shot.damage?.hpAfter===0;
  assert.ok(!killed||!retaliation.length);
  return {at,target,spell:shot.action,kill:Number(killed),
     attack:Number(retaliation.length>0),harm:penalty(harm),allyHit:penalty(ally(harm)),
     burst:penalty(burst),allyBurst:penalty(ally(burst)),
     hurt:sum(friends,k=>cost(k,'hp')),down:sum(friends,k=>cost(k,'down')),
     actorDown:cost('wizard','down'),actorHurt:cost('wizard','hp'),
     prefix:stamp([audit.slice(0,i),audit[i].before])};
}
for (const {where,q,jobs} of JSON.parse(raw)){
  const out=[];
  for(const {plan,tape,labels} of jobs){
    process.env.ADVENTURE_RESERVE=plan;
    const x=await runCave({...q,labels});
    assert.equal(x.tape,tape);
    out.push([plan,x.pulse]);
  }
  writeFileSync(where,gzipSync(JSON.stringify({q,out})),{flag:'wx'});
}
