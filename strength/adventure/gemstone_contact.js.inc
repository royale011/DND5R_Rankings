  // Paid guard actions before the runner crosses into V12. A knock-out
  // drops a hand-held egg, but never takes it from the pedestal.
  const galleryHits=[];
  const openingBlows=rr.intercept;
  world('gallery-contact',CARD,ctx=>{
    const row=openingBlows[galleryHits.length];
    const [t,id,src,target,face,damage,weapon,hp,down]=row;
    const carrier=member(traveler).actor;
    need(clock()===t&&at(id)==='gallery'&&['wing-guard','wing-partner'].includes(id)&&
      at(traveler)==='gallery'&&able(traveler)&&Math.max(...target.map((v,i)=>Math.abs(v-src[i])))===1,
      'guard did not reach the carrier');
    need((face+3>=13)===(damage>0)&&(weapon||!damage||damage===2)&&
      down===(damage>=carrier.hp)&&hp===Math.max(1,carrier.hp-damage),'invalid hit');
    const effects=[];
    if(down&&pos(egg).holder===traveler)effects.push(custody(egg,'gallery',traveler,null));
    return {ok:true,apply:true,effects,payload:row};
  },(ctx,d)=>{
    const row=d.payload;
    member(traveler).actor.hp=row[7];
    if(row[8]){prone.add(traveler);unconsciousRunner=true;}
    galleryHits.push([row[0],row[1],row[7],row[8]]);
  });
  for(const [atTime]of openingBlows)timed(atTime,'gallery-contact',CARD);
