import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const root=pathToFileURL(process.argv[2]+'/');
const {openStorm,playStorm}=await import(new URL('storm.mjs',root));
const {rescuePolicy,evacuationPolicy}=await import(new URL('storm_policy.mjs',root));
const ids=['wizard','cleric','warlock','rogue'];
const part=(r,id)=>r.localScore.parts.find(p=>p.id===id).value;
const completions=(s,id)=>s.session.audit().filter(e=>e.type==='completion'&&e.adapterId===id);
const member=(s,id)=>s.party.actors.find(m=>m.id===id);
const find=(v,id,p=()=>true)=>v.attempts.find(d=>d.adapterId===id&&p(d));
const noFault=s=>assert.deepEqual(s.session.assessment().executionFaults,[]);
const summary=[];

// Querying cannot create turns, preparations, equipment or time. Both branches
// share a real prior-night clock and the same sunset, including sensitivity caps.
{
  const a=openStorm({seed:1}),c=member(a,'cleric'),before=c.io.snapshot(),prepared=c.access().ordinaryPrepared;
  for(let i=0;i<5;i++)a.view('cleric');
  assert.deepEqual(c.io.snapshot(),before);assert.equal(a.session.now,0);
  assert.equal(a.session.position('unconscious').at,'offstage');
  assert.ok(!a.view('cleric').observation.visible.rescueSignals.length);
  a.morningSetup();assert.equal(a.session.now,28806);
  assert.deepEqual(c.access().ordinaryPrepared,prepared);
  const rest=a.result().restReceipts.find(e=>e.actorId==='cleric');
  assert.equal(rest.at,28800);assert.equal(rest.origin,'physical-period');
  assert.throws(()=>c.prepare({...rest},prepared),/rest|window|foreign/i);
  assert.throws(()=>a.party.rests.apply({completed:true,kind:'short-rest'}),/foreign|unbound Storm rest/);
  assert.equal(a.session.position('unconscious').at,'bar');
  // These are real current source qualifications, not executed rescue credit.
  // The shared relocation module's target/consent/landing binding remains a
  // declared Storm gap; ordinary Athletics and rain are not a class ceiling.
  for(const id of ['wizard','warlock']){
    const m=member(a,id),before=m.io.snapshot();assert.ok(m.access().prepared.includes('Dimension Door'));
    const qs=m.sourceInventory.filter(g=>g.resource==='Dimension Door').flatMap(g=>m.io.enumerate(
      {actorId:id,claim:{spell:g.resource,grantId:g.grantId}},m.io.snapshot())).filter(q=>q.cost.route==='slot');
    assert.deepEqual(qs.map(q=>q.cost.rank),id==='wizard'?[4,5]:[5]);
    assert.ok(qs.every(q=>q.cost.channel==='main'&&q.cost.duration===6&&q.cost.cast.components.verbal));
    assert.deepEqual(m.io.snapshot(),before);
  }
  const variants=[2,3,4].map(collapseRound=>{
    const s=openStorm({seed:1,collapseRound,prepareWater:true});s.morningSetup();
    assert.equal(s.result().nightAt,a.result().nightAt);
    assert.equal(s.result().fireAt,a.result().fireAt);
    const p=member(s,'cleric').access().ordinaryPrepared;
    assert.ok(p.includes('Create or Destroy Water'));assert.equal(p.length,prepared.length);
    assert.equal(prepared.filter(n=>!p.includes(n)).length,1);noFault(s);return p;
  });
  assert.deepEqual(variants[0],variants[1]);assert.deepEqual(variants[1],variants[2]);noFault(a);
}

let baseline;
{
  const s=openStorm({seed:1,layout:'covered-fixture',prepareWater:true}),actors=s.party.actors.map(m=>m.actor),ios=s.party.actors.map(m=>m.io);
  const r=playStorm(s);baseline={s,r};
  assert.equal(part(r,'rescues'),1);assert.equal(part(r,'vane'),true);
  assert.equal(r.coverage.rankEligible,false);assert.equal(r.cardAssessment.scorable,false);
  assert.equal(r.cardAssessment.parts.find(p=>p.id==='vane').value,null);
  assert.ok(r.cardAssessment.parts.find(p=>p.id==='vane').reasons.some(x=>x.includes('Whole printed cove')));
  assert.deepEqual(s.party.actors.map(m=>m.actor),actors);assert.deepEqual(s.party.actors.map(m=>m.io),ios);
  assert.equal(r.restReceipts.filter(e=>e.kind==='short-rest').length,4);
  assert.equal(r.restReceipts.filter(e=>e.kind==='long-rest').length,4);
  assert.ok(r.equipmentAllocation.remainingCp>=0);
  const work=completions(s,'rescue');assert.deepEqual(new Set([...work,...completions(s,'cast:Create or Destroy Water')].map(e=>e.actorId)),new Set(ids));
  for(const id of ['pinned','unconscious','kitchen'])assert.equal(s.turns().filter(t=>t.id===id).length,3);
  assert.equal(s.initiative().length,11);
  assert.ok(s.initiative().every(x=>x.total===x.face+x.modifier&&x.face>=1&&x.face<=20));
  const wake=work.find(e=>e.declaration.method==='wake');
  assert.ok(wake.effects.every(x=>x.kind!=='transfer'));
  const escaped=completions(s,'move').find(e=>e.actorId==='unconscious'&&e.effects.some(x=>x.to==='fire-safe'));
  assert.ok(escaped.at>=wake.at);
  assert.ok(s.turns().some(t=>t.id==='unconscious'&&t.at===escaped.at));
  const leaseMain=new Map();
  for(const e of s.session.audit().filter(e=>e.type==='completion'&&e.channel==='main')){
    const key=e.actorId+':'+e.at;leaseMain.set(key,(leaseMain.get(key)??0)+1);
  }
  assert.ok([...leaseMain.values()].every(n=>n===1));
  const installed=completions(s,'install');assert.equal(installed.length,2);
  assert.equal(installed[0].at,installed[1].at);
  assert.deepEqual(installed.map(e=>e.channel),['free','main']);
  assert.deepEqual(new Set(installed.flatMap(e=>e.effects.filter(x=>x.kind==='custody').map(x=>x.entityId))),new Set(['B6-gem','B13-gem']));
  assert.ok(r.gems.every(g=>g.at==='vane'&&g.holder===null));
  assert.ok(s.contacts().filter(x=>x.zone.startsWith('B6-')).every(x=>x.contacts.length===7));
  const dragon=s.contacts().flatMap(x=>x.contacts).find(g=>g.id==='Sablewing'&&g.blindsight);
  assert.ok(dragon&&dragon.cover==='total'&&!dragon.found&&dragon.stealthDC>=23);
  assert.ok(s.checks().some(c=>c.skill==='Tools'&&c.dc===20&&c.modifier===13&&c.faces.length===2&&c.floor===10));
  assert.equal(s.dialogues().length,1);assert.equal(s.dialogues()[0].status,'resolved');
  assert.ok(s.view('wizard').observation.facts.some(f=>f.predicate==='reportedClaim'&&f.subject==='pinned'));
  noFault(s);summary.push({case:'conditional-complete',at:installed[1].at,localParts:[1,true],wholeCard:'gap'});
}

// No interaction is not a hidden success. The warped door blocks BOTH ways,
// and healing the uninjured unconscious bartender is not a wake-up operation.
{
  const s=openStorm({seed:1});s.runFire({policy:()=>null});const r=s.finish();
  assert.equal(part(r,'rescues'),0);assert.ok(r.victims.every(n=>n.dead));
  assert.equal(r.victims.find(n=>n.id==='kitchen').at,'kitchen');
  assert.equal(completions(s,'rescue').length,0);noFault(s);
  const h=openStorm({seed:1,helperResponse:false});let cast=false;
  h.runFire({policy:v=>{
    if(v.observation.actorId!=='cleric'||cast)return null;
    const d=find(v,'cast:Healing Word',d=>d.target==='unconscious'&&d.route==='slot'&&d.rank===1);
    if(d)cast=true;return d??find(v,'move',d=>d.to==='doorstep');
  }});
  const paid=completions(h,'cast:Healing Word');assert.equal(paid.length,1);
  assert.equal(paid[0].payment.paid,true);assert.equal(paid[0].information[0].healed,0);
  assert.equal(h.result().victims.find(n=>n.id==='unconscious').unconscious,true);
  assert.equal(h.result().victims.find(n=>n.id==='unconscious').hp,4);noFault(h);
}

// Actual Athletics failures: no crowbar doesn't become a difficulty change.
// NPCs cannot walk through the still-warped frame; unresolved collapse effects
// are marked, and cannot authorize a later healthy departure.
{
  const s=openStorm({seed:1,crowbars:false});s.runFire();const r=s.finish();
  assert.equal(part(r,'rescues'),2/3);
  const n=r.victims.find(x=>x.id==='kitchen');assert.equal(n.at,'kitchen');assert.equal(n.locked,true);assert.equal(n.healthCurrent,false);
  assert.ok(s.checks().filter(c=>c.dc===15).every(c=>c.faces.length===1));
  assert.throws(()=>s.sceneTurn('wizard',evacuationPolicy),/post-collapse|unavailable/);noFault(s);
  summary.push({case:'no-crowbar',rescues:part(r,'rescues'),remaining:n.id});
}

// The PC policy never reads the collapse cap. The timing sensitivity uses
// identical choices until the earlier physical world event intervenes.
{
  const traces=[];
  for(const collapseRound of [2,3,4]){
    const s=openStorm({seed:1,collapseRound});s.runFire();const r=s.finish();
    assert.equal(s.turns().length,11*collapseRound);
    const collapse=s.session.audit().find(e=>e.type==='world'&&e.declaration?.event==='collapse');
    assert.equal(collapse.at,28806+6*collapseRound);
    traces.push(completions(s,'rescue').filter(e=>e.at<28818).map(e=>[e.actorId,e.at,e.declaration]));noFault(s);
    summary.push({case:'collapse-'+collapseRound,rescues:part(r,'rescues'),remaining:r.victims.filter(v=>v.at!=='fire-safe').map(v=>v.id)});
  }
  assert.deepEqual(traces[0],traces[1]);assert.deepEqual(traces[1],traces[2]);
}

// Prepared source-slot water can douse the fire, with real M and rank >= 3.
// DI is a distinct real payment; its level-1 effect is not a third-level slot.
{
  const run=(options,route,rank)=>{
    const s=openStorm({seed:1,helperResponse:false,...options});let used=false;
    s.runFire({policy:v=>{
      if(v.observation.actorId!=='cleric'||used)return null;
      const d=find(v,'cast:Create or Destroy Water',d=>d.route===route&&d.rank===rank);
      if(d)used=true;return d;
    }});return s;
  };
  const yes=run({prepareWater:true},'slot',3),low=run({prepareWater:true},'slot',1),no=run({prepareWater:true,pouches:false},'slot',3),unprepared=run({},'slot',3),di=run({pouches:false},'intervention',1);
  assert.equal(yes.result().fireOut,true);assert.equal(low.result().fireOut,false);
  assert.equal(no.result().fireOut,false);assert.equal(unprepared.result().fireOut,false);assert.equal(di.result().fireOut,false);
  assert.equal(completions(yes,'cast:Create or Destroy Water').length,1);
  assert.equal(completions(no,'cast:Create or Destroy Water').length,0);
  assert.equal(completions(unprepared,'cast:Create or Destroy Water').length,0);
  assert.equal(member(yes,'cleric').actor.slots[2],member(yes,'cleric').actor.p.slots[2]-1);
  assert.equal(member(di,'cleric').actor.di,false);
  assert.deepEqual(member(di,'cleric').actor.slots,member(di,'cleric').actor.p.slots);
  for(const s of [yes,low,no,unprepared,di])noFault(s);
}

// Carrying is a real grapple/drag relation and joint movement, not a passenger
// success flag. The uninjured bartender wakes only at the outside threshold.
{
  const run=nelidaWeight=>{
    const s=openStorm({seed:1,helperResponse:false,nelidaWeight});let grabbed=false;
    s.runFire({policy:v=>{
      if(v.observation.actorId!=='warlock')return null;
      if(grabbed){return find(v,'release',()=>v.observation.visible.at==='fire-safe')??evacuationPolicy(v);}
      const g=find(v,'grab');if(g){grabbed=true;return g;}
      const next={'fire-safe':'doorstep',doorstep:'entry',entry:'aisle',aisle:'beam',beam:'bar-half','bar-half':'bar'}[v.observation.visible.at];
      return find(v,'move',d=>d.to===next)??find(v,'dash');
    }});return s;
  };
  const light=run(90),heavy=run(130);
  assert.equal(light.result().victims.find(n=>n.id==='unconscious').at,'fire-safe');
  assert.equal(light.result().victims.find(n=>n.id==='unconscious').unconscious,false);
  assert.ok(completions(light,'move').some(e=>e.effects.some(x=>x.ids?.includes('warlock')&&x.ids.includes('unconscious'))));
  assert.notEqual(heavy.result().victims.find(n=>n.id==='unconscious').at,'fire-safe');
  assert.ok(completions(heavy,'move').some(e=>e.effects.some(x=>x.ids?.includes('unconscious'))));
  assert.ok(completions(heavy,'grab')[0].information[0].actualLoad>120);
  noFault(light);noFault(heavy);
}

// Geometry and exposure, not a rank>=3 success flag. Two genuinely paid first-
// level casts at different legal origins can cover the authored hall together.
{
  const s=openStorm({seed:1,prepareWater:true,helperResponse:false});let count=0;
  s.runFire({policy:v=>{
    if(v.observation.actorId!=='cleric'||count===2)return null;
    const d=find(v,'cast:Create or Destroy Water',d=>d.route==='slot'&&d.rank===1&&d.target===['front','back'][count]);
    if(d)count++;return d;
  }});
  assert.equal(count,2);assert.equal(s.result().fireOut,true);
  const paid=completions(s,'cast:Create or Destroy Water');assert.equal(paid[1].at-paid[0].at,6);
  assert.equal(paid[0].information[0].geometry.side,30);
  assert.ok(paid[0].information[0].geometry.rows.some(r=>!r.contained));
  assert.equal(member(s,'cleric').actor.slots[0],member(s,'cleric').actor.p.slots[0]-2);
  assert.equal(member(s,'cleric').actor.slots[2],member(s,'cleric').actor.p.slots[2]);noFault(s);
  const covered=openStorm({seed:1,prepareWater:true,helperResponse:false,fireLayout:'roof-and-kitchen'});let cast=false;
  covered.runFire({policy:v=>{
    const d=!cast&&find(v,'cast:Create or Destroy Water',d=>d.route==='slot'&&d.rank===3&&d.target==='center');
    if(d)cast=true;return d;
  }});
  const rows=completions(covered,'cast:Create or Destroy Water')[0].information[0].geometry.rows;
  assert.ok(rows.find(r=>r.id==='roof-fire').blocked.includes('roof'));
  assert.ok(rows.find(r=>r.id==='kitchen-fire').blocked.includes('kitchen-wall'));
  assert.equal(rows.find(r=>r.id==='sealed-embers').exposed,false);
  assert.equal(covered.result().fireOut,false);assert.ok(covered.result().coverage.gaps.some(g=>g.reason.includes('Remaining flames')));noFault(covered);
  const range=openStorm({seed:1,prepareWater:true});let seen=false;
  range.runFire({policy:v=>{
    if(v.observation.actorId!=='cleric')return null;
    if(v.observation.visible.at==='sea'){
      assert.ok(!find(v,'cast:Create or Destroy Water',d=>d.target==='center'));
      assert.ok(find(v,'cast:Create or Destroy Water',d=>d.target==='front'));seen=true;return null;
    }
    return find(v,'move',d=>d.to==='sea');
  }});assert.ok(seen);noFault(range);
}

// Repeated observations/quotes do not roll checks or create extra own actions.
{
  const plain=openStorm({seed:1});plain.runFire();
  const s=openStorm({seed:1});let stale=null,replayed=0;
  s.runFire({policy:v=>{
    if(stale){assert.throws(()=>s.session.start(stale),/stale|action window|unavailable|spent/);stale=null;replayed++;}
    const before=member(s,v.observation.actorId).io.snapshot();
    for(const d of v.attempts)s.session.quotes(v.observation.actorId,d);
    assert.deepEqual(member(s,v.observation.actorId).io.snapshot(),before);
    const d=rescuePolicy(v);
    if(d?.adapterId==='rescue')stale=s.session.quotes(v.observation.actorId,d)[0];
    return d;
  }});
  assert.ok(replayed>0);assert.deepEqual(s.checks(),plain.checks());noFault(s);
}

// Actual Influence action activates actual helpers; it never directly moves
// a rescued person or invents an instantaneous extinguishing result.
{
  const s=openStorm({seed:1});s.runFire({policy:v=>v.observation.actorId==='warlock'?find(v,'rally',d=>d.skill==='Persuasion'):null});
  const calls=completions(s,'rally');assert.ok(calls.length>0);
  assert.ok(calls.every(e=>e.information[0].roll.dc===12&&e.information[0].roll.modifier===9&&!e.effects.length));
  assert.ok(completions(s,'rescue').some(e=>e.actorId.startsWith('rescuer-')));noFault(s);
}

// A real paid spell is spent before the one-hour opportunity and the SAME
// source Actor receives the actual Short Rest. No cove or elapsed-time refill.
{
  const s=openStorm({seed:1,layout:'covered-fixture',prepareWater:true}),a=member(s,'warlock').actor;let cast=false;
  s.runFire({policy:v=>{
    const water=!v.observation.visible.fireOut&&find(v,'cast:Create or Destroy Water',d=>d.route==='slot'&&d.rank===3&&d.target==='center');
    if(water)return water;
    if(v.observation.actorId==='warlock'&&!cast){const d=find(v,'cast:Misty Step',d=>d.target==='doorstep'&&d.route==='slot');if(d){cast=true;return d;}}
    return rescuePolicy(v);
  }});
  assert.ok(cast);assert.equal(a.slots[4],a.p.slots[4]-1);
  s.journey(ids,'square');s.execute('wizard','mayor');s.journey(ids,'rest-stop');
  s.restAll();assert.deepEqual(a.slots,a.p.slots);
  assert.equal(s.result().restReceipts.filter(e=>e.kind==='short-rest').length,4);
  assert.throws(()=>s.restAll(),/no rest/);s.journey(ids,'cove');
  assert.ok(!s.view('warlock').attempts.some(d=>d.adapterId==='short-rest'));
  assert.throws(()=>s.party.rests.begin('warlock','short'),/unbound Storm rest/);
  s.sceneTurn('warlock',v=>find(v,'cast:Misty Step',d=>d.target==='B6-entry'&&d.route==='slot'));
  const before=a.slots.slice();s.session.advanceTo(s.session.now+3600);assert.deepEqual(a.slots,before);noFault(s);
  const delayed=openStorm({seed:1,prepareWater:true,layout:'covered-fixture'});
  delayed.runFire({policy:v=>find(v,'cast:Create or Destroy Water',d=>!v.observation.visible.fireOut&&d.route==='slot'&&d.rank===3&&d.target==='center')??rescuePolicy(v)});
  delayed.journey(ids,'square');delayed.execute('wizard','mayor');delayed.journey(ids,'rest-stop');
  delayed.session.advanceTo(delayed.session.now+1);
  assert.ok(!delayed.view('warlock').attempts.some(d=>d.adapterId==='short-rest'));
  assert.throws(()=>delayed.restAll(),/no rest/);noFault(delayed);
}

// Bucket work has its own movement and two distinct objects, never an instant
// rescue/outcome effect from a successful Influence check.
{
  const s=openStorm({seed:1});s.runFire();const b=completions(s,'bucket');
  assert.ok(b.some(e=>e.declaration.method==='fill'));assert.ok(b.some(e=>e.declaration.method==='throw'));
  assert.deepEqual(new Set(b.map(e=>e.declaration.item)),new Set(['bucket-1-pail','bucket-2-pail']));
  assert.ok(b.every(e=>e.information[0].cubicFeet===0.5));
  assert.equal(s.result().fireOut,false);
}

for(const [label,options,play] of [
  ['one-stone',{seed:1,layout:'covered-fixture',prepareWater:true},{takeSecond:false}],
  ['not-installed',{seed:1,layout:'covered-fixture',prepareWater:true},{install:false}],
  ['late',{seed:1,layout:'covered-fixture',prepareWater:true},{returnDelay:15000}],
  ['blindsight',{seed:1,layout:'covered-fixture',b13Cover:'three-quarters',prepareWater:true},{}],
  ['printed-map-gap',{seed:1,prepareWater:true},{}],
  ['bucket-aftermath-gap',{seed:1,layout:'covered-fixture'},{}]
]){
  const s=openStorm(options),r=playStorm(s,play);
  assert.equal(part(r,'rescues'),1);assert.equal(part(r,'vane'),false);assert.equal(r.cardAssessment.scorable,false);noFault(s);
  if(label==='not-installed')assert.ok(r.gems.every(g=>g.holder==='rogue'&&g.at==='square'));
  if(label==='late'){
    assert.equal(r.nightAt,baseline.r.nightAt);assert.ok(r.at>r.nightAt);
    assert.ok(s.session.audit().some(e=>e.type==='interruption'&&e.adapterId==='journey'&&e.reason==='deadline'));
    assert.equal(completions(s,'install').length,0);
  }
  if(label==='blindsight'){
    assert.equal(r.alarm,true);assert.ok(s.contacts().some(x=>x.contacts.some(g=>g.id==='Sablewing'&&g.blindsight&&g.found)));
    assert.equal(r.gems.find(g=>g.id==='B13-gem').holder,null);
    assert.throws(()=>s.sceneTurn('rogue',()=>null),/unavailable/);
  }
  summary.push({case:label,localParts:[part(r,'rescues'),part(r,'vane')],alarm:r.alarm});
}
// Root's natural v1 blockers: released NPCs may still await their OWN turn to
// leave. The PC remembers its actual observations; it does not repeatedly
// re-enter just because its current exterior view has no interior signals.
for(const seed of [3,4]){
  const s=openStorm({seed,prepareWater:true,layout:'covered-fixture'});
  const r=playStorm(s,{finish:false});noFault(s);
  assert.ok(r.victims.every(v=>v.at==='fire-safe'));
  const turns=s.turns().filter(t=>t.id==='rogue').slice(0,3);
  assert.ok(turns.every(t=>t.moved<=t.movementBudget));
  assert.equal(turns[2].moved,0,'known released victims do not make the PC bounce at the doorway');
  const second=completions(s,'move').filter(e=>e.actorId==='rogue'&&e.at===turns[1].at);
  assert.equal(second.filter(e=>e.effects.some(x=>x.from==='fire-safe'&&x.to==='doorstep')).length,0);
  const history=s.view('rogue').observation.visible.rescueHistory;
  for(const [id,key] of [['pinned','pinned'],['unconscious','unconscious'],['kitchen','locked']]){
    assert.equal(history.find(h=>h.id===id)[key],false);
    assert.ok(s.view('rogue').observation.facts.some(f=>f.subject===id&&f.predicate==='rescue-condition'&&f.value[key]===false));
  }
  assert.ok(r.gems.every(g=>g.at==='vane'));summary.push({case:'public-history-'+seed,rogueTurns:turns});
}

// More than sixteen declarations can be entirely legal: eighteen 5-ft moves
// plus a main Dash and a Cunning Action Dash spend exactly 90 ft, not a new turn.
{
  const s=openStorm({seed:1});s.runFire({policy:v=>{
    if(v.observation.actorId!=='rogue')return null;
    const to=v.observation.visible.at==='fire-safe'?'doorstep':'fire-safe';
    return find(v,'move',d=>d.to===to)??find(v,'dash');
  }});
  for(const t of s.turns().filter(t=>t.id==='rogue')){
    assert.equal(t.actions,20);assert.equal(t.moved,90);assert.equal(t.movementBudget,90);
    const dash=completions(s,'dash').filter(e=>e.actorId==='rogue'&&e.at===t.at);
    assert.deepEqual(dash.map(e=>e.channel),['main','bonus']);
  }
  noFault(s);
}

// Natural seed5: Hide total20, PP21, distance48.99, Total Cover, no modeled
// audible footsteps. Neither PP nor in-range-but-blocked Blindsight can find
// the Wizard. This is conditional on the explicitly declared acoustic fixture.
{
  const s=openStorm({seed:5,prepareWater:true,layout:'covered-fixture'});
  s.runFire({policy:v=>!v.observation.visible.fireOut&&find(v,'cast:Create or Destroy Water',d=>d.route==='slot'&&d.rank===3&&d.target==='center')||rescuePolicy(v)});
  s.journey(ids,'square');s.execute('wizard','mayor');
  for(const to of ['rest-stop','cove','B6-entry','B13-entry'])s.journey(['wizard'],to);
  s.sceneTurn('wizard',v=>find(v,'hide',d=>d.channel==='main'));
  const hide=s.checks().findLast(c=>c.actorId==='wizard'&&c.skill==='Stealth');
  assert.equal(hide.total,20);assert.equal(hide.passed,true);
  const dragon=s.contacts().at(-1).contacts.find(g=>g.id==='Sablewing');
  assert.equal(dragon.cover,'total');assert.equal(dragon.blindsight,true);
  assert.equal(dragon.ordinaryFootstepsAudible,false);assert.deepEqual(dragon.channels,[]);
  assert.equal(dragon.passive,21);assert.equal(dragon.found,false);
  assert.equal(s.result().alarm,false);assert.equal(s.result().sensingGap,false);noFault(s);
  const unknown=openStorm({seed:1,prepareWater:true,layout:'covered-fixture',acoustics:'unbound'}),u=playStorm(unknown);
  assert.equal(u.alarm,false);assert.equal(u.sensingGap,true);
  assert.ok(u.coverage.gaps.some(g=>g.reason.includes('Perceptual outcome unbound')));
  assert.ok(u.gems.every(g=>g.holder===null));assert.equal(u.cardAssessment.scorable,false);noFault(unknown);
  const audible=openStorm({seed:1,prepareWater:true,layout:'covered-fixture',acoustics:'audible'}),a=playStorm(audible);
  assert.equal(a.alarm,true);assert.ok(audible.contacts().some(c=>c.contacts.some(g=>g.found&&g.channels.includes('hearing'))));noFault(audible);
}

// Knock qualification/source rows are not an executed scene door effect. The
// untested automatic-open shortcut is absent; the original prepared Wizard
// remains unchanged, and this missing alternative is explicit.
{
  const s=openStorm({seed:1});
  assert.ok(!member(s,'wizard').access().prepared.includes('Knock'));
  assert.ok(!s.session.manifest().adapters.some(a=>a.id==='cast:Knock'));
  assert.ok(s.result().coverage.alternativeEffects.some(g=>g.startsWith('Knock:')&&g.includes('unstuck/unlocked is not opened')));
}
console.log(JSON.stringify({source:'Cold original L10 picks + native IO + Session',tests:'Storm v2 causal regressions passed',summary}));
