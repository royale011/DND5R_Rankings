// One bounded collection policy. No inferred keys from unentered rooms.
function keepSpare(p){
  const id='warlock',v=p.view(id);
  if(!v.own.state.hp||v.visible.at!=='area32'||v.visible.enemies.some(x=>!x.down||x.unstable)||
     !v.visible.localKeys.includes('key-troll'))return;
  // Carry the identified key as gear. Its owner still loses the time.
  if(select(p,id,'take',{item:'key-troll'}))select(p,id,'stow',{item:'key-troll'});
}
export function getHome(day,p){
  const start=day.result(),logStart=day.session.audit().length;
  const crew=['warlock','rogue','cleric'];
  const gate='g33-rim';
  const ready=who=>!!p.view(who).own.state.hp;
  const events=[];
  const remember=step=>{
    const s=day.result();
    events.push({step,at:s.at,positions:s.positions.filter(z=>party.includes(z.id)),
      keys:s.keys.map(k=>[k.id,k.position.at,k.position.holder]),alerts:s.alerts,
      slots:day.party.actors.map(m=>[m.id,m.actor.hd,m.actor.hp,[...m.actor.slots]])});
  };
  const finish=why=>{
    remember('end');
    if(day.result().coverage.execution.executionFaults.length)throw Error('failed return');
    const actions=day.session.audit().slice(logStart).filter(e=>e.type==='completion'&&party.includes(e.actorId))
      .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration.to??e.declaration.key??e.declaration.item??null]);
    return {why,events,actions,rests:day.result().restReceipts};
  };
  remember('given');
  if(!start.approachEvidence.receipt)return finish('no-handoff');
  if(!party.every(ready)||where(p,'wizard')!=='gatehouse'||!crew.every(id=>where(p,id)===gate))
    return finish('not-ready');
  const safe=()=>crew.every(i=>ready(i)&&!p.view(i).visible.enemies.some(e=>!e.down||e.unstable));
  if(!safe())return finish('opposition');
  // Walk the cleared posting in company. Search only points visited.
  if(!march(p,[gate,'area33'],crew))return finish('approach');
  const pick=(person)=>{
    if(!safe())return;
    const seen=p.view(person).visible.localKeys;
    if(seen.length&&select(p,person,'take',{item:seen[0]}))
       select(p,person,'stow',{item:seen[0]});
  };
  pick('rogue');
  const trip=['area33','near33','post33'];
  if(!march(p,trip,crew))return finish('first post');
  pick('cleric');
  if(!march(p,['post33','near33','area33',gate],crew))return finish('return');
  if(!safe())return finish('opposition');
  remember('checked');
  if(!crew.every(i=>p.view(i).visible.ownKeys.length))return finish('short');
  for(const id of crew)if(!select(p,id,'return-gatehouse',{gate:'g33'})||where(p,id)!=='gatehouse')return finish('transfer');
  p.waitRound();
  remember('together');
  if(!party.every(id=>p.view(id).attempts.some(is('short-rest'))))return finish('not-resting');
  p.rest(party);
  return finish('sheltered');
}
