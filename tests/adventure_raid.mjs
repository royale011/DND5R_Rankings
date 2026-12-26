import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const {openRaid,playRaid}=await import(pathToFileURL(process.argv[2]+'/raid.mjs'));
const {choose}=await import(pathToFileURL(process.argv[2]+'/raid_policy.mjs'));
const times=(s,id,type='completion')=>s.audit().filter(e=>e.type===type&&e.adapterId===id).map(e=>e.at);
function check(t){assert.deepEqual(t.session.assessment().executionFaults,[]);assert.equal(t.result().coverage.rankEligible,false);}
{
  const t=openRaid({seed:1}),actors=t.party.actors.map(m=>m.actor),before=actors.map(a=>[a.hp,[...a.slots]]);
  assert.ok(actors.every(a=>a.p.level===1&&a.p.cls==='Rogue'));assert.equal(t.result().assessment.value,null);
  const r=playRaid(t);check(t);assert.equal(r.assessment.status,'verified');assert.equal(r.assessment.value,1);
  assert.deepEqual(r.arrivals.map(x=>[x.id,x.at]),[['batch1',33],['batch2',39]]);
  assert.deepEqual(times(t.session,'front-breach','world'),[24,40]); // first check actually deferred the ram
  assert.deepEqual(times(t.session,'report'),[34]);
  assert.ok(t.session.audit().some(e=>e.type==='world'&&e.adapterId==='batch-dash'&&e.effects.some(f=>f.subject==='batch2'&&f.value==='Dash')));
  for(const [i,m] of t.party.actors.entries()){
    assert.equal(m.actor,actors[i]);assert.equal(t.day.party[i],actors[i]);assert.deepEqual([m.actor.hp,[...m.actor.slots]],before[i]);
  }
  assert.equal(t.party.clock(),180);assert.ok(Math.abs(t.day.hours*3600-180)<1e-8);
}
// A distinct slow second batch keeps moving after front breach. No copied
// arrival or blanket all-rescues-before-breach scoring veto.
{
  const t=openRaid({seed:1,batchSpeeds:[30,15]});const r=playRaid(t);check(t);
  assert.deepEqual(r.arrivals.map(x=>[x.id,x.at]),[['batch1',33],['batch2',48]]);
  assert.equal(r.state.breached,true);assert.equal(r.assessment.value,1);
}
// The word must arrive while the garrison is available. World wins ties.
for(const leaves of [33,34,35]){
  const t=openRaid({seed:1,garrisonLeavesAt:leaves});const r=playRaid(t);check(t);
  assert.equal(r.assessment.value,leaves<=34?.9:1);
  assert.deepEqual(r.assessment.parts.map(p=>p.weight),[[90,1],[10,1]]);
  assert.equal(r.state.reported,leaves>34);
}
// Changed unobserved orders/crew disposition do not preselect actions.
{
  const a=openRaid({seed:1}),b=openRaid({seed:1,garrisonLeavesAt:34,rearCredulous:false});
  for(const id of a.player.ids){const va=a.player.view(id),vb=b.player.view(id);assert.deepEqual(va,vb);assert.deepEqual(choose(va),choose(vb));}
  assert.equal(a.player.view(a.player.ids[3]).attempts.some(d=>d.adapterId==='report'),false);
  const r=playRaid(b);check(b);assert.equal(r.assessment.value,null);assert.match(r.gap.reason,/villagers/);
}
// A failed actual bluff reaches the missing front-combat continuation. It
// must not become a score of zero or an inferred rescue of the second batch.
{
  const t=openRaid({seed:2});const r=playRaid(t);check(t);assert.equal(r.at,24);assert.equal(r.assessment.value,null);
  assert.deepEqual(r.checks.map(c=>c.success),[true,false]);assert.deepEqual(r.arrivals,[]);
}
// Real contact with the un-diverted source rear force starts native turns;
// no reset or synthetic guard victory can unlock the rescue.
{
  const t=openRaid({seed:1}),p=t.player,actors=t.party.actors.map(m=>m.actor),hp=actors.map(a=>a.hp);
  for(const id of p.ids){const d=p.view(id).attempts.find(a=>a.adapterId==='walk'&&a.to==='rear');assert.ok(d);p.start(id,d);}
  p.wait(60);check(t);const r=t.result();assert.equal(r.assessment.value,null);
  assert.ok(t.session.audit().some(e=>e.type==='native-step'));assert.ok(actors.some((a,i)=>a.hp<hp[i]));
  assert.ok(t.party.actors.every((m,i)=>m.actor===actors[i]));assert.deepEqual(r.arrivals,[]);
}
console.log('1D source Rogue1 route: actual batches at 33/39 s (slow second 48 s); report at 34 s; incomplete combat remains unscorable.');
