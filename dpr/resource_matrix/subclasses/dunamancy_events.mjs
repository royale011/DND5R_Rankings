/* Only invoked for the marked EGW spell. Each surviving target keeps its own
   state across rounds; an ordinary damage or save job never visits this code. */
export function dunamancy(e,state,{random,pool,saveProbability,saves,hp,count,dmg,marked,markedTurn}){
  const fail=(event,t,bonus=saves[event.stat])=>
    Boolean(event.teamAutoFailMask & (1<<t)) || random()<saveProbability(event,bonus,t,
      Boolean(event.spell && (marked[t]||markedTurn?.[t])));
  const amount=(n,face)=>pool([[n,face,1]]).roll();
  if(e.dunamancy==="realityStart"){
    state.reality=fail(e,0);
    return;
  }
  if(e.dunamancy==="realityTick"){
    if(!state.reality)return;
    const face=1+Math.floor(random()*10);
    if(face<=2)dmg[0]+=amount(6,12);
    else if(face<=5){
      const v=amount(8,12);
      dmg[0]+=fail({...e,stat:"dex"},0)?v:Math.floor(v/2);
    }else dmg[0]+=amount(10,12);
    state.reality=fail({...e,stat:"wis"},0);
    return;
  }
  if(e.dunamancy==="voidTick"){
    state.voidPosition??=Array(count).fill(0); // inside, outside within pull, or escaped
    for(let t=0;t<count;t++){
      let pos=state.voidPosition[t];
      if(pos===2)continue;
      if(pos===1&&!fail(e,t)){state.voidPosition[t]=2;continue;}
      dmg[t]+=amount(5,10);
      // Spending its action can remove the restraint with a Strength check,
      // distinct from the pull save. At the near edge it can then leave the sphere.
      const check=1+Math.floor(random()*20)+e.escapeMod;
      state.voidPosition[t]=check>=e.dc?1:0;
    }
    return;
  }
  if(e.dunamancy==="tetherStart"){
    state.tether=fail(e,0)&&fail(e,1);
    return;
  }
  if(e.dunamancy==="tetherArea"){
    // One damage roll for an area. Each creature saves separately. A transferred
    // amount is the same damage event and is never sent back a second time.
    const rolled=e.normal.roll()+(e.flat||0)+(e.spellRider?e.spellRider.roll():0);
    for(let t=0;t<count;t++){
      const raw=fail(e,t)?rolled:(e.half?Math.floor(rolled/2):0);
      dmg[t]+=raw;
      if(t<2&&state.tether){
        dmg[1-t]+=raw;
        if(dmg[0]>=hp||dmg[1]>=hp)state.tether=false;
      }
    }
    return;
  }
  throw new Error("unknown dunamancy event "+e.dunamancy);
}

