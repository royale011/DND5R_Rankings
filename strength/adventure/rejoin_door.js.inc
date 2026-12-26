  function savior(){
    const member='wizard',gate='white35/32';
    const present=id=>where(p,id)==='white35-rim';
    if(!present(member)||p.view(member).own.state.hp)return false;
    options.check('white');
    if(options.white==='fight'){
      if(!fight(p,{rounds:18,returning:true})||!p.view(member).own.state.hp)return false;
    }else{
      p.turn('cleric',v=>{
        if(v.visible.at!=='white35-rim')return null;
        const cast=help('cleric',v);
        if(cast?.adapterId==='cast-healing-word')return cast;
        return v.attempts.find(is('2e-dodge'))??null;
      });
    }
    const keeper=options.white==='relay'?'rogue':member;
    const release=id=>{
      let withdrawn=false;
      p.turn(id,v=>{
        if(v.visible.at!=='white35-rim')return null;
        if(v.visible.prone)return v.attempts.find(is('stand'))??null;
        if(id===keeper&&!v.visible.held.includes(key))
           return v.attempts.find(is('take',{item:key,channel:'free'}))??null;
        if(id===keeper&&v.visible.gates.some(g=>g.id===gate&&g.fieldActive))
           return v.attempts.find(is('second-interaction',{gate}))??v.attempts.find(is('apply-key',{gate,key}))??null;
        if(!withdrawn){
          const d=v.attempts.find(is('2e-disengage'));
          if(!d)return null;
          withdrawn=true;return d;
        }
        return v.attempts.find(is('cross-white',{gate}))??null;
      });
      return where(p,id)==='white32-rim';
    };
    release(keeper);
    if(!p.view(keeper).visible.gates.some(g=>g.id===gate&&!g.fieldActive))return false;
    // The active holder can be on either side. Avoid starting an ally's
    // second turn early merely because the last person was healed.
    for(const id of others)if(id!==keeper&&present(id)&&!release(id))return false;
    if(present(keeper)&&!release(keeper))return false;
    if(keeper!==member&&!select(p,keeper,'give',{item:key,target:member}))return false;
    return party.every(g=>where(p,g)==='white32-rim')&&p.view(member).visible.held.includes(key);
  }
  if(!act('wizard',true,post==='far')){
    if(!savior())return 'white gate permission';
  }else for(const id of others){
    if(id==='wizard'&&post==='far')continue;
    if(!act(id,false,true))return 'white gate crossing';
  }
