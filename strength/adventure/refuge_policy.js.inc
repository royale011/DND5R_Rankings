const courtTeam=['wizard','warlock','rogue'];
const danger=v=>v.visible.enemies.some(h=>!h.down||h.unstable);
const safeLab=v=>v.visible.at==='area31'&&v.visible.laboratoryCeasefire&&!danger(v);
const sees=(v,i)=>v.visible.people.find(e=>e.id===i);
const assessed=(v,i)=>v.visible.assessed.find(([k])=>k===i)?.[1];
const up=(p,id)=>p.view(id).own.state.hp>0;
function secureWard(p,options){
  const w='wizard',medic='cleric',attendant='warlock';
  const watch=()=>p.view(w);
  if(!safeLab(watch())||!walkTo(p,w,'area32')||danger(watch()))return 'unverified return';
  if(!select(p,w,'bind-wounds',{target:medic})||assessed(watch(),medic)!=='stable')return 'unable to stabilize';
  options.check('observed stable');
  if(!select(p,w,'ward-grip',{target:medic}))return 'cannot lift';
  for(let n=0;n<6&&where(p,w)!=='area31';n++){
    p.turn(w,v=>{
      if(v.visible.at==='area31')return null;
      return v.attempts.find(is('dash'))??v.attempts.find(is('ward-haul'))??null;
    });
  }
  if(!safeLab(watch())||!sees(watch(),medic)||where(p,medic)!=='area31')return 'ward in transit';
  if(!select(p,attendant,'bind-wounds',{target:medic})||assessed(p.view(attendant),medic)!=='stable')return 'no relief';
  options.check('sheltered');
  if(!walkTo(p,w,'area32')||danger(watch()))return 'no lookout';
  p.waitRound();
  const resting=courtTeam.filter(id=>p.view(id).attempts.some(is('short-rest')));
  if(resting.length!==3)return 'no safe rest';
  p.rest(resting);
  options.check('rest ended');
  if(!safeLab(p.view(attendant)))return 'shelter disturbed';
  if(p.lookout(attendant,false)!=='alert')return 'unplanned event';
  options.check('west');
  const stop=answerAlarm(p,options.hears);
  options.check('after patrol');
  return settleCourt(p,options,stop);
}

// This is the post-contact dispatcher. Live observers assess casualties in
// person. No use of final HP or the hidden recovery schedule as a decision cue.
function settleCourt(p,options,stop){
  const med='cleric';
  const atCourt=()=>courtTeam.filter(i=>up(p,i)&&where(p,i)==='area32');
  if(!atCourt().length)return 'await response';
  if(atCourt().some(g=>danger(p.view(g))))return 'court dangerous';
  if(stop==='separated')return 'separated';
  if(stop&&stop!=='watcher down')return stop;
  const choose=()=>atCourt()[0];
  const inspect=leader=>{
    const get=()=>p.view(leader);
    for(let n=0;n<10;n++){
      const v=get();
      if(danger(v)||!up(p,leader))return false;
      const patient=courtTeam.find(i=>i!==leader&&sees(v,i)&&!sees(v,i).conscious&&
          !['stable','dead'].includes(assessed(v,i)));
      if(!patient)return true;
      if(v.visible.held.includes('shortbow'))select(p,leader,'stow',{item:'shortbow'});
      if(!select(p,leader,'bind-wounds',{target:patient}))return false;
    }
    return false;
  };
  let leader=choose();
  if(!inspect(leader))return 'care pending';
  const status=g=>assessed(p.view(leader),g);
  const patients=()=>courtTeam.filter(g=>g!==leader&&status(g)==='stable');
  const dead=()=>courtTeam.filter(g=>g!==leader&&status(g)==='dead');
  if(!p.view(leader).visible.held.includes(key)){
    if(p.view(leader).visible.held.includes('shortbow'))select(p,leader,'stow',{item:'shortbow'});
    if(!select(p,leader,'take',{item:key}))return 'no key';
  }
  if(dead().length){
    if(!walkTo(p,leader,'stone32')||!select(p,leader,'contact-stone')||!walkTo(p,leader,'area32'))return 'call incomplete';
    options.check('ward contacted');
  }
  if(patients().length){
    // Keep a local observer near casualties while a second person fetches the healer.
    const runner=atCourt().find(g=>g!==leader);
    if(!runner)return 'sole attendant';
    if(!walkTo(p,runner,'area31')||!safeLab(p.view(runner)))return 'runner stopped';
    if(!select(p,runner,'bind-wounds',{target:med})&& !up(p,med))return 'unknown ward';
    if(!up(p,med)&&assessed(p.view(runner),med)==='stable'&&p.lookout(runner,false)!=='update')return 'alarm at bedside';
    if(!up(p,med))return 'ward not awake';
    regroup(p);
    if(!march(p,['area31','area32'],[runner,med]))return 'cannot reach court';
    options.check('medic returns');
    for(const g of patients()){
      if(!selectWord(p,g))return 'no available healing';
    }
    regroup(p);
  }
  const living=party.filter(i=>!dead().includes(i));
  if(!march(p,['area32','area31'],living.filter(i=>i!==med||where(p,i)==='area32')))return 'return from watch';
  if(!safeLab(p.view(leader)))return 'unsafe return';
  if(!up(p,med)){
    if(!select(p,leader,'bind-wounds',{target:med})||assessed(p.view(leader),med)!=='stable')return 'new wound';
    if(p.lookout(leader,false)!=='update'||!up(p,med))return 'still awaiting healer';
  }
  regroup(p);
  options.check('original survivors');
  options.finishedBy=leader;
  return testimony(p,options,leader,living);
}
function selectWord(p,g){
  const cast=v=>v.attempts.filter(d=>is('cast-healing-word',{target:g,route:'slot'})(d))
      .sort((a,b)=>a.rank-b.rank)[0];
  return chooseOne(p,'cleric',d=>d.adapterId==='cast-healing-word'&&d.target===g&&d.route==='slot'&&d.rank===cast(p.view('cleric'))?.rank);
}
