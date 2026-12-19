import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const lib=n=>import(pathToFileURL(join(process.argv[2],n+'.mjs')));
const {openColumn}=await lib('evacuation_column'),{driveColumn}=await lib('evacuation_column_policy');
const col=i=>`column-${String(i).padStart(4,'0')}`;
const part=(a,id)=>a.contract().parts.find(p=>p.id===id).value;
const committed=(a,id)=>a.session.audit().filter(e=>e.adapterId===id&&['world','completion'].includes(e.type));
function harness(options){
  const episode=openColumn(options),a=episode.authority;
  const offers=id=>{a.window();return episode.control(id).candidates();};
  const use=(id,kind,where=()=>true)=>{
    const c=episode.control(id),h=offers(id).find(x=>x.kind===kind&&where(x));
    assert(h,`${id} could not ${kind} at ${a.session.now}: ${JSON.stringify(c.view().visible)}`);
    const r=c.execute(h);a.advance(r.due);return r;
  };
  function negotiate(terms='promise-dragon'){
    use('rogue','hail');a.advance(a.session.now+1);use('rogue',terms);a.advance(a.session.now+1);
  }
  function postWizard(){
    use('wizard','deploy-exit',x=>x.track===0);use('wizard','cross-crew');a.advance(a.session.now+1);use('wizard','walk-exit');
  }
  return {episode,a,offers,use,negotiate,postWizard,close:()=>a.advance(a.session.verificationHeader().deadline.at)};
}

test('1000 main through the T5 dragon-debt deal, with eight distinct guard members',()=>{
  const h=harness(),{a}=h;
  const r=driveColumn(h.episode,{until:9500});h.close();
  assert.equal(r.phase,'performed');assert.equal(r.debt.outstanding,true);assert.deepEqual(r.eaten,[]);
  const roster=a.session.verificationHeader().groups['main-column'];
  assert.equal(roster.length,1000);assert.equal(new Set(roster).size,1000);
  assert.deepEqual(r.viaT5,roster);assert.deepEqual(r.viaSpells,[]);
  assert.equal(r.firstAdmissions.length,1000);assert(r.firstAdmissions.every(([,t])=>t<86400));
  const guards=r.guards.flatMap(g=>g.members.map(m=>m.id));
  assert.equal(guards.length,8);assert.equal(new Set([...roster,...guards]).size,1008);
  assert(r.guards.every(g=>g.safe));assert.equal(a.contract().value,1);
  assert(a.party.actors.every(m=>a.session.ownsActorIO(m.id,m.io)));
  assert(!a.session.audit().some(e=>e.type==='payment'));
  const passes=committed(a,'column-cross').filter(e=>e.effects.length);
  assert.equal(new Set(passes.flatMap(e=>e.changes.map(c=>c.id))).size,1008);
  assert(passes.length>250&&passes.every(e=>e.changes.length<=4&&e.at<r.until&&e.information[0].start>=r.openedAt));
  assert(a.session.totals().events<10000);
  assert(!passes.some(e=>Object.hasOwn(e,'positions')));
});

test('only the authorized broker accepts; 250 actual identities pay before opening',()=>{
  const h=harness({mealPolicy:'none',seed:924});const {a,use,offers}=h;
  assert(!offers('rogue').some(x=>x.kind==='accept-price'));
  use('cleric','hail');a.advance(7);
  assert(!offers('cleric').some(x=>x.kind==='accept-price'||x.kind==='promise-dragon'));
  use('rogue','bargain');assert.equal(a.inspect().price,250);
  use('rogue','accept-price');a.advance(a.session.now+1);
  assert.equal(a.inspect().open,false);assert.equal(a.inspect().eaten.length,0);
  const r=driveColumn(h.episode,{until:7900});h.close();
  assert.deepEqual(r.eaten,Array.from({length:250},(_,i)=>col(i+9)));
  assert.equal(r.accepted.delivered.length,750);assert.deepEqual(r.accepted.delivered,r.viaT5);
  assert(r.eaten.every(id=>a.session.position(id).at==='consumed'&&!r.viaT5.includes(id)));
  assert(committed(a,'feed').at(-1).at<r.openedAt);
  assert.equal(part(a,'main'),.75);
});

test('contested entry stops a dispatch; actual rear screen buys time but is not a safety receipt',()=>{
  const h=harness({pursuit:{track:0,at:35,until:700}}),{a,use,offers}=h;
  h.negotiate();a.advance(35);
  assert(!offers('rogue').some(x=>x.kind==='dispatch-vanguard'));
  use('rogue','screen-approach');use('rogue','dispatch-vanguard');h.postWizard();
  a.advance(a.session.now+16);use('wizard','request-guard-safety',x=>x.method==='speech');h.close();
  const r=a.inspect();assert(r.guards[0].safe&&!r.guards[1].safe);assert.equal(r.accepted.delivered.length,0);
  assert.equal(part(a,'guards'),.5);
});

test('partial primary receipt and separately walked blocked landing/alternate capacity',()=>{
  const h=harness({capacity:5,alternateCapacity:7,blockedLandings:[col(1)],doorSeconds:850}),{a}=h;
  const r=driveColumn(h.episode,{until:1250});h.close();
  assert.equal(r.accepted.delivered.length,12);assert.equal(r.viaT5.length,12);
  assert(r.refused.length>0);assert(r.crossedT5.length>12);
  assert.equal(a.session.position(col(1)).at,'alternate-reception');
  assert(committed(a,'detour-shelf').some(e=>e.changes.some(c=>c.id===col(1))));
  assert(committed(a,'request-alternate').every(e=>e.elapsed>=24&&e.changes.every(c=>e.declaration.applicants.includes(c.id))));
});

test('late openings still require a timed receipt; a closure during work leaves people behind',()=>{
  const late=harness({responseDelay:86390,deadline:87500});late.negotiate();late.a.advance(86300);
  const r=driveColumn(late.episode,{until:87050});late.close();
  assert(r.crossedT5.length>0);assert(r.firstAdmissions.length>0&&r.firstAdmissions.every(([,t])=>t>=86400));
  assert.equal(part(late.a,'main'),0);
  const early=harness({doorSeconds:420});const earlyResult=driveColumn(early.episode,{until:1400});early.close();
  assert(earlyResult.crossedT5.length>0&&earlyResult.crossedT5.length<1000);
  assert(earlyResult.position.some(p=>p.at.includes(':sill')));
  assert(committed(early.a,'column-cross').filter(e=>e.effects.length).every(e=>e.at<earlyResult.until));
});

test('same-second closure wins over a queued row, and open without suppression is not passage',()=>{
  const tie=harness({doorSeconds:433});tie.negotiate();tie.postWizard();
  tie.use('rogue','dispatch-vanguard',x=>x.track===0);tie.close();
  const [cross]=committed(tie.a,'column-cross');
  assert.equal(cross.at,tie.a.inspect().until);assert.deepEqual(cross.changes,[]);
  assert(!tie.a.inspect().guards.some(g=>g.safe));
  const hazard=harness({suppresses:false,deadline:550});hazard.negotiate();
  hazard.use('wizard','deploy-exit',x=>x.track===0);assert.equal(hazard.a.inspect().open,true);
  assert(!hazard.offers('wizard').some(h=>h.kind==='cross-crew'));hazard.close();
  assert.deepEqual(hazard.a.inspect().accepted.delivered,[]);
});

test('a departure cancels current evacuation; a return does not mint another identity',()=>{
  const h=harness({capacity:24}),{a,use}=h;
  h.negotiate();h.postWizard();use('rogue','dispatch-vanguard',x=>x.track===0);
  a.advance(a.session.now+235);use('wizard','request-guard-safety',x=>x.method==='speech');
  use('rogue','dispatch-main',x=>x.track===0);a.advance(a.session.now+320);
  use('wizard','request-entry',x=>x.method==='speech');
  const first=a.inspect();assert.equal(first.accepted.delivered.length,24);
  use('wizard','leave-reception',x=>x.method==='speech');assert.equal(a.inspect().accepted.delivered.length,23);
  use('wizard','request-entry',x=>x.method==='speech');h.close();
  assert.deepEqual(a.inspect().accepted,first.accepted);
  assert.deepEqual(a.inspect().firstAdmissions,first.firstAdmissions);
  assert.equal(part(a,'main'),.024);
});

test('legal alternative pays three actual slots for outward/return/outward; nobody free or unwitting',()=>{
  const h=harness({opens:false,alternateCapacity:30,forks:'both',unwilling:[col(1000)]}),{a,use,offers}=h;
  h.negotiate();a.advance(a.session.now+1);
  const p=a.party.actors.find(m=>m.id==='cleric');const before=p.io.snapshot().state.slots;
  for(const rank of [7,8,9]){
    if(rank!==8)use('cleric','link-for-shift');
    use('cleric','plane-shift',x=>x.rank===rank);
    if(rank!==8)use('cleric','request-circle-entry');
  }
  assert(!offers('cleric').some(x=>x.kind==='plane-shift'));h.close();
  const r=a.inspect(),casts=committed(a,'spell:Plane Shift');
  assert.deepEqual(p.io.snapshot().state.slots,before.map((n,i)=>n-Number(i>=6)));
  assert.deepEqual(casts.map(e=>[e.payment.paid,e.payment.cost.slotRank,e.changes.length]),[[true,7,9],[true,8,1],[true,9,9]]);
  assert.equal(r.viaSpells.length,16);assert.deepEqual(r.viaT5,[]);assert(!r.viaSpells.includes(col(1000)));
  assert.equal(r.spellPassengers.length,16);assert(r.firstAdmissions.every(([,t])=>t>casts[0].at));
});

test('missing return fork, blocked paid arrival, and no survey remain different outcomes',()=>{
  const one=harness({opens:false,alternateCapacity:5,forks:'outward'});one.negotiate();one.a.advance(one.a.session.now+1);
  one.use('cleric','link-for-shift');one.use('cleric','plane-shift',x=>x.rank===7);one.use('cleric','request-circle-entry');
  assert(!one.offers('cleric').some(x=>x.kind==='plane-shift'));
  assert.equal(one.a.inspect().viaSpells.length,5);assert.equal(one.a.inspect().spellPassengers.length,8);
  const blocked=harness({opens:false,alternateCapacity:10,blockedSpellArrival:true});blocked.negotiate();blocked.a.advance(blocked.a.session.now+1);
  blocked.use('wizard','link-for-shift');blocked.use('wizard','plane-shift',x=>x.route==='wish');
  assert(blocked.a.session.audit().some(e=>e.type==='failure'&&e.payment?.cost.slotRank===9&&e.payment.paid));
  assert.equal(blocked.a.inspect().spellPassengers.length,0);assert(!blocked.offers('wizard').some(x=>x.kind==='plane-shift'));
  const missing=harness({surveyed:false,deadline:60});missing.close();assert.equal(missing.a.contract().value,null);
});
