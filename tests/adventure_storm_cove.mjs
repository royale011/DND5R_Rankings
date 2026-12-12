import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const url=pathToFileURL(process.argv[2]+'/');
const {openStormCove,playCove}=await import(new URL('storm_cove.mjs',url));
const {openStorm,playStorm}=await import(new URL('storm.mjs',url));
const {rescuePolicy}=await import(new URL('storm_policy.mjs',url));
const ids=['wizard','cleric','warlock','rogue'], gems=['B6-gem','B13-gem'], DD='cast:Dimension Door';
const actions=(s,id)=>s.session.audit().filter(e=>e.type==='completion'&&e.adapterId===id);
const part=(r,id)=>r.localScore.parts.find(p=>p.id===id).value;
const find=(s,id,n,p=()=>true)=>s.view(id).attempts.find(d=>d.adapterId===n&&p(d));
const where=(s,id)=>s.session.position(id).at;
const actor=(s,id)=>s.party.actors.find(m=>m.id===id).actor;
const noFault=s=>assert.deepEqual(s.session.assessment().executionFaults,[]);
const step=(s,id,to)=>s.sceneTurn(id,v=>v.attempts.find(d=>d.adapterId==='move'&&d.to===to));

{
  const s=openStormCove(),session=s.session,ios=s.party.actors.map(m=>m.io),actors=s.party.actors.map(m=>m.actor);
  assert.throws(()=>s.journey(ids,'cove'),/no journey/);
  playCove(s,{finish:false});
  // A mounted gem is not another pickup or installation opportunity.
  s.sceneTurn('rogue',v=>{assert.equal(v.attempts.filter(d=>['take','install'].includes(d.adapterId)).length,0);});
  const r=s.finish();
  assert.equal(s.session,session);
  for(const [i,m] of s.party.actors.entries()){assert.equal(m.actor,actors[i]);assert.equal(m.io,ios[i]);}
  assert.deepEqual([part(r,'rescues'),part(r,'vane')],[1,true]);
  assert.equal(r.cardAssessment.scorable,true);
  assert.equal(r.coverage.rankEligible,false);
  assert.deepEqual(r.coverage.gaps,[]);
  assert.equal(actions(s,'cast:Create or Destroy Water').length,0);
  const pours=actions(s,'quench');
  assert.equal(pours.length,10);
  for(const {id,remaining,delivered} of r.coveDay.water){
    assert.equal(remaining,0);assert.equal(delivered,1);
    const rows=pours.filter(e=>e.declaration.target===id);
    assert.deepEqual(rows.map(e=>e.information[0].remaining),[0.5,0]);
    for(const e of rows){
      const fill=actions(s,'bucket').findLast(b=>b.at<e.at&&b.declaration.item===e.declaration.item);
      assert.equal(fill.declaration.method,'fill');
      assert.equal(e.information[0].volume,0.5);
    }
  }
  const briefs=actions(s,'mayor');
  assert.deepEqual(briefs.map(e=>e.actorId),ids);
  assert.ok(briefs[0].at>pours.at(-1).at);
  assert.equal(new Set(briefs.map(e=>e.actionId)).size,4);
  assert.equal(r.restReceipts.filter(e=>e.kind==='long-rest'&&e.at===28800&&e.origin==='physical-period').length,4);
  const rests=r.restReceipts.filter(e=>e.kind==='short-rest');
  assert.equal(rests.length,4);
  const mid=actions(s,'journey').find(e=>e.declaration.to==='rest-stop').at;
  assert.ok(rests.every(e=>e.at===mid+3600&&e.origin==='physical-period'));
  assert.throws(()=>s.restAll(),/no rest/);
  const moves=actions(s,'move').flatMap(e=>e.effects).filter(e=>e.kind==='transfer');
  for(const to of ['B1','B2','B5-lock','B6-entry','B6-room','B13-cover','B13-hoard'])assert.ok(moves.some(e=>e.to===to));
  assert.ok(s.contacts().some(e=>e.zone==='B1'&&e.contacts.length===3&&e.contacts.every(g=>!g.found&&g.channels.includes('hearing'))));
  assert.ok(s.contacts().some(e=>e.zone==='B2'&&e.contacts.length===9&&e.contacts.every(g=>!g.found)));
  assert.ok(s.contacts().some(e=>e.zone==='B6-door'&&e.contacts.length===7));
  assert.ok(s.contacts().some(e=>e.zone==='B13-hoard'&&e.contacts.length===4&&e.contacts.some(g=>g.id==='Sablewing'&&g.blindsight&&!g.found)));
  for(const name of ['pick-passage','unlock']){
    const [e]=actions(s,name);assert.equal(e.information[0].roll.dc,20);
    assert.equal(e.information[0].roll.passed,true);
  }
  assert.equal(actions(s,'open-passage').length,1);assert.equal(actions(s,'open-door').length,1);
  const doors=actions(s,DD);
  assert.equal(doors.length,2);
  assert.ok(doors.every(e=>e.payment.paid&&e.actorId==='wizard'&&e.information.some(i=>i.outcome==='arrival'&&i.feet<500)));
  assert.deepEqual(doors.map(e=>e.effects[0].ids),[['wizard','rogue'],['wizard','rogue']]);
  assert.equal(actor(s,'wizard').slots[3],actor(s,'wizard').p.slots[3]-2);
  const home=actions(s,'journey').filter(e=>e.effects.some(x=>x.from==='cove'&&x.to==='square'));
  assert.deepEqual(home.map(e=>e.actorId),ids);
  for(const e of home){
    assert.equal(e.elapsed,7200);
    assert.deepEqual(e.effects[0].ids,[e.actorId]);
    assert.deepEqual(e.effects[0].loads.filter(x=>gems.includes(x.id)).map(x=>x.id),e.actorId==='rogue'?gems:[]);
  }
  const installed=actions(s,'install');assert.equal(installed.length,2);
  assert.ok(installed.every(e=>e.at<r.nightAt&&e.at>=home.at(-1).at));
  assert.ok(r.gems.every(g=>g.holder===null&&g.at==='vane'));noFault(s);
}

// Time does not fight a fire, and an interrupted or third-party audience does
// not teach another member directions or move them to the next location.
{
  const s=openStormCove();s.runFire();
  assert.equal(find(s,'wizard','journey',d=>d.to==='square'),undefined);
  s.session.advanceTo(s.session.now+60);
  assert.equal(s.result().coveDay.ready,false);
  s.workAftermath();s.journey(ids,'square');
  const d=find(s,'cleric','mayor'),[q]=s.session.quotes('cleric',d);
  s.session.start(q);s.session.advanceTo(s.session.now+3);
  assert.equal(find(s,'rogue','mayor'),undefined);
  assert.ok(s.session.interrupt('cleric','speaker interrupted','project:test:interrupted-audience'));
  assert.equal(actions(s,'mayor').length,0);
  s.execute('wizard','mayor');
  assert.equal(s.view('wizard').observation.visible.coveDay.pathReceived,true);
  assert.equal(s.view('cleric').observation.visible.coveDay.pathReceived,false);
  assert.equal(s.view('rogue').observation.visible.coveDay.survey,null);
  assert.throws(()=>s.journey(ids,'rest-stop'),/no journey cleric/);
  assert.ok(ids.every(id=>where(s,id)==='square'));
  s.execute('cleric','mayor');s.journey(['wizard'],'rest-stop');
  s.session.advanceTo(s.session.now+1);
  assert.equal(find(s,'wizard','short-rest'),undefined);noFault(s);
}

// A prepared rain slot, pact slots, no short rest, and another carrier.
{
  const s=openStormCove({prepareWater:true,seed:3}),r=playCove(s,{rest:false,caster:'warlock',carrier:'cleric'});
  assert.deepEqual([part(r,'rescues'),part(r,'vane')],[1,true]);
  assert.equal(actions(s,'quench').length,4);
  assert.equal(r.restReceipts.filter(e=>e.kind==='short-rest').length,0);
  assert.ok(actions(s,'cast:Create or Destroy Water')[0].payment.paid);
  assert.equal(actor(s,'warlock').slots[4],actor(s,'warlock').p.slots[4]-2);
  assert.deepEqual(actor(s,'wizard').slots,actor(s,'wizard').p.slots);
  assert.deepEqual(actions(s,'give').flatMap(e=>e.effects).map(e=>[e.entityId,e.toHolder]),gems.map(g=>[g,'cleric']));
  assert.ok(actions(s,'install').every(e=>e.actorId==='cleric'));noFault(s);
}

// Using a pact slot in the fire changes how far the SAME Actor can later go.
for(const rest of [true,false]){
  const s=openStormCove({prepareWater:true}),a=actor(s,'warlock');let spent=false;
  const r=playCove(s,{rest,caster:'warlock',fire:{policy:v=>{
    const water=v.attempts.find(d=>d.adapterId==='cast:Create or Destroy Water'&&!v.observation.visible.fireOut&&d.rank===3&&d.route==='slot'&&d.target==='center');
    const mist=!spent&&v.observation.actorId==='warlock'&&v.attempts.find(d=>d.adapterId==='cast:Misty Step'&&d.target==='doorstep'&&d.route==='slot');
    if(mist){spent=true;return mist;}
    return water??rescuePolicy(v);
  }}});
  assert.ok(spent&&actions(s,'cast:Misty Step')[0].payment.paid);
  assert.equal(actor(s,'warlock'),a);
  assert.equal(actions(s,DD).length,rest?2:1);
  assert.equal(part(r,'vane'),rest);
  assert.equal(r.restReceipts.some(e=>e.actorId==='warlock'&&e.kind==='short-rest'&&e.recoveryEvidence.method==='Actor.rest'),rest);
  if(!rest)assert.ok(r.gems.every(g=>g.holder==='rogue'&&g.at==='B13-entry'));
  noFault(s);
}

// Actual parrot contact alerts the guard group before the next arrival.
{
  const s=openStormCove({entrance:'exposed'}),r=playCove(s);
  assert.equal(r.alarm,true);
  assert.ok(r.coveDay.b2Alert.observedBy.startsWith('parrot-'));
  const b2=s.contacts().find(e=>e.zone==='B2'&&e.seen);
  assert.ok(b2&&b2.at>=r.coveDay.b2Alert.at&&b2.contacts.some(g=>g.found&&g.kind==='Pirate Captain'));
  assert.equal(where(s,'rogue'),'B2');
  assert.equal(actions(s,'take').length,0);assert.equal(r.cardAssessment.scorable,false);
  assert.throws(()=>s.sceneTurn('rogue',()=>null),/unavailable/);noFault(s);
}

for(const [opts,expected] of [[{survey:false},'no survey'],[{declines:'rogue'},'declined'],[{tools:false},'padlock']]){
  const s=openStormCove(opts),r=playCove(s,{rest:false});
  assert.equal(actions(s,DD).length,0,expected);assert.equal(part(r,'vane'),false,expected);
  if(expected==='padlock'){
    assert.equal(r.coveDay.passage,'locked');assert.equal(where(s,'rogue'),'B5-lock');
    assert.equal(find(s,'rogue','journey',d=>d.to==='B6-entry'),undefined);
  }else assert.equal(s.session.position('B6-gem').holder,'rogue');
  noFault(s);
}

{
  const s=openStormCove({landing:'rockfall'}),a=actor(s,'wizard'),b=actor(s,'rogue'),hp=[a.hp,b.hp];
  const r=playCove(s,{rest:false}),[e]=actions(s,DD),hit=e.information.find(i=>i.outcome==='blocked');
  assert.ok(e.payment.paid);assert.equal(hit.faces.length,4);assert.deepEqual(e.effects,[]);
  const dmg=hit.faces.reduce((n,v)=>n+v,0);
  assert.deepEqual([a.hp,b.hp],hp.map(n=>n-dmg));
  assert.equal(a.slots[3],a.p.slots[3]-1);assert.ok(ids.every(id=>where(s,id)==='cove'));
  assert.equal(part(r,'vane'),false);noFault(s);
}

for(const variant of [
  {opts:{b13Cover:'three-quarters'},gap:'Actual guardian detection',alarm:true,last:'B13-cover'},
  {opts:{acoustics:'unbound'},gap:'B2: no qualified acoustic ruling',alarm:false,last:'B2'},
  {opts:{fireLayout:'roof-and-kitchen',prepareWater:true},gap:'Remaining houses/tavern',alarm:false},
]){
  const s=openStormCove(variant.opts),r=playCove(s,{rest:false});
  assert.equal(r.alarm,variant.alarm);assert.equal(r.cardAssessment.scorable,false);
  assert.ok(r.coverage.gaps.some(g=>g.reason.includes(variant.gap)));
  if(variant.last)assert.equal(where(s,'rogue'),variant.last);
  else{assert.ok(r.coveDay.inaccessible.includes('sealed-embers'));assert.equal(actions(s,'mayor').length,0);}
  assert.equal(actions(s,'install').length,0);noFault(s);
}

for(const ctl of [{takeSecond:false},{install:false},{returnDelay:15000}]){
  const s=openStormCove(),r=playCove(s,ctl);assert.equal(part(r,'vane'),false);
  if(!ctl.returnDelay)assert.equal(where(s,'B6-gem'),ctl.takeSecond===false?'vane':'square');
  else{
    assert.ok(s.session.audit().some(e=>e.type==='interruption'&&e.reason==='deadline'&&e.adapterId==='journey'));
    assert.ok(ids.every(id=>where(s,id)==='cove'));
  }
  noFault(s);
}

// Manual split and optional kitchen branch: the other members do not arrive
// with the scout. Unexecuted combat is an explicit gap, never a cleared room.
{
  const s=openStormCove();s.runFire();s.workAftermath();s.journey(ids,'square');
  s.execute('rogue','mayor');s.journey(['rogue'],'rest-stop');s.journey(['rogue'],'cove');
  assert.equal(find(s,'rogue','offer-passage'),undefined);
  s.sceneTurn('rogue',v=>v.attempts.find(d=>d.adapterId==='hide'&&d.channel==='bonus'));
  step(s,'rogue','B1');step(s,'rogue','B2');step(s,'rogue','B4');
  assert.equal(where(s,'rogue'),'B4');
  assert.ok(s.result().coverage.gaps.some(g=>g.reason.includes('Two Grick Ancients')));
  assert.ok(ids.slice(0,3).every(id=>where(s,id)==='square'));noFault(s);
}

// No opt-in: the old limited route remains in the derived copy as well.
{
  const s=openStorm({prepareWater:true,layout:'covered-fixture'}),r=playStorm(s);
  assert.equal(part(r,'vane'),true);assert.equal(r.cardAssessment.scorable,false);
  assert.equal(s.workAftermath,undefined);noFault(s);
}

// All the way from the morning slot choice to two separate, paid casts.
// Neither a survey without the spellbook nor a book without the survey is a
// retroactive swap. A second competent actor can take over the round trip.
for(const [book,survey,rest,caster,expected] of [
  ['carried',true,true,'wizard','wizard'], ['carried',false,true,'available',null],
  ['lodging',true,true,'wizard',null], ['lodging',true,true,'available','warlock'],
  ['carried',true,false,'wizard',null]
]){
  const s=openStormCove({field:{book,opening:'locks',study:'survey'},survey});
  const r=playCove(s,{rest,caster}), plan=r.coveDay.scout;
  assert.deepEqual(plan.periods[0].choice,['Dimension Door','Knock']);
  assert.equal(plan.periods[0].survey,false);
  assert.equal(plan.periods.length,1+Number(rest));
  if(rest){
    assert.equal(plan.periods[1].readable,book==='carried');
    assert.deepEqual(plan.periods[1].choice,expected==='wizard'?['Knock','Dimension Door']:null);
    assert.ok(actions(s,'mayor').find(e=>e.actorId==='wizard').at<plan.periods[1].at);
  }
  assert.deepEqual(actions(s,DD).map(e=>[e.actorId,e.payment.cost.slotRank]),
    expected?Array(2).fill([expected,expected==='wizard'?4:5]):[]);
  assert.equal(actions(s,'install').length,expected?2:0);
  assert.equal(part(r,'vane'),!!expected);noFault(s);
}

// A view of B5 does not reveal B6. No tool, no prepared Knock and a late
// arrival are different from being interrupted by an unresolved reaction.
for(const [scouting,tools,rest,study] of [
  ['report',true,true,true], ['report',true,false,false],
  ['silent',false,true,false], ['report',false,true,true],
]){
  const s=openStormCove({tools,field:{study:'report'}});
  const r=playCove(s,{scouting,rest,caster:'available'}), facts=r.coveDay.scout;
  assert.equal(facts.observation.lock,'B5');
  assert.equal(!!facts.report,scouting==='report');
  if(facts.report){
    assert.equal(facts.report.source,facts.observation.actionId);
    assert.ok(facts.observation.at<facts.report.at);
    assert.equal(s.view('cleric').observation.visible.coveDay.scout.heard,null);
  }
  assert.equal(!!facts.periods[1]?.choice,study);
  if(study)assert.deepEqual(facts.periods[1].choice,['Invisibility','Knock']);
  if(tools){
    assert.equal(actions(s,'take').length,2);
    assert.equal(actions(s,'install').length,rest?0:2);
    assert.equal(facts.sounds.length,0);
  }else if(study){
    assert.equal(facts.sounds.length,1);
    assert.equal(facts.sounds[0].rangeFt,300);
    assert.equal(r.coveDay.passage,'unlocked');
    assert.equal(actions(s,'open-passage').length,0);
    assert.equal(actions(s,'cast:Knock')[0].payment.cost.slotRank,2);
    assert.equal(r.cardAssessment.parts[1].value,null);
  }else{
    assert.equal(facts.sounds.length,0);
    assert.equal(r.coveDay.passage,'locked');
    assert.equal(actions(s,'cast:Knock').length,0);
  }
  noFault(s);
}
{
  const s=openStormCove({sideDoor:'exposed'}),r=playCove(s);
  const [open]=actions(s,'open-door');
  assert.ok(open&&s.contacts().find(e=>e.seen&&e.zone==='B6-door'&&e.at>=open.at));
  assert.equal(actions(s,'take').length,0);assert.equal(r.cardAssessment.parts[1].value,null);
  noFault(s);
}

{
  const s=openStormCove({survey:false});
  const result=playCove(s,{explore:true});
  assert.equal(where(s,'rogue'),'B4');
  assert.equal(s.session.position('B6-gem').holder,'rogue');
  assert.equal(result.coveDay.briefings.some(b=>b.itinerary),false);
  assert.equal(actions(s,DD).length,0);
  assert.equal(result.cardAssessment.parts[1].value,null);
  assert(result.coverage.gaps.some(g=>g.reason.includes('B4')));
  noFault(s);
}
console.log('2D Cove child: whole day, source contacts, paid alternatives and deterministic counterexamples passed');
