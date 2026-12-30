  // Independent moving patrol, not the ten replacements in area 35.
  // Reserve outside contact; the final path from the bend in 34 costs 30 ft.
  const patrolSpec=w.proposal.detail;
  if(!['Orc','Gnoll','Wight'].includes(patrolSpec.type)||!Number.isInteger(patrolSpec.count)||
    (patrolSpec.type==='Wight'?patrolSpec.count!==1:patrolSpec.count<2||patrolSpec.count>8))throw Error('unbound patrol');
  loc('bend34','staged-34','reserve',[0,0,0]);link('bend34','area33',30);
  const column=Array.from({length:patrolSpec.count},(_,i)=>'roaming-'+patrolSpec.type+'-'+(i+1));
  const originals=[33,35].flatMap(n=>['thayan'+n,...old35.map(id=>id.replace('35',String(n)))]);
  originals.push('troll35');
  let visit=null,advanceAt=null;
  function postReturn(id,route){
    if(!pcIds.includes(id)||route.from!=='g31'||route.to!=='g33')return;
    if(visit){
      if(visit!==route.portal)throw Error('unsupported second expedition');
      return;
    }
    visit=route.portal;
    const fallen=originals.filter(g=>body(g).dead);
    const covering=guardsIn('33').filter(g=>able(g)&&visible(g,id));
    const level=w.book();
    if(fallen.length*2<=originals.length||level!==0)throw Error('different alert slice');
    const called=patrolSpec.rule==='once'||patrolSpec.rule==='vacant'&&!covering.length;
    note('return-check',{actor:id,portal:visit,originals,fallen,covering,level,called});
    if(!called)return;
    advanceAt=clock()+6;
    // An audible cue for people already on this side, not enemy statistics
    // or information for a spellcaster still in the laboratory.
    note('footsteps',{listeners:pcIds.filter(i=>area(i)==='33'&&able(i)),from:'34'});
    enqueue(advanceAt);
  }
  function movement(npcAction,yes){
    npcAction('approach-from-bend','area34',id=>{
      if(advanceAt===null||advanceAt!==clock()||!column.includes(id)||!able(id)||
          at(id)!=='bend34'||hostile.get(id).ready)return [];
      const edge=edges.find(e=>e.from===at(id)&&e.to==='area33');
      return edge&&walkCost(edge)<=body(id).speed?[{to:edge.to}]:[];
    },ctx=>yes([move([ctx.actorId],'bend34','area33')]),ctx=>{
      hostile.get(ctx.actorId).ready=true;
      note('patrol-enters',{actor:ctx.actorId,feet:30,point:at(ctx.actorId)});
    },'movement');
  }
  function closeDistance(){
    if(advanceAt===null||clock()<advanceAt)return;
    for(const id of column)act(id,['approach-from-bend']);
    if(!column.every(i=>at(i)==='area33'&&hostile.get(i).ready))throw Error('unpaid advance');
    advanceAt=null;
    // Existing defenders keep their turns. Nobody shoots during the warning.
    if(combatAt===null)combatAt=clock();
  }
