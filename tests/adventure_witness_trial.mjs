import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {answerCorpse,canExchange,corpseBlock} from '../strength/adventure/witness_trial.mjs';
import {choose} from '../strength/adventure/witness_trial_policy.mjs';

function mechanics() {
  const body={present:true,mouth:true,undeadAtDeath:false,lastTargetAt:0};
  const position={at:864000,distance:10,reach:10,clear:true};
  assert.equal(corpseBlock(body,position),null);
  assert.match(corpseBlock(body,{...position,at:863999}),/十天/);
  assert.match(corpseBlock(body,{...position,distance:11}),/射程/);
  assert.match(corpseBlock(body,{...position,clear:false}),/路径/);
  assert.match(corpseBlock({...body,mouth:false},position),/没有嘴/);
  assert.match(corpseBlock({...body,undeadAtDeath:true},position),/不死生物/);
  const speaker={x:0,language:'Common',hears:true,speaks:true}, recipient={...speaker,x:15};
  assert.equal(canExchange(speaker,recipient,true),true);
  for(const patched of [{x:16},{language:'Dwarvish'},{hears:false},{speaks:false}])
    assert.equal(canExchange(speaker,{...recipient,...patched},true),false);
  assert.equal(canExchange(speaker,recipient,false),false);
  const memory=Object.freeze([{key:'routing glyph',glyph:4,at:10},{key:'later glyph',glyph:6,at:11}]);
  const spirit=Object.freeze({until:700,diedAt:10,asked:0,memory,antagonistic:false,recognizesEnemy:false});
  const ask=(s,patch={})=>answerCorpse(s,{question:'routing glyph',at:699,understood:true,...patch});
  assert.equal(ask(spirit).memory.glyph,4);
  for(const patch of [{antagonistic:true},{recognizesEnemy:true}]) {
    const denied=ask({...spirit,...patch});
    assert.equal(denied.status,'withheld');assert.equal(denied.memory,undefined);
  }
  assert.equal(ask(spirit,{question:'later glyph'}).status,'unknown');
  assert.equal(ask(spirit,{question:'next shift'}).status,'unknown');
  assert.equal(ask(spirit,{at:700}).status,'expired');
  assert.equal(ask(spirit,{understood:false}).status,'no-language');
  let state=spirit;
  for(let i=1;i<=5;i++) {
    const reply=ask(state,{question:'unknown'});assert.equal(reply.status,'unknown');
    state=reply.session;assert.equal(state.asked,i);
  }
  assert.equal(ask(state).status,'limit');assert.equal(spirit.asked,0);
  const offer=(id,method,route)=>Object.freeze({id,method,route,available:true,reachable:true});
  const eye=offer('b','eye','scroll'), corpse=offer('a','corpse','slot');
  assert.equal(choose({offers:Object.freeze([eye,corpse])}),'a');
  assert.equal(choose({offers:[eye,{...corpse,reachable:false}]}),'b');
  assert.equal(choose({offers:[{...eye,available:false}]}),null);
  assert.equal(choose({offers:[offer('d','clairvoyance','scroll'),offer('c','clairvoyance','slot')]}),'c');
  console.log('实体、通信、知识上限及纯策略对照 ✓');
}

if(process.argv[2]==='--mechanics')mechanics();
else await integration(process.argv[2],process.argv[3]);

async function integration(child,parent) {
  const load=async directory=>(await import(pathToFileURL(join(directory,'adventure/controlled.mjs')))).runControlled;
  const run=await load(child), original=await load(parent);
  const ev=(o,k)=>o.events.filter(e=>e.kind===k);
  const one=(opts,runtime=run)=>runtime({seed:2,tasks:['control.6.1'],...opts}).receipts[0].outcomes[0];
  const inv=(roster,id,key)=>roster[id].civil.find(x=>x.id==='exp:witness-'+key);
  const paid=(o,spell)=>ev(o,'payment').filter(e=>e.spell===spell);
  function check(o,observed,attempt) {
    assert.equal(o.observed,observed);assert.equal(o.attempt,attempt);
    assert.equal(o.score,null);assert.equal(o.status,'incomplete');assert.ok(o.detail&&o.gap);
    if(observed===true&&ev(o,'witness-world-mark').length) {
      const glyph=ev(o,'witness-world-mark')[0].glyph, facts=ev(o,'witness-received');
      assert.deepEqual(facts.map(x=>x.glyph),[glyph,glyph]);
      assert.equal(facts.at(-1).id,'registrar');assert.equal(facts.at(-1).via,'spoken report');
      // A sensor can start at the boundary of the next turn; event order and
      // a paid report action matter even if its timestamp equals observation.
      const report=o.events.find(e=>e.kind==='action'&&e.name==='register witnessed glyph');
      assert.ok(o.events.indexOf(facts[0])<o.events.indexOf(report));
      assert.ok(o.events.indexOf(report)<o.events.indexOf(facts[1]));
      assert.ok(facts[1].at>=facts[0].at);
    }
  }
  function unchanged(o,p) {
    const {source,...before}=o.before, {source:parentSource,...parentBefore}=p.before;
    assert.notEqual(source,parentSource);assert.deepEqual(before,parentBefore);
    for(const field of ['entry','exit','events','detail','status','score','observed'])assert.deepEqual(o[field],p[field],field);
  }
  for(const [level,subject,kit,variant,expected,attempt] of [
    [1,'Rogue',true,'reference',true,'performed'],[1,'Rogue',true,'structural',false,'performed'],
    [1,'Rogue',false,'reference',false,'no-route'],[17,'Warlock',true,'reference',true,'performed'],
    [17,'Warlock',true,'structural',false,'performed'],[17,'Warlock',false,'reference',null,'no-route'],
  ]) {
    const opts={level,subject,kit,variant}, o=one(opts);
    check(o,expected,attempt);unchanged(o,one(opts,original));
  }
  const unrelated={level:7,subject:'Rogue',kit:false,tasks:['control.6.0']};
  unchanged(one(unrelated),one(unrelated,original));assert.equal(one(unrelated).attempt,null);

  const watch={level:7,subject:'Rogue',arm:'alternate',kit:false};
  const heard=one(watch), missed=one({...watch,variant:'structural'});
  check(heard,true,'performed');check(missed,false,'performed');
  assert.deepEqual(ev(heard,'witness-intent'),ev(missed,'witness-intent'));
  assert.equal(ev(heard,'witness-observed')[0].who,'dock-watch');
  assert.equal(ev(missed,'witness-answer')[0].willing,true);
  assert.equal(ev(missed,'witness-answer')[0].status,'unknown');
  assert.equal(ev(missed,'witness-received').length,0);assert.equal(ev(heard,'payment').length,0);

  const remote={level:7,subject:'Wizard',kit:true}, clair=one(remote);
  check(clair,true,'performed');
  assert.equal(clair.entry.actors.Wizard.prepared.includes('Clairvoyance'),false);
  assert.equal(paid(clair,'Clairvoyance')[0].route,'scroll');
  assert.equal(paid(clair,'Clairvoyance')[0].material,'scroll-exemption');
  assert.equal(ev(clair,'action').filter(e=>e.name==='Magic: witness casting').length,100);
  assert.equal(ev(clair,'witness-sensor')[0].at-clair.entry.at,600);
  assert.equal(ev(clair,'witness-sensor')[0].until,1200);
  assert.equal(ev(clair,'witness-sensor')[0].x,1320);
  assert.equal(ev(clair,'item-debit').length,1);
  assert.ok(inv(clair.entry.actors,'Wizard','clair'));
  assert.equal(inv(clair.exit.actors,'Wizard','clair'),undefined);
  assert.deepEqual(clair.exit.actors.Wizard.slots,clair.entry.actors.Wizard.slots);
  const noScroll=one({...remote,kit:false});
  check(noScroll,null,'no-route');
  assert.equal(ev(noScroll,'witness-unbound-access').length,0);
  const locked=one({...remote,subject:'Rogue'});check(locked,null,'no-route');
  assert.ok(inv(locked.exit.actors,'Wizard','clair'));assert.equal(ev(locked,'payment').length,0);

  const slot=one({...remote,level:9});check(slot,true,'performed');
  assert.ok(slot.entry.actors.Wizard.prepared.includes('Clairvoyance'));
  const payment=paid(slot,'Clairvoyance')[0];assert.equal(payment.route,'slot');
  assert.equal(payment.valueCp,10000);assert.equal(payment.consumed,false);
  assert.deepEqual(inv(slot.exit.actors,'Wizard','glass-eye'),inv(slot.entry.actors,'Wizard','glass-eye'));
  assert.ok(inv(slot.exit.actors,'Wizard','clair'));
  assert.deepEqual(slot.exit.actors.Wizard.slots,slot.entry.actors.Wizard.slots.map((n,i)=>n-Number(i===payment.rank-1)));
  const noFocus=one({...remote,level:9,kit:false});check(noFocus,null,'no-route');
  assert.ok(noFocus.entry.actors.Wizard.prepared.includes('Clairvoyance'));
  assert.equal(paid(noFocus,'Clairvoyance').length,0);

  let interrupted, dark;
  for(let seed=0;seed<24&&!(interrupted&&dark);seed++) {
    const o=one({...remote,seed,variant:'structural'});
    const save=ev(o,'save').find(e=>e.cause==='loose bell-housing');assert.ok(save);
    if(save.ok)dark=o;else interrupted=o;
  }
  assert.ok(interrupted&&dark,'need both real concentration save outcomes');
  check(interrupted,null,'interrupted');check(dark,false,'performed');
  assert.equal(ev(interrupted,'witness-casting')[0].worked,120);
  assert.equal(ev(interrupted,'witness-sensor').length,0);
  assert.equal(ev(interrupted,'item-debit').length,0);
  assert.equal(inv(interrupted.exit.actors,'Wizard','clair').held,true);
  assert.equal(interrupted.exit.actors.Wizard.concentrating,null);
  assert.equal(ev(dark,'witness-sensor').length,1);assert.equal(ev(dark,'witness-sight')[0].seen,false);
  assert.equal(ev(dark,'witness-received').length,0);

  const late={level:11,subject:'Wizard',kit:true}, corpse=one(late), hostile=one({...late,variant:'structural'});
  check(corpse,true,'performed');check(hostile,false,'performed');
  assert.deepEqual(ev(corpse,'witness-intent'),ev(hostile,'witness-intent'));
  assert.equal(ev(hostile,'witness-observed')[0].who,'mortuary-watch');
  assert.deepEqual(ev(hostile,'witness-answer').map(e=>e.status),['answered','withheld']);
  assert.equal(paid(hostile,'Speak with Dead').length,1);
  assert.deepEqual(ev(corpse,'witness-answer').map(e=>e.asked),[1,2]);
  assert.equal(ev(corpse,'move')[0].to,10);
  const [animation]=ev(corpse,'witness-animation');assert.equal(animation.until-animation.at,600);
  assert.equal(animation.limit,5);
  assert.ok(inv(corpse.exit.actors,'Wizard','eye'));assert.equal(inv(corpse.exit.actors,'Wizard','dead'),undefined);
  check(one({...late,kit:false}),null,'no-route');
  const di=one({...late,kit:false,subject:'Cleric'});check(di,null,'unimplemented');
  assert.ok(ev(di,'witness-unbound-access')[0].paths.some(p=>p.spell==='Speak with Dead'));
  assert.equal(ev(di,'payment').length,0);

  const eye=one({...late,arm:'alternate'}), blocked=one({...late,arm:'alternate',variant:'structural'});
  check(eye,true,'performed');check(blocked,false,'performed');
  assert.deepEqual(ev(eye,'witness-intent'),ev(blocked,'witness-intent'));
  assert.deepEqual(ev(eye,'witness-eye-motion').map(e=>[e.from,e.to,e.channel]),[[25,55,'bonus'],[55,85,'bonus'],[85,115,'bonus']]);
  assert.equal(ev(blocked,'witness-eye-motion').at(-1).openingInches,0.5);
  assert.equal(ev(blocked,'witness-sight')[0].seen,false);
  assert.equal(ev(blocked,'witness-received').length,0);
  assert.equal(ev(eye,'witness-sensor')[0].until-ev(eye,'witness-sensor')[0].at,3600);
  assert.equal(eye.exit.actors.Wizard.concentrating,'Arcane Eye');
  assert.equal(paid(blocked,'Arcane Eye').length,1);
  const separated=run({...late,subject:'Cleric',mode:'joint',arm:'alternate',tasks:['control.5.3','control.6.1']})
    .receipts[1].outcomes[0];
  check(separated,null,'no-opportunity');assert.ok(inv(separated.exit.actors,'Wizard','eye'));

  const joint=run({...remote,subject:'Rogue',mode:'joint',tasks:['control.6.1','control.6.0']});
  assert.equal(joint.rankEligible,false);assert.equal(joint.score,null);
  const [first,second]=joint.receipts.map(r=>r.outcomes[0]);
  check(first,true,'performed');assert.equal(paid(first,'Clairvoyance')[0].id,'Wizard');
  assert.deepEqual(second.entry,first.exit);
  assert.equal(inv(second.entry.actors,'Wizard','clair'),undefined);
  assert.equal(second.entry.actors.Wizard.concentrating,'Clairvoyance');
  console.log('生成的 6.1 运行包：原民用基线、同一队伍、T2/T3 见证与遥视对照 ✓');
}
