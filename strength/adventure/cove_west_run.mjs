// A declared local approach. No passive scores, guard states or future rolls.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { lane } from './cove_west.mjs';
import { openStormCove, playCove } from './storm_cove.mjs';
const G = 'rogue',
  W = 'warlock';
const hash = (x) => createHash('sha256').update(JSON.stringify(x)).digest('hex');
const call = (o, id, p = () => true) => o.attempts.find((v) => v.adapterId === id && p(v));
function cross(s, policy) {
  const at = (id) => s.session.position(id).at;
  const r = playCove(s, { ...policy, finish: false });
  assert.ok([G, W, 'cleric', 'wizard'].every((id) => at(id) === 'cove') && r.fireOut);
  const start = r.at;
  const bard = s.party.actors.find((m) => m.id === W);
  const guide = s.party.actors.find((m) => m.id === G);
  const prefix = s.session.audit();
  const initial = {
    before: [...bard.actor.slots],
    prepared: bard.actor.prepared.has('Invisibility'),
    con: bard.actor.con || null,
    name: guide.identity,
    speed: guide.actor.p.speed,
    stealth: guide.actor.p.mod.Stealth,
    tools: guide.actor.p.mod.Tools,
    roster: s.party.actors.map((m) => m.identity),
    prior: hash(prefix),
    start,
    fire: r.victims.map((v) => [v.id, v.dead, v.hp ?? null, v.at ?? null]),
  };
  let taken = false,
    held = false,
    unlocked = false,
    opened = false,
    west = false,
    hides = 0,
    locks = 0;
  let stop = null;
  if (policy.veil) {
    let spent = false;
    s.sceneTurn(W, (v) => {
      if (spent) return null;
      const d = call(v, 'west-veil');
      assert.ok(d);
      spent = true;
      return d;
    });
    assert.ok(spent && bard.actor.con === 'Invisibility');
  }
  for (let n = 0; n < 120 && !stop; n++) {
    const next = Math.max(s.session.now, s.session.nextOwnTurnAt(G));
    if (next >= r.nightAt) {
      stop = 'night';
      break;
    }
    let acted = false,
      attempt = false;
    s.sceneTurn(G, (v) => {
      const view = v.observation.visible;
      const zone = view.at,
        i = lane.indexOf(zone);
      assert.ok(i >= 0);
      if (taken && zone === 'cove') {
        stop = 'returned';
        return null;
      }
      if (!taken && zone === 'cove' && !view.stillHidden) {
        if (hides >= policy.hideLimit) {
          stop = 'hide-window';
          return null;
        }
        if (hides && !(view.lastCheck?.signal === 'failure' && view.lastCheck.action === 'hide'))
          return null;
        const d = call(v, 'hide');
        if (d) {
          hides++;
          acted = true;
        }
        return d;
      }
      const pick = (name, filter) => {
        const d = call(v, name, filter);
        if (d) acted = true;
        return d;
      };
      if (zone === 'west-bank' && !west) {
        if (policy.pause && acted) return null;
        const d = pick('west-open');
        if (d) west = true;
        return d;
      }
      if (!taken && zone === 'B6-door' && !opened) {
        if (!held) {
          const d = pick('hold', (x) => x.item === 'rogue-tools' && x.channel === 'free');
          if (d) held = true;
          return d;
        }
        if (!unlocked && locks) {
          assert.equal(view.lastCheck?.action, 'unlock');
          unlocked = view.lastCheck.signal === 'success';
        }
        if (unlocked) {
          const d = pick('open-door');
          if (d) opened = true;
          return d;
        }
        if (locks >= policy.pickLimit) {
          stop = 'lock-window';
          return null;
        }
        if (attempt) return null;
        if (locks) assert.ok(view.sameAttempt && view.lastCheck.signal === 'failure');
        const d = pick('unlock');
        if (d) {
          locks++;
          attempt = true;
        }
        return d;
      }
      if (zone === 'B6-room' && !taken) {
        if (held) {
          const d = pick('stow', (x) => x.item === 'rogue-tools' && x.channel === 'free');
          if (d) held = false;
          return d;
        }
        const d = pick('take', (x) => x.item === 'B6-gem');
        if (d) taken = true;
        return d;
      }
      const to = lane[i + (taken ? -1 : 1)];
      const walk = pick('move', (x) => x.to === to);
      if (walk) return walk;
      assert.ok(
        view.exits.some((e) => e.to === to),
        'closed path ' + zone + ' to ' + to,
      );
      if (policy.dash) return pick('dash');
      return null;
    });
    const stopAt = s.west.report().contact;
    if (stopAt) {
      stop = stopAt;
      break;
    }
    if (!acted && !stop) throw Error('stalled at ' + at(G) + ' on ' + n);
  }
  assert.ok(stop);
  const result = s.result(),
    events = s.session.audit().slice(prefix.length);
  const paid = events
    .filter((e) => e.type === 'payment' && e.actionId === s.west.report().veil?.token)
    .map((e) => [
      e.at,
      e.actorId,
      e.actionId,
      e.accepted,
      e.before.warlock.state.slots,
      e.after.warlock.state.slots,
    ]);
  const receipts = events
    .filter((e) => e.type === 'completion' && [G, W].includes(e.actorId))
    .map((e) => [
      e.at,
      e.actorId,
      e.actionId,
      e.adapterId,
      e.channel,
      e.declaration.to ?? e.declaration.item ?? null,
      e.information.find((x) => x.roll)?.roll?.faces?.[0] ?? null,
      e.changes
        .filter((t) => [G, 'B6-gem'].includes(t.id))
        .map((t) => [t.id, t.from, t.at, t.oldHolder, t.holder]),
    ]);
  const stats = s
    .turns()
    .filter((x) => x.at >= start && x.id === G)
    .map((x) => [x.at, x.moved, x.movementBudget]);
  const faults = s.session.assessment().executionFaults;
  assert.deepEqual(faults, []);
  return {
    initial,
    rankEligible: false,
    stop,
    faults,
    paid,
    receipts,
    stats,
    after: [...bard.actor.slots],
    con: bard.actor.con || null,
    guide: at(G),
    gem: s.session.position('B6-gem'),
    end: result.at,
    night: result.nightAt,
    log: s.west.report(),
  };
}
for (const { world, policy, label } of JSON.parse(process.argv[2])) {
  const s = openStormCove(world);
  const result = cross(s, policy);
  console.log(JSON.stringify({ seed: world.seed, label, ...result }));
}
