import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {openStormCove,playCove} from './storm_cove.mjs';
const hash=obj=>createHash('sha256').update(JSON.stringify(obj)).digest('hex');
function probe({world,policy,label}) {
  const game=openStormCove(world);
  const result=playCove(game,{...policy,finish:false});
  const events=game.session.audit(), {told,cast}=game.league.detour();
  const actor=game.party.actors.find(m=>m.id==='warlock');
  const end=events.filter(e=>e.type==='completion');
  const at=id=>game.session.position(id).at;
  const guide=end.filter(e=>e.actorId==='rogue'&&e.changes.some(c=>c.id==='rogue'&&c.at));
  const route=guide.flatMap(e=>e.changes.filter(c=>c.id==='rogue'&&c.at).map(c=>[e.at,c.at]));
  const payment=events.find(e=>e.type==='payment'&&e.actionId===cast?.id);
  assert.deepEqual(game.session.assessment().executionFaults,[]);
  assert.ok(told&&cast&&payment?.accepted&&result.at===cast.at);
  const message=end.find(e=>e.actionId===told.id);
  const receipt=end.find(e=>e.actionId===cast.id);
  assert.ok(receipt && message && message.at-message.startedAt===6 && payment.actorId==='warlock');
  const grant=actor.sourceInventory.find(g=>g.grantId===receipt.payment.claim.grantId);
  const p=payment.before.warlock.state;
  const after=payment.after.warlock.state;
  assert.ok(p.prepared.includes(cast.spell)&&grant.resource===cast.spell);
  const availability=actor.actor.prepared;
  return {seed:world.seed,label,cast,told,rank:receipt.payment.cost.rank,
    started:message.startedAt,route,before:p.slots,after:after.slots,paid:payment.at,
    printed:grant.printRef,concentration:actor.actor.con,temporaryHP:actor.actor.temp,
    canReturn:availability.has('Dimension Door'),prior:hash(events.slice(0,events.findIndex(e=>e.actionId===told.id))),
    custody:game.session.position('B6-gem'),at:at('warlock'),guide:at('rogue'),
    original:{role:actor.actor.p.cls,level:actor.actor.p.level,
      speed:actor.actor.p.speed,stealth:actor.actor.p.mod.Stealth,prepared:[...availability].sort(),
      hp:actor.actor.hp,cover:game.view('warlock').observation.visible.cover??null,
      next:game.session.nextOwnTurnAt('warlock')},channel:receipt.channel,rankEligible:false};
}
for (const q of JSON.parse(process.argv[2])) console.log(JSON.stringify(probe(q)));
