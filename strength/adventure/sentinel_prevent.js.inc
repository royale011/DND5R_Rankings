  const wardEnds=new Map(),passedCheck=new Set();
  const heldOff=id=>clock()<(wardEnds.get(id)??0);
  function aware(id){
    return opt.identify&&w.known(id).some(f=>f.subject==='dread-warrior'&&f.predicate==='early-dispel'&&f.value===true);
  }
  function installPrevention(adapters,mutation,yes){
    const spell='Dispel Magic',route='slot';
    adapters.push(mutation('cast-prevent',ref(spell),{
      propose(o){
        const id=o.actorId;
        if(id!=='wizard'||!ready(id)||!current(id)||!aware(id)||held.get(id).size>=2||
          firstSeen===null||clock()!==firstSeen+12||!body(id).prepared.has(spell))return [];
        const seen=visibleTargets(id).filter(g=>incoming.includes(g)&&kind(g)==='Dread Warrior'&&able(g));
        if(seen.length!==1||dist(id,seen[0])>120)return [];
        const m=member(id);
        return m.sourceInventory.filter(x=>x.resource===spell&&x.grantId).flatMap(({grantId})=>
          m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot()).filter(x=>
            x.cost.channel==='main'&&x.cost.duration===6&&x.cost.route===route&&x.cost.rank===5)
            .map(x=>({spell,route,grantId,rank:x.cost.rank,target:seen[0]})));
      },
      precheck(o,d){
        if(!this.propose(o).some(x=>Object.entries(x).every(([k,v])=>d[k]===v)))throw Error('bad prevention');
        return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId:d.grantId,route,rank:d.rank}}};
      },
      resolve(ctx){
        const target=ctx.attempt.target,id=ctx.actorId;
        if(!ctx.paid||ctx.attempt.rank!==5||!visible(id,target))throw Error('unpaid prevention');
        return yes([],{actor:id,target,grantId:ctx.attempt.grantId,rank:5,from:coords(id),to:coords(target),distance:dist(id,target),
          start:clock(),end:clock()+60,seen:true,prepared:body(id).prepared.has(spell),known:aware(id)});
      },
      apply(ctx,{payload}){
        bell(ctx.actorId,'spell');
        wardEnds.set(payload.target,payload.end);
        note('precaution',payload);
      }
    }));
  }
