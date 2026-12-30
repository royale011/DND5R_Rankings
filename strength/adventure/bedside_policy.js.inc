    if(options.bed==='keep')return 'contact at bed';
    const id='cleric';
    // The observer may use an action each round. The attack controls
    // differ only in finishing the declared volley after a visible hit.
    for(let n=0;n<5;n++){
      const hit=p.bedside(options.bed);
      options.check('guard action '+n);
      if(up(p,id))break;
      p.waitRound();
      if(hit)break;
    }
    if(!up(p,id)){options.check('unavailable');return 'bedside unresolved';}
    let stood=false,word=false,answer=false;
    p.turn(id,v=>{
      if(answer)return;
      if(!v.visible.enemies.some(g=>!g.down&&g.id==='west-0'))throw Error('no visible intruder');
      if(!stood&&v.visible.prone){stood=true;return v.attempts.find(is('stand'));}
      if(options.aid==='both'&&!word){
        const route=v.attempts.find(is('cast-healing-word',{target:id,route:'slot',rank:2}));
        if(route){word=true;return route;}
      }
      const pick=options.aid==='heal'?is('cast-cure-wounds',{target:id,route:'slot',rank:4}):is('ward-turn');
      const d=v.attempts.find(pick);
      if(d)answer=true;
      return d;
    });
    options.check('first cleric response');
    return answer?'response at bed':'response unavailable';
