  // A single allied Death Ward in the gatehouse. The target is at arm's
  // reach before entry. Reapplication, stacking and further grants are off.
  let deathShield=null;
  function protectedNow(id){
    return !!deathShield&&deathShield.target===id&&!deathShield.used&&clock()<deathShield.until;
  }
  const handRef='XPHB:5etools-src/data/spells/spells-xphb.json#/spell/91';
  adapters.push(mutation('cast-death-ward',handRef,{
    propose(o){
      const id=o.actorId,spell='Death Ward',route='slot',m=member(id);
      if(id!=='cleric'||deathShield||applied||clock()>12||!gathered()||!channel(id,'main'))return [];
      return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
        m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot())
          .filter(q=>q.cost.channel==='main'&&q.cost.duration===6&&q.cost.route===route&&q.cost.rank===4)
          .flatMap(()=>pcIds.map(target=>({spell,grantId,route,target,rank:4}))));
    },
    precheck(o,d){
      need(this.propose(o).some(x=>equal(x,clean(d))),'no Death Ward');
      const {spell,grantId,route,rank}=d;
      return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
    },
    resolve(ctx){
      need(ctx.paid&&gathered()&&!deathShield&&horizon<=clock()+28800,'unsupported duration');
      return yes([],{target:ctx.attempt.target,since:clock(),until:clock()+28800});
    },
    apply(ctx,{payload}){
      deathShield={...payload,used:false};applied=true;
      notes('ward-paid',{...payload,by:ctx.actorId,slots:[...body(ctx.actorId).slots]});
    }
  }));
  function spendWard(a,h,before){
    need(protectedNow(h.id)&&before.hp>0&&a.hp===0&&!a.temp,'wrong deathShield trigger');
    deathShield.used=true;
    // The check for concentration uses the original damage. No death,
    // dropped gear, unconsciousness, or re-grant of an action intervenes.
    a.hp=1;a.dead=false;
    notes('ward-used',{target:h.id,from:h.by??null,point:at(h.id),before:before.hp,amount:h.amount,
       after:a.hp,held:[...held.get(h.id)],concentration:a.con||null,expires:deathShield.until});
  }
