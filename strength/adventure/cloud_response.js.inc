// Visibility never decides that a silent battlefield has been cleared.
function continueCloud(p){
  const seen=v=>v.visible.enemies.filter(t=>!t.down||t.unstable);
  const awake=()=>party.filter(g=>p.view(g).own.state.hp);
  const visibleThreat=()=>awake().some(g=>seen(p.view(g)).length);
  const fog=()=>p.view('wizard').visible.fog;
  function strategy(id,v){
    const f=v.visible.fog, get=name=>v.attempts.find(is(name));
    if(!v.own.state.hp)return;
    if(f.engulfed){
      if(f.response==='dispel'&&get('cast-clear-cloud'))return get('cast-clear-cloud');
      if(get('stand'))return get('stand');
      if(f.response!=='hold'&&get('court-step'))return get('court-step');
      return get('2e-dodge');
    }
    if(!f.active&&!seen(v).length&&f.away)return get('stand')??get('court-step');
    return respond(id,v,seen);
  }
  for(let i=0;i<32;i++){
    for(const id of party)p.fogTurn(id,v=>strategy(id,v));
    if(!fog().active){
      if(!awake().length){
        p.lastChance();
        if(!awake().length)return 'alarm casualties';
        continue;
      }
      if(!visibleThreat()&&!awake().some(id=>p.view(id).visible.fog.away)){
        if(p.consolidate())return null;
        // Pay the approach and the Help action. No free retrieval or wake-up.
        for(let n=0;n<4;n++){
          p.waitRound();
          let treated=false;
          for(const id of awake())p.turn(id,v=>{
            const has=name=>v.attempts.find(is(name));
            if(has('stand'))return has('stand');
            if(v.visible.held.includes('shortbow')&&has('stow'))return v.attempts.find(is('stow',{item:'shortbow',channel:'free'}));
            const fallen=v.visible.people.filter(g=>party.includes(g.id)&&g.prone&&!g.conscious);
            const status=g=>v.visible.assessed.find(x=>x[0]===g.id)?.[1];
            const due=fallen.filter(g=>!status(g)||status(g)==='dying');
            for(const g of due){
              const aid=v.attempts.find(is('bind-wounds',{target:g.id}));
              if(aid){treated=true;return aid;}
            }
            if(v.visible.remainingMovement===30)for(const g of due){
              const path=v.attempts.find(is('court-aid',{target:g.id}));
              if(path)return path;
            }
          });
          if(!treated)break;
        }
        return 'separated';
      }
    }
    p.waitRound();
  }
  return 'cloud window';
}
