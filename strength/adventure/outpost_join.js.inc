  const post=[];
  const where=()=>Object.fromEntries(roster.map(id=>[id,zone(id)]));
  const readyPost=id=>phase==='rally' && able(id);
  const port='retreat-safe',north='11a';
  const doorMove=(id,to)=>({kind:'transfer',mode:'teleport',ids:[id],from:zone(id),to,capacity:1,loads:[{id,units:1}]});
  // Known clear landing pads at both sites, adjacent willing participants.
  // Each spell moves its caster, never a lone remote passenger.
  const gather=cast('rally-pair','Dimension Door',o=>readyPost(o.actorId)&&zone(o.actorId)===port?
    roster.filter(k=>zone(k)===port&&(k===o.actorId||able(k))):[],ctx=>{
      const id=ctx.actorId,t=ctx.attempt.target,group=t===id?[id]:[id,t];
      return {ok:true,apply:true,effects:group.map(k=>doorMove(k,north))};
    },ctx=>post.push([clock(),ctx.actionId,ctx.actorId,'go',ctx.attempt.target,ctx.attempt.rank]));
  const returnAlone=cast('rally-back','Dimension Door',o=>readyPost(o.actorId)&&zone(o.actorId)===north&&
    roster.some(k=>zone(k)===port)?[o.actorId]:[],
    ctx=>({ok:true,apply:true,effects:[doorMove(ctx.actorId,port)]}),
    ctx=>post.push([clock(),ctx.actionId,ctx.actorId,'back',ctx.actorId,ctx.attempt.rank]));
  const afterCare=cast('rally-care','Cure Wounds',o=>readyPost(o.actorId)&&zone(o.actorId)===north?
    roster.filter(k=>zone(k)===north&&!member(k).actor.dead&&member(k).actor.hp===0):[],
    ctx=>({ok:true,apply:true}),ctx=>{
      const id=ctx.actorId,t=ctx.attempt.target,rank=ctx.attempt.rank;
      const rolls=Array.from({length:2*rank},(_,j)=>rallyDie(seed,id,t,j));
      const plus=member(id).actor.p.prime;
      const restored=healAmount(member(t).actor,rolls.reduce((x,y)=>x+y,plus));
      post.push([clock(),ctx.actionId,id,'care',t,rank,rolls,plus,restored]);
    });
  function followup(){
    need(!active&&!pending&&exit?.finished()&&phase==='segment','battle still running');
    const eligible=roster.filter(id=>id!=='rogue').every(id=>zone(id)===port&&!member(id).actor.dead&&
         (member(id).actor.hp>0||member(id).actor.stable));
    const before=where();
    const log={before,eligible,spent:post,meeting:null,after:before,completed:false};
    if(!eligible)return log;
    phase='rally';
    // The first agreed pickup is on the fifth turn or a later fresh
    // turn, after the local party has withdrawn. Nobody acts twice.
    session.advanceTo(Math.max(entryAt+24,clock()+6));
    const offer=(id,tag,t)=>view(id).attempts.filter(d=>d.adapterId===tag&&d.target===t)
      .sort((a,b)=>a.rank-b.rank)[0];
    const pay=(id,d)=>{if(!d)return false;const [ticket]=quotes(id,d);need(ticket,'lost fare');commit(ticket);return true;};
    // Prefer two independent casters to paying a third spell to return.
    const initial=roster.filter(id=>zone(id)===port);
    const casters=initial.filter(id=>able(id)&&member(id).actor.prepared.has('Dimension Door')&&
      member(id).actor.slots.slice(3).some(n=>n>0));
    log.departure=clock();log.casters=casters;
    let one=null;
    for(const id of casters){
      if(zone(id)!==port)continue;
      const t=initial.find(k=>!casters.includes(k)&&zone(k)===port&&able(k))
        ??initial.find(k=>k!==id&&zone(k)===port&&able(k))??id;
      begin(id);const moved=pay(id,offer(id,'rally-pair',t));end();
      if(moved)one=id;
    }
    const left=initial.filter(t=>zone(t)===port);
    if(left.length===1 && one && able(left[0])&&member(one).actor.slots.slice(3).reduce((a,b)=>a+b,0)>=2){
      session.advanceTo(clock()+6);
      begin(one);const out=pay(one,offer(one,'rally-back',one));end();
      if(out){
        session.advanceTo(clock()+6);
        begin(one);pay(one,offer(one,'rally-pair',left[0]));end();
      }
    }
    log.after=where();
    if(roster.every(t=>zone(t)===north && !member(t).actor.dead)){
      log.meeting=clock();log.completed=true;
      for(const id of roster){
        if(!able(id)||!member(id).actor.prepared.has('Cure Wounds'))continue;
        const t=roster.find(k=>!member(k).actor.hp&&!member(k).actor.dead);
        if(!t)break;
        session.advanceTo(clock()+6);
        begin(id);pay(id,offer(id,'rally-care',t));end();
      }
    }
    log.end=clock();
    return log;
  }
