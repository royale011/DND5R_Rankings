// Authority-side only. Six seconds is the cadence of a reviewed exploration
// scene, not a general rule for passing time out of combat. No periodic ticks,
// catch-up turns, or turn requests in controller declarations.
const SIX = 6;
const enrolled = new WeakSet();
const check = (ok, message) => { if (!ok) throw new Error(message); };

// Constructed only with the addressed edition's Actor and healing module.
// Keeps scheduler identity/timestamps, never a shadow resource ledger. Native
// ownerTurns is NOT a clock: short rest adds 600 and long rest replaces special.
export function bindOwnTurns({party, Actor, endTurn, evidence}) {
  const rows = new Map(party.actors.map(m => [m.id, {m, last:null, active:null, managed:false}]));
  const byActor = new Map([...rows.values()].map(r => [r.m.actor, r]));
  check(rows.size === party.actors.length && byActor.size === rows.size && [...byActor.keys()].every(a =>
    a instanceof Actor && !enrolled.has(a) && a.round === Actor.prototype.round), 'turn authority needs fresh, exact source Actors');
  for (const a of byActor.keys()) enrolled.add(a);
  let clock, serial = 0;
  const time = () => {
    const now = clock?.();
    check(Number.isSafeInteger(now) && now >= 0 && party.clock() === now, 'own turns require the party Session clock');
    return now;
  };
  const row = id => rows.get(id);
  const resting = id => !!party.rests.state(id).active;
  const nextAt = r => r.last ? r.last.at + SIX : 0;
  const refused = reason => ({ok:false, reason});
  const gap = reason => { throw Error(`unbound exploration turn lifetime: ${reason}`); };
  function lifetime(r) {
    const a = r.m.actor;
    // A Prayer ward lives on its current recipient but reads its caster's
    // ownerTurns. Atonement is processed by native endTurn. No expiry or
    // healing is guessed for either, and no lifetime is deleted on refusal.
    if ([...byActor.keys()].some(target => target.prayer)) gap('Prayer of Mending recipient/elapsed turns');
    if (a.special.atoned?.size) gap('Atonement recipients/expiry');
    if (a.storyHaste || a.special.mantle || a.special.parity || a.bodies.length || a.summon || a.cannon || a.special.beastCompanion)
      gap('active owner-timed effect or extra body');
  }
  function stamp(r, at, kind) {
    return r.last = Object.freeze({id:`own-turn-${++serial}`, actorId:r.m.id, at, kind});
  }
  return Object.freeze({evidence,
    attach(actors, readClock) {
      check(!clock && [...rows.values()].every(({m}) => actors.some(a => a.id === m.id && a.io === m.io)),
        'own turns must enroll the original party IO in one Session');
      clock = readClock; time();
    },
    has: id => rows.has(id),
    manage: id => { row(id).managed = true; },
    lastOwnTurn: id => row(id)?.last ?? null,
    nextOwnTurnAt: id => nextAt(row(id)),
    currentTurn: id => row(id)?.active?.turn ?? null,
    closingAt() { return Math.min(Infinity, ...[...rows.values()].map(r => r.active?.until ?? Infinity)); },
    close(id) {
      const r = row(id), active = r.active;
      if (!active) return null;
      r.active = null; // close the capability even on an unsupported effect or clock fault
      time();lifetime(r);
      endTurn(r.m.actor);
      return active.turn;
    },
    ending(at, closed) { return [...rows].filter(([,r]) => r.active && (closed || r.active.until === at)).map(([id]) => id); },
    start(id, at, {occupied, able}) {
      const r = row(id), a = r.m.actor;
      check(at === time(), 'out-of-order exploration turn start');
      if (occupied || resting(id)) return refused('actor occupied or resting');
      if (at < nextAt(r) || r.active) return refused('own-turn window has not elapsed');
      // A skipped exploration action window is not a source turn and does not
      // advance its cadence. Initiative still calls Actor.round where Cold does.
      if (!able || a.away) return refused('actor unable to take an exploration turn');
      lifetime(r);
      if (a.special.onTurn) gap('Actor already has an unbound own turn');
      check(a.round === Actor.prototype.round, 'changed native turn method');
      a.round();
      const turn = stamp(r, at, 'exploration');
      r.active = {turn, until:at + SIX, used:new Set()};
      return {ok:true,turn};
    },
    // One scheduled reservation per channel, even for zero-duration work. The
    // original payment IO/native dispatch still owns slot, bonus and reaction
    // debits. No off-turn triggers or additional actions are installed here.
    actionAllowed(id, plan) {
      const r = row(id);
      if (!r?.managed) return true;
      if (plan.rest) return !r.active;
      if (!['main','bonus','reaction'].includes(plan.channel)) return true;
      return !!r.active && !r.active.used.has(plan.channel) && time()+plan.occupancy <= r.active.until &&
        (plan.channel!=='bonus' || r.m.actor.bonus) && (plan.channel!=='reaction' || r.m.actor.react);
    },
    actionStarted(id, plan) { row(id)?.active?.used.add(plan.channel); },
    permitsNative() {
      const now = time();
      return [...rows.values()].every(r => !r.active && !r.m.actor.special.onTurn &&
        (r.last?.kind !== 'exploration' || now >= nextAt(r)));
    },
    nativeStart(actor, at) {
      const r = byActor.get(actor);
      check(r && Number.isSafeInteger(actor.sccIndex) && actor.sccDay?.party[actor.sccIndex]===actor,
        'missing native own-turn identity');
      check(time() === at && !r.active && r.last?.at !== at, 'overlapping or duplicate native own turn');
      // Invoked immediately before the verified source Actor.round call, not
      // on a yielded index (which may be skipped, dead, or never dispatched).
      stamp(r, at, 'native');
    }
  });
}
