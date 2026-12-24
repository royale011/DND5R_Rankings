  // Enemy attacks are committed first. Reaction payment, if any, is a
  // distinct Session action between the hit roll and the damage roll.
  const forceCaster='wizard',forceSpell='Shield';
  const shieldSource='XPHB:5etools-src/data/spells/spells-xphb.json#/spell/304';
  let pendingBlow=null,gatePrompt=null,protection=null,forceCount=0;
  const ownMarker=()=>session().lastOwnTurn(forceCaster)?.id??'before-first-turn';
  function installShield(adapters,mutation,yes){
    adapters.push(mutation('cast-shield',shieldSource,{
      propose(o){
        if(!gatePrompt||o.actorId!==forceCaster||!canAct(o.actorId)||!body(o.actorId).react)return [];
        const m=member(forceCaster),spell=forceSpell,route='slot';
        return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
          m.io.enumerate({actorId:m.id,claim:{spell,grantId,route}},m.io.snapshot())
           .filter(q=>q.cost.channel==='reaction'&&q.cost.duration===0&&q.cost.rank<=gatePrompt.limit)
           .map(q=>({spell,grantId,route,rank:q.cost.rank,opportunityId:gatePrompt.id,target:forceCaster})));
      },
      precheck(o,d){
        if(!gatePrompt||!this.propose(o).some(x=>Object.entries(x).every(([k,z])=>d[k]===z)))throw Error('no reaction');
        const {spell,grantId,route,rank}=d;
        return {channel:'reaction',afterEnemyHit:true,duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
      },
      resolve(ctx){
        if(!ctx.paid||!gatePrompt||ctx.opportunity.id!==gatePrompt.id||body(forceCaster).react)throw Error('unpaid reaction');
        return yes([],{marker:ownMarker(),when:clock(),id:gatePrompt.id,rank:ctx.attempt.rank});
      },
      apply(ctx,{payload}){protection=payload;}
    }));
  }
  function shieldOnHit(q,strike){
    if(q.target!==forceCaster)return;
    const hero=body(forceCaster),s=session(),marker=ownMarker();
    const prior=!!protection&&protection.marker===marker&&clock()<=protection.when+6;
    const edge=q.edge,face=edge>0?Math.max(...q.faces):Math.min(...q.faces);
    const total=face+q.mod,raw=q.hit,crit=q.critical,points=hero.hp;
    const old=hero.slots.slice(),own=!!hero.slotTurn,allowed=!!hero.react;
    const publicRoll=opt.shield==='open';
    // A hidden table reveals only a hit. A visible table explicitly
    // announces the result, including a natural 20. No damage is available.
    const observation=publicRoll?{hit:raw,total,twenty:face===20,ac:q.ac}:{hit:raw};
    const use=opt.shield!=='off'&&observation.hit&&(!publicRoll||!observation.twenty&&observation.total<observation.ac+5);
    let cast=null;
    if(!prior&&use&&allowed&&canAct(forceCaster)&&s.canReactNow(forceCaster)){
      const limit=opt.shield==='second'?2:1;
      const id='guard-hit-'+(++forceCount);
      gatePrompt={id,limit};
      try{
        atTrigger(hero,{spell:forceSpell},()=>{
          const d=s.view(forceCaster).attempts.filter(z=>z.adapterId==='cast-shield').sort((x,y)=>x.rank-y.rank)[0];
          if(!d)return;
          const [offer]=s.quotes(forceCaster,d);
          if(!offer)return;
          s.declareOpportunity({id,at:clock(),until:clock()+1,actorId:forceCaster,sourceRef:shieldSource});
          s.start(offer);s.advanceTo(clock());
          if(!protection||protection.id!==id||hero.react||!!hero.slotTurn!==own)throw Error('reaction mismatch');
          cast=protection.rank;
        });
      }finally{gatePrompt=null;}
    }
    const boosted=prior||cast!==null;
    const stopped=boosted&&raw&&face!==20&&total<q.ac+5;
    if(stopped){q.hit=false;q.critical=false;}
    note('shield-window',{attacker:q.actor,marker,strike,ac:q.ac,total,face,crit,raw,boosted,cast,
       allowed,prior,stopped,points,own,old,slots:hero.slots.slice(),observation});
    return raw;
  }
