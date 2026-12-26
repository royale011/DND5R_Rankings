  // One dart to each visible target. No amount of true HP enters the
  // declaration. With fewer than three distinct targets keep other actions.
  function spreadOptions(id){
    if(id!=='wizard'||!ready(id)||!opt.split||!opt.identify||
       !w.known(id).some(z=>z.predicate==='relay-danger'&&z.value===true))return [];
    const targets=visibleTargets(id).filter(g=>incoming.includes(g)&&able(g)&&meter(id,at(g))<=120);
    const priority=targets.filter(g=>kind(g)==='Dread Warrior'&&body(g).hp*2<=body(g).maxHp);
    if(priority.length<2)return [];
    const pool=[...priority,...targets.filter(g=>!priority.includes(g))];
    const m=member(id),spell='Magic Missile',route='slot';
    const options=m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
      m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot())
        .filter(t=>t.cost.route===route&&t.cost.duration===6&&t.cost.channel==='main'&&
           t.cost.rank<=2&&t.cost.rank+2<=pool.length)
        .map(t=>({spell,route,grantId,rank:t.cost.rank,targets:pool.slice(0,t.cost.rank+2)})));
    const enough=options.filter(x=>x.targets.length>=priority.length);
    return (enough.length?enough:options).sort((x,y)=>x.rank-y.rank).slice(0,1);
  }
  function installSpread(adapters,mutation,yes){
    adapters.push(mutation('cast-dart-spread',ref('Magic Missile'),{
      propose:o=>spreadOptions(o.actorId),
      precheck(o,d){
        const {spell,grantId,route,rank}=d;
        if(!this.propose(o).some(x=>x.grantId===grantId&&x.route===route&&x.rank===rank&&spell===x.spell&&
          JSON.stringify(x.targets)===JSON.stringify(d.targets)))throw Error('unavailable missiles');
        return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
      },
      resolve(ctx){
        const {rank,targets}=ctx.attempt,id=ctx.actorId;
        if(!ctx.paid||targets.length!==rank+2||new Set(targets).size!==targets.length)throw Error('unpaid volley');
        const seen=targets.map(g=>({id:g,source:coords(id),point:coords(g),distance:meter(id,at(g)),
            bloody:body(g).hp*2<=body(g).maxHp,threat:kind(g)==='Dread Warrior'}));
        const hits=targets.map(g=>hit(g,1+lane('west-dart',id,g).die(4),'force','Magic Missile',{by:id}));
        return yes(stageHits(hits),{hits,seen,rank});
      },
      apply(ctx,{payload}){
        bell(ctx.actorId,'spell');applyHits(payload.hits);
        note('spread',{...payload,actor:ctx.actorId});
      }
    }));
  }
