  const turnRefCleric='XPHB:class/class-cleric.json#/classFeature/30';
  let intervention=0,drivenOff=false;
  const accounted=new Set();
  function onReentry(){
    if(!formation||mist||formation.places.has(owner)||at(owner)!=='area32')throw Error('unbound entry');
    const other=[...formation.places.values()];
    // The approach has a single 30 ft leg. A final diagonal costs five
    // feet on both rulers if the door centre is occupied.
    const spot=[[0,0,0],[0,5,0],[0,-5,0]].find(x=>!other.some(t=>eqCell(t,x)));
    if(!spot)throw Error('entry blocked');
    formation.places.set(owner,spot);
    note('relief-sight',{actor:owner,entry:spot,positions:squares(),targets:incoming.filter(g=>visible(owner,g)&&able(g))});
  }
  function targetsForTurn(id){
    if(id!==owner||!ready(owner)||!formation||mist||!inCourt(owner)||!handForIcon()||body(owner).channel<1)return [];
    const targets=incoming.filter(g=>able(g)&&visible(id,g)&&dist(id,g)<=30&&['Dread Warrior','Wight'].includes(kind(g)));
    return targets.length?[{targets}]:[];
  }
  const handForIcon=()=>held.get(owner).size<2&&session().position('ward-amulet').holder===owner;
  function wardMuster(id){
    if(!formation||mist||!current(id)||!inCourt(id)||!pcIds.includes(id)||prone.has(id)||incoming.some(i=>!body(i).dead)||accounted.has(id))return [];
    const from=coords(id);
    const to=id===owner?[0,0,0]:lineSeats[id];
    const alternatives=[to,[0,5,0],[5,0,0],[-5,5,0],[5,5,0]];
    const occupied=pcIds.filter(g=>g!==id).map(coords);
    for(const dst of alternatives){
      if(occupied.some(a=>eqCell(dst,a)))continue;
      const path=line(from,dst);
      if(path.slice(1).some(t=>occupied.some(x=>eqCell(x,t))))continue;
      const cost=rule.walk(path).feet;
      if(cost<=w.pace(id))return [{path,feet:cost,channel:cost?'movement':'main'}];
    }
    return [];
  }
  function closeRescue(){
    if(!formation||mist||incoming.some(g=>!body(g).dead)||!able(owner)||
      !pcIds.every(g=>body(g).dead||accounted.has(g)&&able(g)&&inCourt(g)))return false;
    note('relief-assembly',{positions:squares(),members:[...accounted]});
    formation=null;return true;
  }
  function newArrival(ordinary,yes){
    ordinary('ward-turn',turnRefCleric,o=>targetsForTurn(o.actorId),ctx=>{
      const a=body(owner),targets=ctx.attempt.targets,ordinal=intervention+1;
      const raw=lane('west-sear',ordinal).sum(a.p.stat[4],8);
      const saves=targets.map(g=>{
        const mod=Number(hostile.get(g).raw.save?.wis??ability(hostile.get(g).raw.wis));
        const face=lane('west-turn',ordinal,g).die(20);
        return {id:g,feet:dist(owner,g),face,mod,hp:body(g).hp,fail:face+mod<a.p.dc};
      });
      const hits=saves.filter(h=>h.fail).map(h=>({id:h.id,amount:raw,type:'radiant',sourceRef:turnRefCleric,by:owner}));
      return yes(stageHits(hits),{ordinal,saves,hits,raw,balance:a.channel,dc:a.p.dc,wis:a.p.stat[4],origin:coords(owner),positions:squares()});
    },(_, {payload:d})=>{
      intervention++;
      body(owner).channel--;
      applyHits(d.hits);
      for(const h of d.hits)if(!body(h.id).dead){
        body(h.id).incapacitated=true;body(h.id).rev++;drivenOff=true;
      }
      note('relief-turn',{...d,left:body(owner).channel,drivenOff});
    });
    ordinary('ward-muster',turnRefCleric,o=>wardMuster(o.actorId),ctx=>{
      const {path,feet}=ctx.attempt;
      return yes([],{id:ctx.actorId,path,feet});
    },(ctx,{payload:z})=>{
      if(z.feet)w.payStep(z.id,z.feet);
      accounted.add(z.id);formation.places.set(z.id,z.path.at(-1));
      note('relief-step',z);
    });
  }
