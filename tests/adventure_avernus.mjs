import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const load = name => import(pathToFileURL(resolve(process.argv[2],'adventure',name)));
const {openAvernus} = await load('avernus.mjs');
const {chooseAvernus, driveAvernus} = await load('avernus_policy.mjs');
const {Actor} = await load('native.mjs');
const events = (s,id) => s.audit().filter(e => e.type==='completion' && e.adapterId===id);
const quote = (s,id,fields={},who='Bard') => s.seat(who).quote({adapterId:id,...fields});
const denied = (s,id,params,who) => assert.throws(()=>quote(s,id,params,who),/not a current local action|unsupported adapter/);
const owner = (s,id) => s.position(id).holder;
const step = (s,id,params={},who='Bard') => {
  const start=s.now(), q=quote(s,id,params,who);
  const {actionId,endsAt}=s.seat(who).start(q);
  assert.equal(endsAt-start,q.duration);
  s.advance(endsAt);
  const e=s.audit().find(e=>e.type==='completion' && e.actionId===actionId);
  assert(e,JSON.stringify(s.audit().find(e=>e.type==='failure' && e.actionId===actionId)));
  assert.equal(e.elapsed,q.duration);
  return e;
};
const finish = s => {
  s.close(); const {objectives,rests,rankEligible}=s.report();
  assert.deepEqual(objectives.executionFaults,[]);
  assert.deepEqual(objectives.parts.map(p=>[p.id,p.weight]),[['fragment',[70,1]],['unicorn',[30,1]]]);
  assert.deepEqual(rests,[]);
  assert.equal(rankEligible,false);
  return objectives;
};
const drive = (s,prefs) => driveAvernus(s.seat('Bard'),s.advance,prefs);
const check = e => e.information.find(i=>i.faces);

// Actual source actor, terms, timing, rare-item expenditure, escort and fragment.
{
  const s=openAvernus({seed:1}), bard=s.seat('Bard'), rogue=s.seat('Rogue');
  assert(s.party.actors.every(a=>a.actor instanceof Actor && s.ownsIO(a.id,a.io)));
  assert.equal(s.position('fragment7').at,'Avernus');
  assert.equal(owner(s,'fragment7'),null);
  assert.equal(owner(s,'unicorn'),'Nykaia');
  assert(!bard.view().observation.facts.some(f=>f.subject==='Sterling’s terms'));
  denied(s,'take-fragment'); denied(s,'escort-through-portal');
  denied(s,'persuade-erinyes',{offer:'trade-ring'});
  denied(s,'short-rest'); denied(s,'enter-arena');
  const q=quote(s,'ask-about-sterling');
  assert.throws(()=>rogue.start(q),/ticket/);
  assert.throws(()=>bard.start({...q}),/ticket/);
  const asking=bard.start(q);
  assert.throws(()=>bard.start(quote(s,'ride-Venatrix')),/occupied/);
  s.advance(asking.endsAt-1);
  denied(s,'persuade-erinyes',{offer:'trade-ring'});
  s.advance(asking.endsAt);
  assert(rogue.view().observation.facts.some(f=>f.subject==='Sterling’s terms'));
  denied(s,'persuade-erinyes',{offer:'trade-ring'},'Rogue');
  denied(s,'persuade-erinyes',{offer:'fragment7'});
  denied(s,'persuade-erinyes',{offer:'trade-ring',success:true});
  const e=step(s,'persuade-erinyes',{offer:'trade-ring'}), r=check(e);
  assert.deepEqual(r.faces,[3,14]);
  assert.equal(r.ability,5); assert.equal(r.skillBonus,12);
  assert.equal(r.total,31); assert.equal(r.dc,30);
  assert.equal(e.channel,'main'); assert.equal(e.elapsed,6);
  assert.deepEqual(e.changes.map(c=>[c.id,c.oldHolder,c.holder]).sort(),[
    ['trade-ring','Bard','Nykaia'],['unicorn','Nykaia','Bard']]);
  denied(s,'ride-Venatrix'); denied(s,'escort-through-portal');
  assert.equal(s.position('unicorn').at,'palanquin-site');
  assert.equal(s.report().objectives.value,null); // Horizon still open.
  assert.equal(step(s,'escort-to-cliff').elapsed,1800);
  assert.equal(s.position('unicorn').at,'cliff-doorway');
  denied(s,'escort-through-portal',{},'Rogue');
  assert(step(s,'escort-through-portal').changes.some(c=>
    c.id==='unicorn' && c.from==='cliff-doorway' && c.at==='Sigil' && c.holder==='Sigil reception'));
  assert.equal(events(s,'take-fragment').length,0);
  drive(s);
  assert(events(s,'take-fragment')[0].changes.some(c=>
    c.id==='fragment7' && c.oldHolder===null && c.holder==='Bard' && c.at==='Avernus'));
  assert.equal(s.position('fragment7').at,'Sigil');
  assert.equal(events(s,'ride-Venatrix')[0].elapsed,1800);
  assert(events(s,'petition-Tiamat')[0].information[0].said.includes('unmake'));
  assert.equal(events(s,'trade-with-Kaylan')[0].changes.filter(c=>c.holder==='Kaylan').length,3);
  assert.equal(owner(s,'soul-coin:4'),'Bard');
  assert.equal(owner(s,'Kaylan:1500-talons'),'Bard');
  assert.equal(owner(s,'trade-ring'),'Nykaia');
  denied(s,'assemble-rod');
  assert.equal(finish(s).value,1);
}

// Even reaching the cliff is not delivery. Deadline beats a tied crossing.
{
  const s=openAvernus({seed:1});
  step(s,'ask-about-sterling'); step(s,'persuade-erinyes',{offer:'trade-ring'}); step(s,'escort-to-cliff');
  const q=quote(s,'escort-through-portal');
  s.advance(s.report().deadline-q.duration);
  s.seat('Bard').start(quote(s,'escort-through-portal'));
  assert.equal(finish(s).value,0);
  assert.equal(s.position('unicorn').at,'cliff-doorway');
  assert.equal(owner(s,'unicorn'),'Bard');
}

// No retroactive selection or free reroll. The same story can finish at 70%.
for (const [opts,offer,dice,expected] of [
  [{seed:1,offers:'goggles'},'none',[3],20],
  [{seed:7},'trade-ring',[12,9],29]
]) {
  const s=openAvernus(opts);
  step(s,'ask-about-sterling');
  if (opts.offers) {
    denied(s,'persuade-erinyes',{offer:'trade-ring'});
    assert.equal(check(step(s,'persuade-erinyes',{offer:'trade-goggles'})),undefined);
    assert.equal(owner(s,'trade-goggles'),'Bard');
  }
  const c=check(step(s,'persuade-erinyes',{offer}));
  assert.deepEqual(c.faces,dice); assert.equal(c.total,expected);
  assert.equal(owner(s,'unicorn'),'Nykaia');
  if (offer==='trade-ring') assert.equal(owner(s,'trade-ring'),'Bard');
  denied(s,'persuade-erinyes',{offer:'none'});
  denied(s,'persuade-erinyes',{offer:'trade-ring'},'Rogue');
  denied(s,'escort-to-cliff');
  drive(s);
  assert.equal(finish(s).value,0.7);
}
{
  const s=openAvernus({soulCoins:0,seed:1});
  drive(s,{pitMaster:'Rezran'});
  denied(s,'exchange-four-coins'); denied(s,'take-marked-lift');
  assert.equal(finish(s).value,0.3);
}

// Payment to the desk and possession in the Den are separate. Permission
// from Tiamat still leaves the only fragment at N5 until it is picked up.
for (const appeal of ['explain-Vecna','demand-fragment']) {
  const s=openAvernus({seed:2});
  step(s,'ride-Venatrix'); denied(s,'exchange-four-coins');
  step(s,'ask-pit-masters');
  step(s,'visit-Rezran'); denied(s,'show-Rezran-talons'); step(s,'leave-den');
  const paid=step(s,'exchange-four-coins');
  assert.equal(paid.changes.filter(c=>c.holder==='Exchange desk').length,4);
  assert.equal(owner(s,'desk:1200-talons'),'Bard');
  assert.equal(s.seat('Bard').view().observation.visible.talons,1200);
  assert(s.seat('Bard').view().observation.visible.talonCurse);
  denied(s,'take-marked-lift'); denied(s,'exchange-four-coins');
  step(s,'visit-Rezran'); step(s,'show-Rezran-talons'); step(s,'leave-den'); step(s,'take-marked-lift');
  step(s,'request-audience'); assert.equal(owner(s,'N4-key'),'Bard');
  step(s,'use-guard-key'); denied(s,'enter-ruby-sanctum');
  step(s,'search-office'); step(s,'enter-ruby-sanctum'); denied(s,'take-fragment');
  const reply=step(s,'petition-Tiamat',{appeal}); assert.equal(owner(s,'fragment7'),null);
  assert.equal(reply.effects[0].value,appeal==='explain-Vecna'?'permitted':'refused');
  if (appeal==='demand-fragment') denied(s,'take-fragment');
  assert.equal(finish(s).value,0);
}
{
  const s=openAvernus({seed:2}); drive(s,{pitMaster:'Rezran'});
  assert.equal(events(s,'trade-with-Kaylan').length,0);
  assert.equal(events(s,'show-Rezran-talons').length,1);
  assert.equal(finish(s).value,1);
}

// The hidden ruling changes no pre-response observations or choices.
{
  const scenes=[openAvernus({seed:1}),openAvernus({seed:1,hearing:'printed-trigger'})];
  for (let i=0;i<30;i++) {
    const views=scenes.map(s=>s.seat('Bard').view());
    assert.deepEqual(views[0],views[1]);
    const {adapterId,...fields}=chooseAvernus(views[0]);
    for (const s of scenes) step(s,adapterId,fields);
    if (adapterId==='request-audience') break;
  }
  const [early,strict]=scenes;
  assert.equal(owner(early,'N4-key'),'Bard');
  assert.equal(owner(strict,'N4-key'),'N4 key guard');
  denied(strict,'use-guard-key');
  assert.equal(chooseAvernus(strict.seat('Bard').view()),undefined);
  const result=finish(strict);
  assert.equal(result.value,null);
  assert.match(result.parts[0].reasons.join(),/combat trigger/);
  assert.equal(result.parts[1].value,true);
}

// Bypass is four genuine navigation successes, not four arbitrary waits.
{
  const s=openAvernus({entry:'cliff',seed:1});
  denied(s,'ask-about-sterling'); denied(s,'return-to-raid');
  step(s,'descend',{},'Rogue'); step(s,'bypass-crew',{},'Rogue');
  const before=s.now();
  for(let i=0;i<5;i++) step(s,'navigate-hour',{},'Rogue');
  assert.equal(s.now()-before,18000);
  const checks=events(s,'navigate-hour').map(check);
  assert.deepEqual(checks.map(c=>c.success),[false,true,true,true,true]);
  const [first]=checks;
  assert.deepEqual(first.faces,[3]); assert.equal(first.floor,10); assert.equal(first.total,18);
  assert.equal(first.skillBonus,6); assert.equal(first.proficiencyBonus,6);
  assert.equal(s.position('Rogue').at,'Red Belvedere');
  assert.equal(s.position('Bard').at,'cliff-doorway');
  assert.equal(owner(s,'unicorn'),'Goristro’s palanquin');
  assert.equal(finish(s).value,0);
}
console.log('Avernus: native custody, timed transport, source-specific checks, two access routes and sealed negatives verified');
