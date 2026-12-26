// 只从正常场景入口操作；不改人物、条件或随机流。
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const {openMachines}=await import(pathToFileURL(`${process.argv[2]}/machines.mjs`));
const {choose}=await import(pathToFileURL(`${process.argv[2]}/machines_policy.mjs`));
const guard='workshop-guard';
const audit=(t,id,type='world')=>t.session.audit().filter(e=>e.type===type&&e.adapterId===id);
const reading=(e,field)=>e.effects.find(x=>x.field===field)?.value;
function board(seed,{search=true}={}){
  const t=openMachines({seed,staged:true,postedGuard:true}),p=t.player,[lead,other,switcher,spokes]=p.ids,s=t.session;
  const act=(id,adapterId,fields={})=>p.start(id,{adapterId,...fields}),walk=(id,to)=>act(id,'walk',{to});
  for(const id of p.ids)walk(id,'warehouse');
  p.wait(3);act(other,'release-latch');if(search)act(lead,'search-drawer');
  walk(switcher,'switch-bank');p.wait(6);
  return {t,p,s,lead,other,switcher,spokes,act,walk};
}
function approach({p,walk,lead,other}){
  p.wait(9);walk(lead,'switch-bank');walk(other,'switch-bank');p.wait(12);
  walk(lead,'landing');p.wait(15);
}
function assess(t,fraction,control){
  const r=t.result();
  assert.deepEqual(t.session.assessment().executionFaults,[]);
  assert.equal(r.gap,null);assert.equal(r.assessment.status,'verified');assert.equal(r.coverage.rankEligible,false);
  assert.deepEqual(r.assessment.parts.map(x=>[x.weight,x.value]),[[[55,1],fraction],[[45,1],control]]);
  return r;
}

// No difference in declarations, decisions or prices before an actual sighting.
{
  const a=openMachines({staged:true,postedGuard:true}),b=openMachines({staged:true});
  for(const id of a.player.ids){const av=a.player.view(id),bv=b.player.view(id);
    assert.deepEqual(av,bv);assert.deepEqual(choose(av),choose(bv));
    for(const d of av.attempts)assert.deepEqual(a.session.quotes(id,d),b.session.quotes(id,d));
  }
}

// Only operating one switch saves only its lane. The Guard is bound to his
// stat block and moves through the actual trap before a later turn deals damage.
{
  const b=board(9),{t,p,s,act,walk,lead,other,switcher}=b;
  act(switcher,'raise',{bridge:2});assert.throws(()=>act(switcher,'raise',{bridge:1}),/declaration/);
  assert.throws(()=>act(lead,'raise',{bridge:1}),/declaration/);
  approach(b);
  const hero=t.party.actors.find(m=>m.id===lead).actor,initialHp=hero.hp;
  assert.equal(p.view(lead).observation.visible.workshopGuard.at,'guard-post');
  assert.equal(p.view(other).observation.visible.workshopGuard,undefined);
  assert.throws(()=>act(other,'disarm-symbol'),/declaration/);
  assert.throws(()=>act(lead,'turn-left'),/declaration/);
  assert.throws(()=>act(lead,'walk',{to:'symbol'}),/declaration/);
  assert.equal(p.view(lead).observation.visible.bellAt,null);
  p.wait(21);
  const activation=audit(t,'workshop-enter')[0],entry=activation.information[0];
  assert.deepEqual([entry.charmer,entry.charmerAt,entry.targetAt,entry.id,entry.dc,entry.success],['floor-design','symbol','symbol',guard,15,false]);
  assert.match(entry.sourceRef,/adventure-kftgv\.json#\/adventureData\//);
  assert.deepEqual(activation.effects.filter(e=>e.kind==='transfer').map(e=>[e.from,e.to,e.ids]),[
    ['guard-post','symbol',[guard]],['symbol','guard-landing',[guard]]]);
  assert.equal(s.position(guard).at,'guard-landing');assert.equal(t.result().workshopGuard.charmed,true);
  assert.equal(reading(activation,'alarm'),'reported');assert.equal(t.result().alarm,21);
  assert.equal(p.view(lead).observation.visible.bellAt,21);assert.equal(hero.hp,initialHp);
  p.wait(22);assert.equal(audit(t,'workshop-end-turn')[0].information[0].success,false);
  p.wait(26);assert.equal(audit(t,'workshop-turn').length,0);assert.equal(hero.hp,initialHp);
  p.wait(27);
  const turn=audit(t,'workshop-turn')[0],strike=turn.information[0];
  assert.ok(turn.id!==activation.id);assert.equal(turn.at-activation.at,6);
  assert.equal(reading(turn,'guard-action'),'compelled-spear');assert.equal(turn.changes.length,0);
  assert.deepEqual([strike.id,strike.from,strike.target,strike.targetAt,strike.distance,strike.reach],
    [guard,'guard-landing',lead,'landing',5,5]);
  assert.equal(strike.sourceRef,'5etools-src/data/bestiary/bestiary-xmm.json#/monster/232');
  assert.equal(strike.ac,hero.p.ac);assert.equal(strike.hit,true);assert.equal(strike.hit,strike.face===20||strike.face!==1&&strike.face+3>=strike.ac);
  assert.equal(strike.damage,strike.damageFaces.reduce((sum,n)=>sum+n,1));
  assert.equal(turn.before[lead].state.hp,initialHp);assert.equal(turn.after[lead].state.hp,initialHp-strike.damage);
  assert.equal(hero.hp,turn.after[lead].state.hp);assert.equal(t.day.party[0],hero);
  assert.equal(t.result().workshopGuard.charmed,true);
  p.wait(28);
  const end=audit(t,'workshop-end-turn').at(-1);
  assert.equal(end.information[0].success,true);assert.equal(end.information[0].sourceRef,'5etools-src/data/spells/spells-xphb.json#/spell/84');
  assert.equal(reading(end,'charm'),'saved');assert.equal(t.result().workshopGuard.charmed,false);
  p.wait(33);const retreat=audit(t,'workshop-turn').at(-1);
  assert.equal(retreat.information[0].action,'Disengage');assert.equal(s.position(guard).at,'guard-stair');
  assert.equal(p.view(lead).observation.visible.workshopGuard,undefined);
  assert.equal(audit(t,'collect')[0].changes.length,0);assert.equal(s.position('security-key').holder,lead);
  act(lead,'disarm-symbol');p.wait(39);
  assert.equal(s.position('floor-box').at,'symbol');assert.equal(s.position(lead).at,'symbol');
  assert.equal(s.position('security-key').at,'symbol');assert.equal(s.position('security-key').holder,null);
  const clockwise=audit(t,'disarm-symbol','completion')[0];
  assert.equal(reading(clockwise,'symbol'),'deactivated');assert.equal(clockwise.information[0].success,true);
  assert.equal(t.result().mode,'clockworks-running');assert.equal(audit(t,'turn-left','completion').length,0);
  walk(lead,'landing');walk(other,'landing');p.wait(42);
  assert.throws(()=>act(lead,'turn-left'),/declaration/);assert.throws(()=>act(other,'turn-left'),/declaration/);
  walk(other,'symbol');p.wait(43);act(other,'turn-left');p.wait(49);
  assert.equal(audit(t,'turn-left','completion')[0].actorId,other);assert.equal(hero.hp,initialHp-strike.damage);
  p.wait(4200);const r=assess(t,1/3,true);
  assert.deepEqual(r.groups,['missed','arrived','missed']);
  assert.deepEqual([1,2,3].map(i=>s.position(`residents${i}`).at),['shelter1','past-lane2','shelter3']);
  assert.deepEqual(audit(t,'residents').filter(e=>e.changes.some(c=>c.at.startsWith('past-lane'))).map(e=>e.at),[23]);
  assert.equal(r.alarm,21);assert.equal(r.map.holder,lead);assert.equal(r.workshopGuard.hp,11);assert.equal(r.workshopGuard.at,'guard-stair');
}

// Clockwise, not the permanent shutdown, can end a still-active Crown. The
// guard keeps acting while the PC approaches the box and before the turn commits.
{
  const b=board(1),{t,p,lead,act}=b;approach(b);p.wait(27);
  assert.equal(t.result().workshopGuard.charmed,true);
  act(lead,'disarm-symbol');p.wait(32);assert.equal(t.result().installed,false);
  assert.equal(t.result().workshopGuard.charmed,true);p.wait(33);
  const clockwise=audit(t,'disarm-symbol','completion')[0];
  assert.equal(clockwise.information[0].success,true);
  assert.deepEqual(audit(t,'workshop-turn').map(e=>[e.at,reading(e,'guard-action')]),[[27,'compelled-spear'],[33,'compelled-spear']]);
  assert.equal(reading(clockwise,'charm'),'deactivated');assert.equal(t.result().workshopGuard.charmed,false);
  assert.equal(t.result().mode,'clockworks-running');
  act(lead,'turn-left');p.wait(39);assert.equal(reading(audit(t,'workshop-turn').at(-1),'status'),'withdrawn');
  p.wait(4200);assert.equal(audit(t,'workshop-crown-expiry').some(e=>reading(e,'charm')==='expired'),false);
  assess(t,0,true);
}

// Passing either save or removing all reachable targets must suppress attacks.
for(const [seed,entrySaved] of [[2,true],[821,false],[59,false]]){
  const b=board(seed),{t,p,lead,walk}=b;approach(b);p.wait(22);
  assert.equal(audit(t,'workshop-enter')[0].information[0].success,entrySaved);
  if(seed===59){
    assert.equal(t.result().workshopGuard.charmed,true);
    walk(lead,'loft');p.wait(26);assert.equal(t.session.position(lead).at,'loft');
    p.wait(80);assert.equal(t.result().workshopGuard.charmed,true);
    assert.equal(audit(t,'workshop-turn').length,9);
    assert.ok(audit(t,'workshop-turn').every(e=>reading(e,'guard-action')==='no-target'&&!e.information.length));
    assert.equal(audit(t,'workshop-end-turn').length,10);
    p.wait(81);assert.equal(reading(audit(t,'workshop-crown-expiry')[0],'charm'),'expired');
  }else{
    assert.equal(audit(t,'workshop-end-turn').length,entrySaved?0:1);
    if(!entrySaved)assert.equal(audit(t,'workshop-end-turn')[0].information[0].success,true);
    p.wait(27);assert.equal(audit(t,'workshop-turn').length,1);
  }
  assert.equal(t.result().workshopGuard.charmed,false);assert.equal(t.result().workshopGuard.at,'guard-stair');
  assert.ok(audit(t,'workshop-turn').every(e=>reading(e,'guard-action')!=='compelled-spear'));
  assert.deepEqual(t.session.assessment().executionFaults,[]);
}

// An unclaimed key really moves on the report, and a locked loft key can't
// be taken until someone learns and speaks the name at the actual safe.
{
  const {t,p,s,act,walk,lead,switcher,spokes}=board(13,{search:false});
  walk(switcher,'landing');act(spokes,'petition');p.wait(12);
  assert.equal(p.view(lead).observation.visible.testimony[0].name,'Poots');
  p.wait(15);assert.equal(t.result().alarm,15);assert.equal(s.position('security-key').at,'warehouse');
  p.wait(27);assert.equal(s.position('security-key').holder,'key-runner');
  p.wait(33);assert.equal(s.position('security-key').at,'runner-stair');
  p.wait(39);assert.equal(s.position('security-key').at,'loft');assert.equal(s.position('security-key').holder,null);
  assert.equal(p.view(lead).observation.visible.looseKey,false);
  act(lead,'search-drawer');p.wait(45);assert.equal(s.position('security-key').holder,null);
  walk(lead,'switch-bank');p.wait(48);walk(lead,'landing');p.wait(51);walk(lead,'loft');p.wait(55);
  assert.throws(()=>act(lead,'take-key'),/declaration/);
  act(lead,'speak-name',{word:'Poots'});p.wait(61);act(lead,'take-key');p.wait(67);
  assert.equal(s.position('security-key').holder,lead);
  assert.equal(t.result().alarm,15);assert.equal(t.result().map.holder,lead);
  assert.deepEqual(t.session.assessment().executionFaults,[]);
}

// Opposite target direction: this isn't an implementation of generalized PC charm.
{
  const b=board(5),{t,p,lead,act}=b;approach(b);act(lead,'disarm-symbol');p.wait(36);
  const r=t.result();assert.equal(p.now(),21);assert.equal(r.key.holder,lead);assert.equal(r.installed,false);
  assert.equal(r.assessment.value,null);assert.match(r.gap.reason,/creature in reach/);
  assert.equal(r.workshopGuard.charmed,true);assert.deepEqual(t.session.assessment().executionFaults,[]);
}
console.log('2B: 有实际攻击的守卫回合、重掷与到期、合法解除与停机、警报后真实钥匙恢复，均使用同一场景。');
