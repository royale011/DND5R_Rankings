// A survivor can read a message that was actually left here. Carrying
// permission for the gate is never supplied by this note.
function leaveDirections(p){
  for(let i=0;i<4;i++)if(!select(p,'warlock','ward-write',{part:i}))return false;
  return true;
}
function lookForParty(p,options){
  const id='cleric',me=()=>p.view(id);
  const here=()=>me().visible.at;
  // Referee clock when nobody can act. No prediction of when or whether
  // someone will wake is offered to a party member.
  for(let i=0;!up(p,id)&&i<20;i++){
    if(courtTeam.some(i=>up(p,i)))return 'other wake';
    p.waitRound();
  }
  if(!up(p,id)||!safeLab(me()))return 'no recovery observed';
  options.check('healer awake');
  if(!select(p,id,'ward-read'))return 'direction unknown';
  if(!me().facts.some(f=>f.subject==='door-to-court'&&f.predicate==='covering-nearby'))return 'message not received';
  if(me().visible.prone&&!select(p,id,'stand'))return 'unable to stand';
  if(!select(p,id,'cast-cure-wounds',{target:id,route:'slot',rank:4}))return 'no recovery slot';
  options.check('before return');
  // Arrive on a turn with enough movement. All decisions after this
  // crossing use the scene as it appears from the actual entry square.
  let entered=false;
  function decide(v){
    const seen=v.visible.enemies.filter(e=>!e.down);
    const find=name=>v.attempts.find(is(name));
    if(v.visible.prone)return find('stand');
    if(!entered&&v.visible.at==='area31'){
      const route=v.attempts.find(is('walk',{to:'area32'}));
      if(route)entered=true;
      return route;
    }
    if(!seen.length)return;
    if(v.own.state.hp*2<v.own.state.maxHp){
      const word=v.attempts.find(is('cast-healing-word',{route:'slot',rank:2,target:id}));
      if(word)return word;
    }
    if(options.censure&&find('ward-turn'))return find('ward-turn');
    const choices=seen.slice().sort((a,b)=>Number(v.visible.relayThreat.includes(b.id))-Number(v.visible.relayThreat.includes(a.id)));
    for(const g of choices){
      const spell=v.attempts.find(is('cast-sacred-flame',{target:g.id}));
      if(spell)return spell;
    }
    return find('2e-dodge');
  }
  for(let j=0;j<18;j++){
    if(!up(p,id))return 'healer down';
    p.turn(id,decide);
    if(!entered||here()!=='area32')return 'no entry';
    if(me().visible.drivenOff)return 'retreating guards';
    if(!danger(me()))break;
    p.waitRound();
  }
  if(danger(me())||!up(p,id))return 'unsafe courtyard';
  options.check('court secured');
  // The medic approaches an actual body before assessing it. A fallen
  // character's true HP and death count are not visible decision inputs.
  const order=['wizard','warlock','rogue'];
  for(const other of order){
    if(!sees(me(),other))return 'missing person';
    if(sees(me(),other).conscious)continue;
    p.turn(id,v=>{
      if(assessed(v,other)){
        if(other==='wizard'&&assessed(v,other)==='dead'&&!v.visible.held.includes(key))
          return v.attempts.find(is('take',{item:key,channel:'free'}));
        return null;
      }
      return v.attempts.find(is('bind-wounds',{target:other}))??
        v.attempts.find(is('court-aid',{target:other}))??null;
    });
    if(assessed(me(),other)==='dead')continue;
    if(!['dying','stable'].includes(assessed(me(),other)))return 'unexamined';
    if(!selectWord(p,other)||!up(p,other))return 'not revived';
  }
  options.check('rescued');
  const team=party.filter(i=>i===id||assessed(me(),i)!=='dead');
  if(!team.every(i=>up(p,i)))return 'not together';
  for(const member of team){
    if(p.view(member).visible.prone&&!select(p,member,'stand'))return 'cannot stand';
    if(!select(p,member,'ward-muster'))return 'cannot reunite';
  }
  if(!p.closeRescue())return 'unproved reunion';
  options.check('all present');
  if(!me().visible.held.includes(key))return 'lost seal';
  if(!walkTo(p,id,'stone32')||!select(p,id,'contact-stone')||!walkTo(p,id,'area32'))return 'contact blocked';
  if(!march(p,['area32','area31'],team)||!safeLab(me()))return 'return contested';
  options.check('ward contacted');
  options.finishedBy=id;
  return testimony(p,options,id,team);
}
