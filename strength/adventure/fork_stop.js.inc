  // Condition: a screened bend 120 feet behind the guarded entrance.
  // Nobody may count moving, lighting a torch or casting as resting.
  let stopSlot=null;
  for(const [key,from,to] of [['to-bend','threshold','trail-camp'],['from-bend','trail-camp','threshold']]){
    const ready=()=>!!stopSlot&&!driver&&ids.every(id=>here(id,from));
    action(key,'movement',o=>yes(ready()&&o.actorId===ids[0]),ctx=>{
      need(ready()&&ctx.now-ctx.startedAt===stopSlot.sec,'interrupted move');
      return apply([transfer(from,to,ids,ctx.positions)]);
    },{duration:()=>stopSlot.sec,channel:'exclusive',onApply:ctx=>{
      stopSlot[key]=ctx.now;npc.relocated(to,ids);
    }});
  }
  function beforeWest(){
    if(!deal.pauseAtBend)return false;
    need(!driver&&ids.every(id=>here(id,'threshold'))&&trip.exit&&['tend','controlled'].includes(trip.exit.stop),
      'not safe to leave');
    const resources=()=>ids.map(id=>{
      const a=actor(id);
      return {id,max:a.p.hp,hp:a.hp,hd:a.hd,slots:a.slots.slice(),recovery:a.used.has('recovery'),
        type:a.p.cls,cap:a.p.slots.slice(),speed:a.p.speed};
    });
    const before=resources();
    const value=before.some(a=>a.hd>0&&a.hp+2<a.max||
      (a.type==='Warlock'||a.type==='Wizard'&&!a.recovery)&&a.slots[0]<a.cap[0]);
    trip.bend={before,value,decided:s.now,stock:{...stock}};
    if(!value)return false;
    stopSlot=trip.bend;
    stopSlot.sec=6*Math.ceil(120/Math.min(...before.map(a=>a.speed)));
    paidRoad('to-bend');
    wait(Math.max(s.now,...ids.map(i=>s.nextOwnTurnAt(i))));
    stopSlot.start=s.now;
    for(const k of ids)h.party.rests.begin(k,'short',{site:'trail-camp'});
    wait(s.now+H);
    for(const k of ids){
      const receipt=h.party.rests.finish(k);
      need(receipt.status==='finished'&&h.party.rests.apply(receipt.recovery).status==='applied','partial pause');
    }
    stopSlot.after=resources();
    stopSlot.finish=s.now;
    need(equal(stopSlot.stock,stock),'free inventory');
    paidRoad('from-bend');
    return true;
  }
