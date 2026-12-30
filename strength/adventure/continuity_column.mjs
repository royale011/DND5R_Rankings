// Scoped transfer from the reactivation order. 20 ft/round for the chosen
// formation is a project pace, not a distance measured between map insets.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {openColumn} from './evacuation_column.mjs';
import {driveColumn} from './evacuation_column_policy.mjs';

function replay(q) {
  const {term,spokesperson,feet,seed}=q;
  const e=openColumn({seed,authorizer:spokesperson,mealPolicy:term==='bargain'?'none':'dragon'});
  const a=e.authority;
  const members=a.party.actors;
  const copy=()=>Object.fromEntries(members.map(({id,actor:b})=>[id,
    [b.hp,b.p.hp,b.hd,b.slots.slice(),b.di,!!b.used.has('recovery'),id==='warlock'?members.find(m=>m.id===id).magicalCunning.view().usage:null]]));
  const start=copy();
  const entries=a.session.audit().filter(r=>r.adapterId==='order'&&r.type==='world');
  assert.equal(entries.length,1);
  const order=entries[0].at;
  const t=order+Math.ceil(feet/20)*6;
  assert.ok(t<86400);
  // No player action on the bridge until the survey party, X01 and the
  // full column have arrived. No new camp or slot on the way.
  a.advance(t);
  assert.deepEqual(copy(),start);
  driveColumn(e,{terms:term,until:t+9600});
  a.advance(a.session.verificationHeader().deadline.at);
  const r=a.inspect(),history=a.session.audit();
  const terms=history.filter(v=>v.type==='completion'&&['hail','bargain','accept-price','promise-dragon'].includes(v.adapterId));
  assert.ok(terms.length>=2 && terms.every(x=>x.at>t&&x.actorId===spokesperson));
  const price=terms.find(x=>x.adapterId==='bargain')?.information[0];
  const admissions=r.firstAdmissions;
  assert.ok(!history.some(v=>v.type==='payment'));
  assert.ok(members.every(m=>a.session.ownsActorIO(m.id,m.io)));
  assert.deepEqual(copy(),start);
  const ids=r.guards.flatMap(g=>g.members.map(m=>m.id));
  const paid=r.eaten.length;
  const guards=r.guards.filter(g=>g.safe).length;
  const delivered=r.accepted.delivered.length;
  assert.ok(ids.length===8 && new Set([...ids,...r.eaten,...r.accepted.delivered]).size===1008 && r.closed);
  assert.ok(admissions.every(([,at])=>at>r.openedAt && at<order+86400));
  const score=a.contract().value;
  assert.ok(Math.abs(score-(guards*0.275+0.45*delivered/1000))<1e-8);
  return {q,order,t,price,paid,delivered,guards,debt:!!r.debt?.outstanding,score,start,
    end:Math.max(...admissions.map(x=>x[1])),spellPassengers:r.spellPassengers.length,
    opened:r.openedAt,rolls:terms.map(x=>[x.adapterId,x.at]),
    receipt:createHash('sha256').update(JSON.stringify([r.firstAdmissions,r.guards,r.eaten])).digest('hex'),
    rankEligible:false};
}
for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(replay(q)));
