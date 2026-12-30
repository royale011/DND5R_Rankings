// A known failure is not a grant to act twice. The host supplies the next
// actual opportunity, binds the same visible lock and records the noise.
export function tryAfterTools(day, worker, job, host) {
  if (!host || worker<0) return false;
  const actor=day.party[worker];
  const able=()=>actor && actor.hp>0 && !actor.dead && !actor.away && !actor.incapacitated &&
    !actor.special?.incapacitated && !actor.special?.silenced && !actor.silenced &&
    actor.prepared.has('Knock') && actor.slots.slice(1).some(n=>n>0);
  if (!able()) return false;
  const before=host.inspect(worker);
  const legal=v=>v && v.knownFailure===true && v.visible===true &&
    v.noisePermitted===true && v.mundane===true && v.locked===true &&
    Number.isFinite(v.distance) && v.distance>=0 && v.distance<=60;
  if (!legal(before) || !before.id || !host.nextAction(worker)) return false;
  const after=host.inspect(worker);
  if (!able() || !legal(after) || after.id!==before.id) return false;
  const pay=actor.can('Knock');
  if (!pay || pay[0]!=='slot' || pay[1]<2) return false;
  if (!actor.pay('Knock',pay)) throw Error('missing Knock payment');
  day.assigned(worker,job);
  // This event does not open any other lock, reveal a second key, teleport
  // the contents away, or automatically tell every guard who cast the spell.
  return host.unlockOne(before.id,{caster:worker,slot:pay[1],soundFrom:before.id,feet:300});
}
