  // The giant remembers attackers, not their destination. Only resolve
  // this optional search after losing contact and finding sign in room 35.
  let checkDue=null,advanceDue=null,readTrail=false,spentAt=null;
  const tracks=new Set();
  function installSearch(npcAction,yes){
    npcAction('look-for-trail','area35',id=>id===subject&&at(id)==='area35'&&
        checkDue===clock()&&able(id)&&channel(id,'main')?[{}]:[],()=>{
      const r=lane('room-35-tracks',subject);
      const dice=[r.die(20),...(tracks.size>1?[r.die(20)]:[])];
      const mod=ability(hostile.get(subject).raw.wis);
      return yes([],{mod,dice,n:tracks.size,dc:15,found:tracks.size>0&&Math.max(...dice)+mod>=15});
    },(ctx,{payload})=>{
      readTrail=payload.found;
      note('sign-check',payload);
    });
    npcAction('pursuit-dash','area35',id=>id===subject&&opt.trace==='clear'&&
       checkDue===clock()&&at(id)==='area35'&&channel(id,'main')?[{}]:[],()=>yes(),()=>{
        readTrail=tracks.size>0;
        note('sign-clear',{n:tracks.size,found:readTrail});
    });
    npcAction('backtrack','area35',id=>id===subject&&checkDue===clock()&&
        at(id)==='near35'&&able(id)?[{}]:[],()=>yes([move([subject],'near35','area35')]),()=>{
      note('sign-step',{to:'area35',feet:15});
    },'movement');
    npcAction('move-north','area35',id=>id===subject&&readTrail&&at(id)==='area35'&&able(id)?[{}]:[],
      ()=>yes([move([subject],'area35','white35-rim')]),()=>{
        note('sign-step',{to:'white35-rim',feet:10});
    },'movement');
    npcAction('take-north','area35',id=>id===subject&&readTrail&&at(id)==='white35-rim'&&
      able(id)&&!gateState().fieldActive('white35/32')?[{}]:[],()=>{
        const cross=gateState().whiteCrossing(subject,'white35/32');
        if(cross.blocked||cross.landing!=='white32-rim')throw Error('closed pursuit');
        return yes([move([subject],'white35-rim',cross.landing)]);
      },()=>{
        note('sign-step',{to:'white32-rim',feet:10,key:held.get(subject).has('key-troll')});
      },'movement');
  }
  function pursue(){
    if(!able(subject))return;
    if(checkDue===clock()){
      if(!intruders.some(i=>able(i)&&visible(subject,i))&&at(subject)==='near35'){
        spentAt=clock();act(subject,['backtrack',opt.trace==='clear'?'pursuit-dash':'look-for-trail','move-north']);
        if(readTrail){
          advanceDue=clock()+(opt.trace==='clear'?0:6);
          if(advanceDue!==clock())enqueue(advanceDue);
        }
      }
      checkDue=null;
    }
    if(advanceDue===clock()){
      const steps=['take-north','2e-guard-move'];
      if(gateState().fieldActive('white35/32'))steps.unshift('apply-key');
      if(opt.trace!=='clear')steps.push('2e-guard-attack');
      spentAt=clock();act(subject,steps);
      note('sign-reached',{where:at(subject),seen:intruders.filter(i=>visible(subject,i)&&able(i))});
      advanceDue=null;
    }
  }
