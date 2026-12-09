// Authority-side bindings installed when the native Day is enrolled. The encounter
// selects an ID, not a handler. Only this reviewed operation kind is executable.
import {studyRule as ruleRef} from './operation_rules.mjs';
const named = x => typeof x === 'string' && x.trim().length > 0;
const must = (ok, message) => { if (!ok) throw Error(message); };

// Each authored cipher affords one Investigation attempt, in the stated order.
// DCs and access are scene inputs, not properties inferred from the Study rule.
// A failed roll uses the action and exhausts that attempt too. No helper turns,
// pre-check time, automatic retries, party-wide knowledge or delivery credit.
export function bindOwnTurnOperations(day, roster, bindings) {
  const table = new Map();
  for (const binding of bindings) {
    const {id, kind, actorId, zone, arena, sourceRef, testRefs, certify, ciphers} = binding;
    const index = roster.findIndex(m => m.id === actorId);
    must(named(id) && !table.has(id) && kind === 'study-ciphers' && index >= 0 &&
      named(zone) && arena && named(sourceRef) && Array.isArray(testRefs) && testRefs.length &&
      testRefs.every(named) && typeof certify === 'function', 'unbound native operation');
    must(Array.isArray(ciphers) && ciphers.length && ciphers.every(c => named(c.id) && Number.isSafeInteger(c.dc) && c.dc > 0) &&
      new Set(ciphers.map(c => c.id)).size === ciphers.length, 'invalid cipher task');
    const targets = ciphers.map(({id, dc}) => ({id, dc}));
    const stamp = Object.freeze({id, kind, actorId, sourceRef, ruleRef, testRefs:Object.freeze([...testRefs])});
    let next = 0; // belongs to the scene binding, never reset on lane close/reopen
    function certifyTask(now) {
      if (next === targets.length) return;
      const actor = roster[index].actor;
      must(!actor.storyHaste && !actor.surge, 'operator extra action not bound');
      must(roster.every(({actor:a}) => !a.bodies.length && !a.p.publication?.chassis.pet && !a.p.publication?.parity?.hound),
        'joint pet/body timing not bound');
      // The trusted scene must establish access to THIS target, joint timing and
      // absence of any other unrepresented features. Sharing a zone is not proof.
      must(certify({actorId, zone, targetId:targets[next].id, now}) === true, 'native task geometry or joint timing not certified');
    }
    table.set(id, {zone, arena, certifyTask, operate(turnIndex, round, now, record) {
      if (turnIndex !== index) return false; // other members keep the original dispatch
      const {actor, io} = roster[index];
      // Native deathSave and the HP gate precede operate; also honor normalized
      // incapacitation in a live scene. Do not fall through to offense if inert.
      if (actor.dead || actor.hp <= 0 || actor.incapacitated || actor.special.incapacitated || io.snapshot().state.incapacitated) {
        record({...stamp, round, status:'incapacitated'});
        return true;
      }
      if (next === targets.length) return false;
      certifyTask(now); // after native turn-start effects, immediately before the roll
      const {id:targetId, dc} = targets[next];
      const success = day.check([index], 'Investigation', dc, {time:false, help:false});
      next++;
      record({...stamp, round, targetId, dc, channel:'main', status:success ? 'deciphered' : 'failed'});
      return true; // spent regardless of check result; original continue/finally
    }});
  }
  return (id, zone, arena) => {
    const b = table.get(id);
    must(b && b.zone === zone && b.arena === arena, 'unknown or out-of-scene native operation');
    return b;
  };
}
