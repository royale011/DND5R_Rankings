  // The party can assemble together before activating the entry circle. No
  // applications during combat, repeated benefits or assumed free components.
  let applied=false;
  const aidSource='XPHB:5etools-src/data/spells/spells-xphb.json#/spell/1';
  const gathered=()=>pcIds.every(i=>able(i)&&at(i)==='gatehouse');
  const formations=pcIds.map(omit=>pcIds.filter(i=>i!==omit));
  adapters.push(mutation('cast-aid',aidSource,{
    propose(o){
      const id=o.actorId,m=member(id);
      if(id!=='cleric'||applied||!current(id)||!channel(id,'main')||!gathered()||clock()>12)return [];
      const spell='Aid',route='slot';
      return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
        m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot())
         .filter(q=>q.cost.channel==='main'&&q.cost.duration===6&&q.cost.route===route&&q.cost.rank>=2&&q.cost.rank<=5)
         .flatMap(q=>formations.map(targets=>({spell,grantId,route,targets,rank:q.cost.rank}))));
    },
    precheck(o,d){
      need(this.propose(o).some(x=>equal(x,clean(d))),'unavailable Aid');
      const {spell,grantId,route,rank}=d;
      return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
    },
    resolve(ctx){
      need(ctx.paid&&!applied&&gathered()&&horizon<=clock()+28800,'unsupported buff window');
      const {rank,targets}=ctx.attempt;
      return yes([],{rank,targets,amount:5*(rank-1),end:clock()+28800});
    },
    apply(ctx,{payload}){
      const {amount,targets}=payload;
      const covered=targets.map(id=>{
        const a=body(id),before=health(id);
        // Each member owns its own mutable profile, checked below. Never modify
        // the frozen roster or carry the increase to a second opening.
        a.p.hp+=amount;a.hp+=amount;
        const after=health(id);
        need(after.hp===before.hp+amount&&after.maxHp===before.maxHp+amount,'lost benefit');
        return {id,before,after};
      });
      applied=true;
      notes('early-aid',{...payload,actor:ctx.actorId,covered});
    }
  }));
