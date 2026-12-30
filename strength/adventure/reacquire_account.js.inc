  // The runner and the continuing pursuer have one account each.
  const counts=rr.effort.start.slice(), after=rr.effort.events;
  const bardAtFoot=member('one');
  const coach=bardAtFoot.actor;
  const trueGrant='XPHB:5etools-src/data/class/class-bard.json#/classFeature/28';
  need(traveler==='three'&&['one','examined'].includes(guide)&&coach.p.cls==='Bard'&&coach.p.inspire===6&&
    bardAtFoot.sourceInventory.some(s=>s.resource==='Bardic Inspiration'&&s.sourceRef.sourceId===trueGrant),
    'no source of aid');
  let eventNumber=0, streetGift=null, resumed=0, pendingSave=null;
  const balance=()=>({guide,counts,streetGift,remaining:coach.inspire,eventNumber,resumed,
     speed:[30-5*counts[2],30-5*counts[3]]});
  world('trail-account',CARD,ctx=>{
    const row=after[eventNumber], [when,kind,id]=row;
    need(when===clock(),'missed pursuit turn');
    if(kind==='dash'){
      const [,,,face,stamp]=row;
      need((id===0||id===1)&&counts[2+id]<5&&stamp[id]===counts[id]+1&&
         (face===null)===(stamp[id]<=(id===0?5:4)),'lost Dash or new allowance');
      let cost=0;
      if(face!==null){
        need(Number.isInteger(face)&&face>=1&&face<=20,'Constitution save');
        const passed=face+(id===0?2:1)-2*counts[2+id]>=10;
        if(pendingSave){
          need(id===0&&!passed&&pendingSave[3]==='save'&&pendingSave[0]===when&&pendingSave[5]===face,'unrelated die');
          cost=Number(!pendingSave[9]);
        }else cost=Number(!passed);
      }
      const expected=counts.slice();
      expected[id]++;expected[id+2]+=cost;
      need(isDeepStrictEqual(expected,stamp),'exhaustion reset');
    }else if(kind==='found'){
      need(isDeepStrictEqual(counts,row[4])&&row[3]>row[2],'new pursuit budget');
    }else if(kind==='give'){
      const initial=typeof gift!=='undefined'&&gift;
      need(!streetGift&&(!initial||initial.spent)&&able('one')&&able(traveler)&&
        at('one')==='street'&&available('one')&&at(traveler)===(id<66?'line':id===66?'street':'side')&&
        id>=54&&id<=72&&row[3]===5*Math.max(1,Math.abs(id-66))&&row[3]<=60&&
        coach.inspire>0&&when>7506,'late, doubled or remote encouragement');
    }else if(kind==='spend'){
      const [,,,test,key,r,mod,dc,extra,ok]=row;
      const token=id===1?gift:streetGift;
      need([1,2].includes(id)&&token&&token.target===traveler&&!token.spent&&token.given<=when&&
        when<token.until&&extra>=1&&extra<=6&&r+mod<dc&&(r+mod+extra>=dc)===ok,'bad d6');
      const raw=test==='save'?2:test==='corner'?5:key.startsWith('watch/rope/free/')?3:5;
      need(mod===raw-2*counts[2]&&dc===(test==='save'?10:test==='corner'?13:11),'changed bonus');
    }else need(false,'unknown intervention');
    return {ok:true,apply:true,payload:row};
  },(ctx,d)=>{
    const row=d.payload,[when,kind,id]=row;
    if(kind==='dash'){
      counts.splice(0,4,...row[4]);pendingSave=null;
    }else if(kind==='found')resumed++;
    else if(kind==='give'){
      coach.round();
      need(coach.bonus&&coach.inspire>0,'no bonus action');
      coach.inspire--;coach.bonus=false;
      streetGift={target:traveler,source:trueGrant,given:when,until:when+3600,die:6,spent:null};
    }else{
      const token=id===1?gift:streetGift;
      token.spent=row;
      if(row[3]==='save')pendingSave=row;
    }
    eventNumber++;
  });
  for(const [when]of after)timed(when,'trail-account',CARD);
