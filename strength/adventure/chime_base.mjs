// Only the scene owns the player and referee snapshots. The strategy is unmodified.
import {expedition} from './dismantle_policy.mjs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
export function summarize(q,result) {
  const {scene,report:r}=result,log=scene.audit();
  const ch=r.notes.find(z=>z.kind==='chime-resolution');
  const pays=log.filter(e=>e.type==='payment'&&e.accepted);
  const entered=log.some(e=>e.adapterId==='r2-ruby'&&e.type==='completion');
  const beat=log.find(e=>e.adapterId==='chime'&&e.type==='completion');
  const get=kind=>r.notes.filter(n=>n.kind===kind);
  const prior=r.notes.slice(0,ch?r.notes.indexOf(ch):r.notes.length);
  const pay=pays.map(e=>[e.actorId,e.at,e.adapterId,e.payment.cost.slotRank??0,e.payment.cost.spell??'',e.payment.cost.uses??0]);
  assert.equal(pays.filter(e=>e.adapterId==='chime').length,Number(!!ch));
  assert.ok(scene.ownsOriginalIO()&&!r.rankEligible);
  assert.deepEqual(r.contract.executionFaults,[]);
  assert.equal(!!beat,!!ch);
  if(beat){
    assert.ok(beat.before.Vecna.state.hp>0 && beat.channel==='main' && beat.payment.paid);
    assert.equal(beat.actorId,r.chime.holder);
    assert.equal(r.chime.uses,0);
    assert.equal(beat.before.Vecna.state.hp,ch.hp);
    assert.equal(beat.before.Vecna.state.legendary,ch.before);
  }
  if(r.won)assert.ok(r.contract.value===1&&r.positions.Vecna.at==='Oerth');
  const team=Object.values(r.party);
  return {q,entered,at:r.at,won:r.won,stop:r.stopped,alive:r.vecna.hp,remaining:r.vecna.legendary,
    ch:ch??null,uses:r.chime.uses,rod:r.rod.charges,done:r.contract.value,
    occupants:team.map(x=>[x.hp,x.dead,x.slots]),counter:get('dread-counterspell').length,
    hits:get('rod-attack').filter(z=>z.hit).length,pay,prior:hash(prior),
    witness:hash([r.notes,pay,r.party,r.vecna]),rankEligible:false};
}
if(!process.argv[1].endsWith('chime_target.mjs')){
  for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(summarize(q,expedition(q))));
}
