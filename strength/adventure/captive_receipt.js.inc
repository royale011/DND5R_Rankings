  const checkpoint=t.referee.registry.custody.observed;
  checkpoint.road=opening.battle.road;
  checkpoint.openH6=!!opening.battle.h6.started;
  checkpoint.bolted=prefix.filter(e=>e.detail?.action==='escaped-road').map(e=>e.detail.id);
  checkpoint.goers=prefix.filter(e=>e.detail?.action==='encounter-start'&&e.detail.room==='h6')
    .flatMap(e=>e.detail.initial.filter(x=>x.startsWith('road-')));
  checkpoint.entered=prefix.find(e=>e.detail?.action==='encounter-start'&&e.detail.room==='h6')?.at??null;
  checkpoint.bladeMoves=prefix.flatMap(e=>(e.effects??[]).filter(f=>f.entityId?.startsWith('field-'))
    .map(f=>[e.at,f.entityId,f.fromHolder,f.toHolder,f.at]));
  checkpoint.goblins=opening.battle.enemies.filter(e=>e.id.startsWith('road-'));
  checkpoint.stop=opening.controller.stopped;
  checkpoint.actions=prefix.filter(e=>e.adapterId?.startsWith('road-')&&
    ['completion','payment','failure','interruption'].includes(e.type))
      .map(e=>[e.at,e.actorId,e.adapterId,e.type,e.payment?.paid??null,e.reason??null]);
  checkpoint.finishes=prefix.flatMap(e=>{
    const d=e.detail,hit=d?.damage;
    if(!hit?.target?.startsWith('road-')||!(hit.knocked||hit.hpAfter===0))return [];
    return [[e.at,e.actorId,d.action,hit.target,hit.hpBefore,hit.amount,hit.hpAfter]];
  });
