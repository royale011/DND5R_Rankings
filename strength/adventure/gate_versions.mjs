// Re-run the first approach only, without preselecting successful attempts.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [base, raw] = process.argv.slice(2);
const load = name => import(pathToFileURL(resolve(base, 'adventure', name + '.mjs')));
const {openMountain, playMountain, ids} = await load('mountain');
const {attach} = await load('formation');
const digest = v => createHash('sha256').update(JSON.stringify(v)).digest('hex');

for (const {seed,pace,arm,version} of JSON.parse(raw)) {
  const h = openMountain({
    seed, pace, policy: 'prior', variant: 'book', returnFixture: 'expedition', trail: {plan: 'outfitted'},
  });
  const before = h.burden();
  const order = attach(h.day,seed,'1E','post');
  const r = playMountain(h,{until:510});
  const log = h.referee.registry.history;
  const boundary = log.findIndex(e=>e.action==='evidence-stop');
  const cut = log[boundary];
  const history = boundary<0 ? log : log.slice(0,boundary);
  assert.deepEqual(r.coverage.executionFaults,[]);
  assert.equal(r.score,null);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(h.party.actors[1].actor.p.cls,arm === 'reference' ? 'Ref' : 'Cleric');
  const moves = history.filter(t=>t.action==='movement');
  const went = new Set();
  for (const e of moves) {
    assert.ok(e.cost<=e.budget+1e-8 && e.cost+1e-8>=e.feet);
    if(e.feet>0 && e.to>=92.5 && e.to<=100) for(const name of [e.id,...e.passengers]) went.add(name);
  }
  assert.ok([...went].every(id=>ids.includes(id)));
  const attacks=history.filter(t=>t.weapon && Number.isInteger(t.raw));
  const gear=name=>attacks.filter(t=>t.weapon===name);
  const modern=!version.startsWith('MM');
  const gate=attacks.filter(t=>['rope-cutter','east-runner'].includes(t.actorId));
  const captain=attacks.filter(t=>t.actorId==='Yarrack');
  const cross=gear('Heavy Crossbow');
  const bows=gear('Longbow');
  const pack=attacks.filter(t=>t.nearby);
  assert.ok(gear('Javelin').every(t=>t.range<=120+1e-8));
  assert.ok(bows.every(t=>t.modifier===3 && t.actorId.startsWith('archer-')));
  assert.ok(gate.every(t=>t.weapon!=='Heavy Crossbow'));
  if (version.startsWith('XMM')||version==='night') {
    assert.ok(!captain.some(t=>t.weapon==='Javelin'));
    assert.ok(cross.every(t=>t.modifier===3 && t.range<=400));
  } else assert.equal(cross.length,0);
  if (!modern) assert.equal(pack.length,0);
  const opened=went.size===4;
  const out=r.objectives.withdrawal.met===true;
  const current=cut?.health??r.actors;
  const dead=current.filter(a=>a.dead).length;
  const alive=current.filter(a=>a.hp>0 && !a.dead).length;
  if(out) assert.ok(opened&&!dead&&r.actors.every(a=>a.hp||a.stable));
  const paid=h.session.audit().filter(t=>(!cut||t.at<cut.at)&&t.type==='native-step'&&t.payments?.length)
    .flatMap(t=>t.payments).filter(t=>['Cure Wounds','Healing Word'].includes(t.spell));
  if(arm==='reference')assert.equal(paid.length,0);
  const count=name=>history.filter(t=>t.action===name).length;
  const side=order.ledger[0];
  assert.equal(side.rolls.length,18);
  const result={
    seed,pace,arm,version,initiative:digest([side.draws,side.rolls.map(t=>t.slice(0,5))]),
    before:digest(before),
    enteredBy:ids.map(id=>Number(went.has(id))).join(''),deadBy:current.map(a=>Number(!!a.dead)).join(''),
    entrants:went.size,opened:+opened,withdrawn:+out,dead,alive,spell:paid.length,
    warning:count('east-warning-received'),arrivals:count('reinforcement-arrived'),
    bow:bows.length,bolts:cross.length,javelin:gear('Javelin').length,
    oldYarrack:captain.filter(t=>t.weapon==='Javelin').length,pack:pack.length,
    fallen:attacks.filter(t=>t.targetUnconscious).length,hits:attacks.filter(t=>t.hit).length,damage:attacks.reduce((n,t)=>n+t.raw,0),
    deadBeforeEntry:current.filter((a,i)=>a.dead&&!went.has(ids[i])).length,
    upper:out||!dead?2:+current.every((a,i)=>!a.dead||went.has(ids[i])),lower:+out + +opened,
    maxPoint:Math.max(0,...moves.map(e=>e.to)),
    material:r.coverage.material.length,issue:cut?.reason??'',rawDead:r.actors.filter(a=>a.dead).length,withdrawnAt:r.finishedAt,
    end:cut?'unresolved':r.runState, at:cut?.at??r.at,
    trace:digest([history,current.map(a=>[a.hp,a.dead,a.stable])]),
    rankEligible:false,
  };
  console.log(JSON.stringify(result));
}
