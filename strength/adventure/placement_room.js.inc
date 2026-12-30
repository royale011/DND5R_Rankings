  const border=[170,85,form?5:0];
  const placement=locate({cell:cells[6],...h.situation.position});
  const visibleHeap=()=>clear(border,cells[6]) && rule.distance(border,cells[6])<=(form?120:40);
  function compare(token,observer,early) {
    assert.ok(example && holder(stone)===null && at(stone)===nodes[6]);
    const lit=early?visibleHeap():!room.dark(pc.point)&&!room.dark(cells[6])&&room.breathing(pc);
    const proof=inspect({observer,location:placement,known:!!example,lit,concealed:h.situation.object!=='loose',segment});
    assert.ok(['identified','obscured'].includes(proof.result));
    identified=proof.result==='identified';
    now(identified ? (early?'edge-check':'inside-check') : 'missed-check',
       {token,source:example,early,point:observer.slice(),depth,identified,proof,lit,placement});
    if (!early && !identified)stop='obscured';
  }
  const outside=h.action('threshold-compare',ref,
    o=>o.actorId===id && able(id) && !room && !identified && at(id)==='dens/3' &&
       example && lease() && channelFree(id,'main') && visibleHeap() ? [{}] : [],
    ok,ctx=>compare(ctx.actionId,border,true));
  let decision=null;
  function chooseAtOpening(v,landmark,harm) {
    if (decision) return decision.choice==='try' && decision.at===clock() ? true : false;
    const t=lease();
    const facts={canAct:channelFree(id,'main'),sample:!!example,landmark,heap:visibleHeap(),
      remaining:t.movement-t.moved,distance:rule.distance(border,cells[6]),
      recent:harm.loss,peak:harm.peak,hp:actor.hp+actor.temp};
    const choice=pickPlan(facts);
    decision={at:clock(),who:id,turn:t.token,facts,choice};
    now('plan',decision);
    if (choice!=='try')return false;
    const move=find(v,outside.id);
    assert.ok(move);
    return move;
  }
