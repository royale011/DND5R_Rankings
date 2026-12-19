  // Pressure only: a seen, compact group in 10b; no surprise roll,
  // seven visible, distinct casters 30 feet away before any PC turn.
  // Each creature's spell has its own window. No advance spell name.
  h.waitOutside(6);
  const casters=h.party.actors;
  const group=m=>m.actor;
  const priest=casters[1].actor;
  const aura=()=>priest.p.cls==='Paladin'&&priest.hp>0?5:0;
  const raw=(size,...parts)=>face(q.seed,size,'flameskulls',...parts);
  const used=new Set();
  let defy=3;
  const offer=(member,i)=>{
    const a=group(member),spell='Counterspell';
    if(a.hp<=0||a.dead||!a.react||!a.prepared.has(spell)||used.has(member.id)||!member.io.snapshot().state.inventory.freeHand)return;
    return atTrigger(a,{spell},()=>{
      const state=member.io.snapshot(),offers=[];
      for(const g of member.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes('slot'))){
        const req={actorId:member.id,claim:{spell,route:'slot',grantId:g.grantId}};
        for(const item of member.io.enumerate(req,state)){
          if(item.cost.channel==='reaction' && item.cost.duration===0)offers.push({req,item});
        }
      }
      offers.sort((a,b)=>a.item.cost.rank-b.item.cost.rank);
      if(!offers.length)return;
      const {req,item}=offers[0];
      assert.ok(member.io.commit(req,{...item,expectedVersion:state.version}));
      assert.equal(a.react,false);
      used.add(member.id);
      const rolls=[0,1].map(j=>raw(20,i,'resist',j));
      return {id:member.id,rank:item.cost.rank,dc:a.p.dc,rolls,cancel:Math.max(...rolls)+2<a.p.dc};
    });
  };
  const log=[];
  for(let i=0;i<7;i++){
    if(casters.every(m=>m.actor.dead))break;
    // A fresh hostile turn clears only the per-turn slot marker.
    casters.forEach(m=>{m.actor.slotTurn=false;});
    let reply=null;
    if(q.policy==='interrupt'){
      for(const m of casters){reply=offer(m,i)??null;if(reply)break;}
    }
    if(reply?.cancel){log.push({i,reply,slotSpent:false});continue;}
    const dice=Array.from({length:8},(_,j)=>raw(6,i,'area',j));
    const sum=dice.reduce((x,y)=>x+y,0),plus=aura(),wounds=[];
    for(const m of casters){
      const a=m.actor;
      if(a.dead)continue;
      const id=m.id,prev=a.hp;
      const mod=a.p.save[1]-(a.p.cls==='Paladin'?5:0)+plus;
      const adv=a.p.cls==='Barbarian'&&prev>0;
      const rolls=prev?Array.from({length:adv?2:1},(_,j)=>raw(20,i,'save',id,j)):[];
      let ok=!!prev&&Math.max(...rolls)+mod>=13;
      let reroll=null;
      if(!ok&&a.p.cls==='Fighter'&&prev>0&&defy>0){
        reroll=raw(20,i,'retry',id);defy--;ok=reroll+mod+17>=13;
      }
      const evade=a.p.cls==='Rogue'&&!!prev;
      const amount=evade?(ok?0:Math.floor(sum/2)):(ok?Math.floor(sum/2):sum);
      if(prev)a.hit(amount,null);
      else injureAtZero(a,amount,false);
      wounds.push({id,prev,mod,rolls,ok,reroll,evade,amount,after:a.hp,dead:a.dead,failures:a.failures});
    }
    log.push({i,reply,slotSpent:true,dice,sum,plus,wounds});
  }
  return {q,rankEligible:false,complete:false,log,before,preparation,after:state(h),
     armor:h.result().payments.map(e=>[e.id,e.actor,e.at,e.cost.slotRank,e.cost.spell])};
