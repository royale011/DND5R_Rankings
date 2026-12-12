import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';

const edition=process.argv[2];
const load=name=>import(pathToFileURL(join(edition,name)));
const {openMemoryHearing,times,people}=await load('memory_hearing.mjs');
const {walk,has,investigatePhoenix,pursueAtDusk}=await load('memory_hearing_policy.mjs');
const pc='cleric', {proprietor,overseer,magistrate,spirit}=people;
const facts=(s,who,predicate)=>s.known(who).facts.filter(f=>f.predicate===predicate);
const receipts=s=>facts(s,magistrate,'accepted-history').map(f=>f.value);
const events=(s,id,type='completion')=>s.session.audit().filter(e=>e.adapterId===id&&e.type===type);
const clean=s=>assert.deepEqual(s.session.assessment().executionFaults,[]);
function finish(s){
  s.session.advanceTo(times.end);clean(s);
  return Object.fromEntries(s.result().parts.map(p=>[p.id,p.value]));
}
function quote(s,id,pick=()=>true){
  const d=s.view().attempts.find(d=>d.adapterId===id&&pick(d));
  assert.ok(d,`no ${id} declaration`);
  const [q]=s.session.quotes(pc,d);assert.ok(q,`no ${id} quote`);return q;
}
function ready(s,count=2){
  walk(s,'park');s.session.advanceTo(times.midnight);
  s.execute('present-mementos',d=>d.items.length===count);s.execute('hear-won-ha');
}

test('same Actor/IO; actual pursuit, moving recipient, two artifacts and fulfilled two-token pledge',()=>{
  const s=openMemoryHearing({seed:1}), session=s.session;
  const [member]=s.party.actors;
  assert.ok(session.ownsActorIO(pc,member.io));
  assert.deepEqual(receipts(s),[]);
  assert.equal(has(s,'read-shrine'),false);
  investigatePhoenix(s);
  assert.equal(facts(s,pc,'history')[0].subject,proprietor);
  assert.deepEqual(facts(s,pc,'attack-account').map(f=>f.subject),[people.noble1,people.noble2]);
  assert.equal(session.position('record2').holder,pc);
  assert.ok(pursueAtDusk(s));
  assert.equal(session.position('record1').holder,pc);
  assert.equal(session.position(pc).at,'seat');
  assert.ok(events(s,'follow-tiger').some(e=>e.changes.some(p=>p.id===pc&&p.at==='trailhead')));
  assert.equal(s.state().pursuit,'vanished');
  assert.equal(s.state().danger,'continuing','vanished tiger does not end the city threat');
  assert.deepEqual(receipts(s),[],'visiting and returning with objects is not delivery');
  const knowledge=s.known(pc).facts;
  const before=session.now;
  const rest=s.rest('long');
  assert.equal(rest.at-before,8*3600);assert.equal(rest.recoveryEvidence.method,'Actor.rest');
  assert.throws(()=>s.rest('long'),/16 hours/);
  assert.deepEqual(s.known(pc).facts,knowledge);
  assert.equal(session.position(magistrate).at,'annex');
  assert.equal(has(s,'hand-in'),false,'return to the old office is not delivery');
  walk(s,'annex');
  for(const item of ['record1','record2']){
    s.execute('hand-in',d=>d.item===item);assert.equal(session.position(item).holder,magistrate);
    s.execute('borrow-back',d=>d.item===item);assert.equal(session.position(item).holder,pc);
  }
  assert.deepEqual(receipts(s).map(r=>r.origin),['tiger','phoenix']);
  ready(s);
  assert.equal(s.state().fog,false);assert.equal(s.state().danger,'continuing');
  assert.ok(events(s,'present-mementos').at(-1).effects.some(e=>e.value==='gargoyles-vanished'));
  s.execute('seek-peace',d=>d.method==='Persuasion');
  const [check]=events(s,'seek-peace').at(-1).information;
  assert.equal(check.dc,16);assert.equal(check.faces.length,2);assert.ok(check.success);
  s.execute('make-promise');assert.equal(s.state().response,'awaits-public-truth');
  assert.ok(!events(s,'make-promise')[0].effects.some(e=>['accepted-correction','corrected'].includes(e.value)));
  s.execute('public-correction');
  assert.equal(session.position(spirit).at,'unseen');
  for(const id of ['Tiger delegates','Phoenix delegates','Haetae delegates']){
    const [received]=facts(s,id,'public-correction');
    assert.match(received.value.suppression,/Young-Gi.*Queen Young-Soo/);
    assert.match(received.value.works,/laborers and artisans/);
  }
  assert.deepEqual(finish(s),{witnesses:1,correction:true});
  assert.equal(s.result().value,1);
});

test('fog masks only selected in-fog memories; actual paper, prior knowledge and paid remedy survive phases',()=>{
  const s=openMemoryHearing({level:9,seed:3}), [m]=s.party.actors;
  // Leave the first day's Phoenix historical interview unfinished.
  walk(s,'tea','baduk');s.execute('wait-for-baduk');s.execute('ask-nobles');walk(s,'tea');
  assert.equal(has(s,'borrow-cup'),false,'the nobles do not authenticate or lend the cup');
  s.session.advanceTo(times.dusk);
  const [sighting]=facts(s,proprietor,'at-tea-in-fog');assert.ok(sighting);
  const antique=facts(s,proprietor,'regular-patron');assert.equal(antique.length,1);
  s.execute('ask-about-fog',d=>d.target===proprietor);
  s.execute('write-record',d=>d.item==='folio-a'&&d.origin==='fog-account');
  s.execute('copy-record',d=>d.item==='folio-copy'&&d.original==='folio-a');
  const saved=s.records();
  s.session.advanceTo(times.fade);
  assert.deepEqual(facts(s,proprietor,'at-tea-in-fog'),[]);
  assert.deepEqual(facts(s,proprietor,'regular-patron'),antique);
  assert.equal(facts(s,magistrate,'night-fog').length,1);
  assert.equal(facts(s,pc,'night-fog').length,1);
  const answers=facts(s,pc,'fog-account');
  s.execute('ask-about-fog',d=>d.target===proprietor);
  assert.match(events(s,'ask-about-fog','failure').at(-1).reason,/no retained firsthand/);
  assert.deepEqual(facts(s,pc,'fog-account'),answers);
  s.execute('read-record',d=>d.item==='folio-copy');
  assert.deepEqual(facts(s,pc,'durable-copy')[0].value,saved['folio-copy']);
  assert.deepEqual(s.records(),saved);
  s.execute('ask-proprietor');s.execute('borrow-cup'); // true old knowledge, no cure required
  assert.equal(facts(s,pc,'history')[0].subject,proprietor);
  const slot=m.actor.slots[4];
  s.cast('Greater Restoration',proprietor,'slot');
  assert.equal(m.actor.slots[4],slot-1);assert.equal(s.dust(),0);
  assert.deepEqual(facts(s,proprietor,'at-tea-in-fog'),[sighting]);
  assert.equal(receipts(s).length,0,'a spell restores a witness, not a report');
  s.execute('ask-about-fog',d=>d.target===proprietor);
  assert.equal(facts(s,pc,'fog-account').length,answers.length+1);
  walk(s,'seat');s.session.advanceTo(times.dawn);walk(s,'annex');
  s.execute('hand-in',d=>d.item==='folio-copy');
  assert.match(events(s,'hand-in','failure').at(-1).reason,/not an independent historical source/);
  s.execute('report-history',d=>d.origin==='phoenix');
  assert.deepEqual(receipts(s).map(r=>r.origin),['phoenix']);
  assert.deepEqual(finish(s),{witnesses:.5,correction:false});
});

test('duplicate paperwork about one district and copied rumor cannot manufacture a second source',()=>{
  const s=openMemoryHearing({seed:1});
  investigatePhoenix(s);
  s.execute('write-record',d=>d.item==='folio-a'&&d.origin==='phoenix');
  s.execute('copy-record',d=>d.item==='folio-copy'&&d.original==='folio-a');
  walk(s,'worksite');s.execute('ask-overseer');
  assert.equal(facts(s,pc,'rumor')[0].subject,overseer);
  assert.equal(has(s,'follow-tiger'),false,'rumor cannot place a tiger on the path');
  s.execute('write-record',d=>d.item==='folio-b'&&d.origin==='rumor');walk(s,'seat');
  for(const item of ['folio-a','folio-copy','folio-b'])s.execute('hand-in',d=>d.item===item);
  assert.equal(s.session.position('folio-b').holder,pc);
  assert.equal(s.records()['folio-copy'].source.id,s.records()['folio-a'].source.id);
  assert.deepEqual(receipts(s).map(x=>x.origin),['phoenix','phoenix']);
  assert.deepEqual(finish(s),{witnesses:.5,correction:false});
});

test('ordinary speech must finish with the right listener; out-of-scope artifact stays with the bearer',()=>{
  const s=openMemoryHearing({moveRecipientAt:60000,receiving:['tiger']});
  investigatePhoenix(s);
  s.session.advanceTo(59994);
  const q=quote(s,'report-history',d=>d.origin==='phoenix');
  s.session.start(q);assert.deepEqual(receipts(s),[],'the declaration sent nothing');
  s.session.advanceTo(60000); // world movement wins the tie
  assert.match(events(s,'report-history','failure')[0].reason,/listener moved/);
  walk(s,'annex');s.execute('hand-in',d=>d.item==='record2');
  assert.match(events(s,'hand-in','failure')[0].reason,/does not accept/);
  assert.equal(s.session.position('record2').holder,pc);
  assert.deepEqual(receipts(s),[]);
  assert.deepEqual(finish(s),{witnesses:0,correction:false});
});

test('legal Sending is a paid remote receipt; no materials or no recipient assent cannot fake one',()=>{
  for(const receiving of [['tiger','phoenix'],['tiger']]){
    const s=openMemoryHearing({level:6,receiving}), [m]=s.party.actors;
    investigatePhoenix(s);
    assert.equal(has(s,'send-history'),false,'Sending is not initially prepared');
    const actual=s.rest('long',m.access().ordinaryPrepared.map(n=>n==='Command'?'Sending':n));
    assert.equal(actual.recoveryEvidence.method,'Actor.rest');
    s.session.advanceTo(times.dawn);walk(s,'tea');
    assert.notEqual(s.session.position(pc).at,s.session.position(magistrate).at);
    const q=quote(s,'send-history',d=>d.origin==='phoenix'&&d.route==='slot'&&d.rank===3);
    assert.equal(q.cost.slotRank,3);
    const balance=m.actor.slots[2];
    s.session.start(q);assert.deepEqual(receipts(s),[]);
    s.session.advanceTo(q.at+q.duration);
    assert.equal(m.actor.slots[2],balance-1);
    assert.equal(events(s,'send-history','payment').length,1);
    assert.equal(receipts(s).length,Number(receiving.includes('phoenix')));
    assert.deepEqual(finish(s),{witnesses:receiving.includes('phoenix')?.5:0,correction:false});
  }
  const dry=openMemoryHearing({copperWire:false}), [m]=dry.party.actors;
  investigatePhoenix(dry);dry.rest('long',m.access().ordinaryPrepared.map(n=>n==='Command'?'Sending':n));
  assert.equal(has(dry,'send-history'),false);
});

test('late pursuit, second recovery district, interrupted publication and failed check do not complete the job',()=>{
  const late=openMemoryHearing();walk(late,'worksite');late.session.advanceTo(times.fade-6);
  const q=quote(late,'follow-tiger');late.session.start(q);late.session.advanceTo(q.at+q.duration);
  assert.equal(late.session.position(pc).at,'worksite');
  assert.match(events(late,'follow-tiger','failure')[0].reason,/vanished/);
  walk(late,'seat','worksite','seat');assert.equal(has(late,'walk',d=>d.to==='tea'),false);
  assert.deepEqual(finish(late),{witnesses:0,correction:false});
  for(const seed of [1,2]){
    const s=openMemoryHearing({seed});investigatePhoenix(s);pursueAtDusk(s);ready(s);
    s.execute('seek-peace',d=>d.method==='Persuasion');
    if(seed===2){
      assert.equal(s.state().response,'hostile');assert.equal(s.state().danger,'continuing');
      assert.equal(has(s,'public-correction'),false);
      assert.deepEqual(finish(s),{witnesses:0,correction:null});
    }else{
      s.execute('make-promise');assert.equal(s.state().danger,'continuing');
      s.session.advanceTo(times.end-60);
      const publicQuote=quote(s,'public-correction');s.session.start(publicQuote);
      assert.deepEqual(finish(s),{witnesses:0,correction:false});
      assert.equal(events(s,'public-correction','interruption').length,1);
      assert.equal(s.state().danger,'continuing','unfulfilled promise does not end the threat');
      assert.deepEqual(facts(s,'Tiger delegates','public-correction'),[]);
    }
  }
});
