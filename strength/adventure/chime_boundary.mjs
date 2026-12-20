// At the same timestamp the ordinary scheduler can already have started
// the following turn after a resistance. Compare the transaction, not the
// outer report, and preserve the next actor's real consequences separately.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const [strict,chapter,requests]=process.argv.slice(2);
const get=async path=>(await import(pathToFileURL(join(path,'adventure','dismantle_policy.mjs')))).expedition;
const methods=[await get(strict),await get(chapter)];
const party=['Wizard','Bard','Paladin','Rogue'];
const group=h=>party.map(id=>[h[id].state.hp,!!h[id].state.dead,h[id].state.slots]);
for(const {i,q} of JSON.parse(requests)){
  const pair=methods.map(method=>{
    const {scene,report:r}=method(q);
    const log=scene.audit();
    const index=log.findIndex(e=>e.adapterId==='chime'&&e.type==='completion');
    assert.ok(index>=0);
    const a=log[index];
    const state=Object.fromEntries(Object.entries(a.before).map(([k,v])=>[k,v.state]));
    const action=log.slice(0,index).map(e=>[e.type,e.at,e.actorId,e.adapterId,e.changes,e.channel]);
    const n=r.notes.findIndex(x=>x.kind==='chime-resolution');
    assert.ok(n>=0&&a.payment.paid&&a.at===r.at);
    const result=r.notes[n];
    assert.ok(result.automaticFailure && result.before>0);
    assert.deepEqual(group(a.after),group(a.before));
    const suffix=log.slice(index+1).filter(e=>e.adapterId==='turn'&&e.type==='world');
    return {win:r.won,at:a.at,tx:hash([state,action,a.channel,a.actorId,a.at,a.before.Vecna.state.hp]),
      actors:group(a.before),prior:hash(r.notes.slice(0,n)),next:suffix.map(x=>x.at),
      end:party.map(id=>[r.party[id].hp,!!r.party[id].dead,r.party[id].slots]),
      tail:r.notes.slice(n+1).map(x=>[x.at,x.kind,x.id??x.target??''])};
  });
  const [a,b]=pair;
  assert.ok(!a.win && b.win && a.at===b.at);
  assert.deepEqual(a.actors,b.actors);
  assert.equal(a.prior,b.prior);
  assert.equal(a.tx,b.tx);
  assert.deepEqual(b.actors,b.end);
  assert.ok(!b.next.length && a.next.length<=1 && a.next.every(at=>at===a.at));
  console.log(JSON.stringify({i,prior:a.prior,tx:a.tx,at:a.at,next:a.next,tail:a.tail,
    players:hash(b.actors),later:hash(a.end),changed:hash(a.end)!==hash(b.actors)}));
}
