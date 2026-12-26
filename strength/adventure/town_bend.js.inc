  let reserveTrip=null;
  action('to-bend','movement',o=>yes(reserveTrip?.going&&o.actorId===reserveTrip.lead&&
     reserveTrip.crew.every(k=>at(k)==='threshold')),ctx=>{
     const c=reserveTrip;
     need(ctx.now-ctx.startedAt===c.seconds&&foot(),'unpaid detour');
     return apply([transfer('threshold','trail-camp',c.crew,ctx.positions)],{});
  },{channel:'exclusive',duration:()=>reserveTrip.seconds,onApply:ctx=>{
     const c=reserveTrip;c.going=false;c.arrived=ctx.now;
     npc.relocated('trail-camp',c.crew);
     for(const id of ids)npc.prone.delete(id);
  }});
  action('back-from-bend','movement',o=>yes(reserveTrip?.returning&&o.actorId===reserveTrip.lead&&
     reserveTrip.crew.every(k=>at(k)==='trail-camp')),ctx=>{
     const c=reserveTrip;
     need(ctx.now-ctx.startedAt===c.back&&foot()&&c.finish<=ctx.startedAt,'incomplete break');
     return apply([transfer('trail-camp','threshold',c.crew,ctx.positions)],{});
  },{channel:'exclusive',duration:()=>reserveTrip.back,onApply:ctx=>{
     const c=reserveTrip;c.returning=false;c.joined=ctx.now;npc.relocated('threshold',c.crew);
  }});
  function breakAtBend(){
    const operations=journal().post.operation;
    need(!driver&&!s.nativeActive&&!reserveTrip&&ids.every(i=>here(i,'threshold'))&&
        ['controlled','tend'].includes(operations.stop),'unsafe departure');
    const allies=porters().filter(t=>able(t)&&at(t.id)==='threshold').map(t=>t.id);
    need(allies.length===2,'no watch');
    // Eligibility is the actual state when everyone could enter the western passage.
    // No H4 die, later target, outcome, or ability to relay a warning is inspected.
    const a=dayView();
    const reason=a.filter(t=>t.hd&&t.hp+2<t.max||t.slot<t.cap&&t.cap>0&&t.restores).map(t=>t.id);
    if(!reason.length)return false;
    const c=reserveTrip=trip.bend={lead:ids[0],origin:s.now,going:true,reason,allies,
       crew:ids.concat(allies),pre:a,stock:{...stock},beforeLight:light};
    // Walk back across ground already traversed, then 120 feet to the stop.
    // Budget a minute to leave the secured post, a minute to regain it.
    c.back=60+6*Math.ceil(120/Math.min(...ids.map(id=>actor(id).p.speed)));
    c.seconds=c.back+npc.standingDelay(ids);
    const walk=key=>{
      const d=view(c.lead).attempts.find(v=>v.adapterId===key);
      need(d,'unavailable '+key);
      const span=start(c.lead,d);wait(s.now+span);
      need(lastAction(c.lead)?.status==='completion','unpaid '+key);
    };
    walk('to-bend');
    c.start=s.now;
    for(const id of ids)h.party.rests.begin(id,'short',{site:at(id)});
    wait(c.start+H);
    c.finish=s.now;
    for(const id of ids){
      const pay=h.party.rests.finish(id);
      need(pay.status==='finished'&&h.party.rests.apply(pay.recovery).status==='applied','no rest');
    }
    c.post=dayView();c.afterStock={...stock};
    c.returning=true;walk('back-from-bend');
    need(light<=s.now&&equal(c.stock,stock),'free renewal');
    mark('bend');
    return true;
  }
  function dayView(){
    return ids.map(id=>{
      const a=actor(id),wizard=a.p.cls==='Wizard';
      return {id,hp:a.hp,max:a.p.hp,hd:a.hd,slot:a.slots[0]??0,cap:a.p.slots[0]??0,
         restores:a.p.cls==='Warlock'||wizard&&held('spellbook')===id&&!a.used.has('recovery'),
         role:a.p.cls,book:wizard&&held('spellbook')===id};
    });
  }
