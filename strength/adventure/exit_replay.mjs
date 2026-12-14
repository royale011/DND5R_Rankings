// Exactly one existing workshop and one initiative per branch. Restart with
// the same seed, never merge characters, rolls or resources across policies.
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { route, stoppedHere, orders as protocols } from './exit_orders.mjs';

const [folder, jobs] = process.argv.slice(2);
const load = (name) => import(pathToFileURL(resolve(folder, name + '.mjs')));
const { openWorkshopExit } = await load('workshop_exit');
const digest = (data) => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const state = (h) =>
  h.party.actors.map(({ id, identity, actor: a }) => [
    id,
    identity,
    a.hp,
    !!a.dead,
    !!a.stable,
    a.failures,
    a.successes,
    [...a.slots],
  ]);
const start = (h) => ({ team: state(h), prepared: h.party.actors.map((m) => [...m.actor.prepared].sort()) });

function run(q, order) {
  const positions = { wizard: '13', cleric: q.layout === 'near' ? '13' : '11c', warlock: '13', rogue: '11c' };
  const dagger = {
    id: 'knife',
    holder: 'rogue',
    held: true,
    kind: 'plain',
    uid: 'Dagger|XPHB',
    sourceRef: '5etools-src/data/items-base.json#/baseitem/49',
  };
  const h = openWorkshopExit({
    entry: 'outer-and-secret-door-reached',
    interrupts: 'no-pending-hostile-reaction',
    seed: q.seed,
    positions,
    items: [dagger],
    lockedPassages: q.blocked ? ['13'] : [],
  });
  const begin = start(h);
  h.enter();
  const orders = [],
    points = [],
    statuses = [];
  // Observer only. The controller has no access to this object.
  function capture(t) {
    const b = h.result();
    return {
      round: t.round,
      at: t.at,
      id: t.id,
      n: orders.length,
      checksum: digest([
        t,
        h.audit(),
        state(h),
        b.positions,
        b.world,
        b.reactions,
        b.turnLog,
        b.payments,
        b.checks,
        orders,
      ]),
      atRisk: Object.values(b.positions).filter((x) => x !== 'retreat-safe').length,
      shell: b.withdrawal.workshopDisabledAt,
    };
  }
  function pc(t) {
    const id = t.id;
    h.begin(id);
    const options = () => h.player.view(id).attempts;
    const find = (key, ok = () => true) => options().find((d) => d.adapterId === key && ok(d));
    const spend = (d) => {
      if (!d) return false;
      const [ticket] = h.quotes(id, d);
      assert.ok(ticket);
      const key = h.commit(ticket);
      orders.push([t.round, id, key, d.adapterId, d.target ?? null, d.rank ?? 0]);
      const next = h.result().next;
      if (next.kind === 'reaction') h.gm.resolveCounterspell(key, Math.min(...next.decision.ranks));
      return true;
    };
    const choice =
      q.plan === 'mass'
        ? ['help-mass', 'help-main', 'help-bonus', 'aid-lift', 'aid-check']
        : ['help-bonus', 'help-main', 'aid-check', 'aid-lift'];
    function aid(keys) {
      for (const name of keys) if (spend(find(name))) return;
    }
    aid(choice);
    const here = h.player.view(id).observation.visible;
    const pillars = here.pillars ?? [];
    const target = pillars.find((p) => p.humming);
    const carry = h.result().activeLoad;
    const spell = target ? find('dispel-pillar', (d) => d.target === target.id) : null;
    const decision = route(order, t.round, id, here.room, pillars, !!carry, !!spell);
    // Independent branch boundary AFTER any care or reaction, before
    // the first different decision. Keep the actor's actual offer separate.
    let proof;
    if (t.round <= 4 && here.room === '13' && target) {
      const point = {
        t: t.round,
        id,
        mask: pillars.map((p) => +p.humming).join(''),
        rank: spell?.rank ?? 0,
        carry: !!carry,
        decision,
        n: orders.length,
      };
      if (t.round <= 2 || (spell && point.mask === '111')) {
        point.pre = capture(t).checksum;
      }
      points.push(point);
      proof = point;
    }
    const move = () => {
      for (let i = 0; i < 4; i++) if (!spend(find('withdraw-walk'))) break;
    };
    function attempt() {
      if (!spend(spell)) return false;
      const view = h.player.view(id).observation.visible;
      // The moment after resolution includes the counterspell and any
      // paid slot. No movement, knowledge or resources are restored.
      const stopped = stoppedHere(view);
      if (proof?.pre)
        proof.post = {
          checksum: capture(t).checksum,
          stopped,
          move: !!find('withdraw-walk'),
          dash: !!find('withdraw-dash'),
        };
      return stopped;
    }
    switch (decision) {
      case 'carry':
        spend(find('withdraw-dash'));
        move();
        break;
      case 'work':
        attempt();
        break;
      case 'work-and-listen':
        if (attempt()) move();
        break;
      case 'body':
        spend(find('dagger-body'));
        break;
      case 'work-and-walk':
        assert.ok(spell);
        attempt();
        move();
        break;
      case 'exit':
        spend(find(t.round >= 4 ? 'withdraw-dash' : 'withdraw-disengage'));
        move();
        break;
      default:
        throw Error('invalid route');
    }
    if (here.room !== 'retreat-safe' && h.player.view(id).observation.visible.room === 'retreat-safe')
      aid(choice.filter((name) => name !== 'aid-lift'));
    h.end();
  }
  for (let i = 0; i < 80; i++) {
    const t = h.result().next;
    if (t.kind === 'ended') break;
    if ([2, 3, 4].includes(t.round) && statuses.at(-1)?.round !== t.round) statuses.push(capture(t));
    if (t.kind === 'pc-window') pc(t);
    else {
      assert.ok(['pc-skipped', 'enemy-turn'].includes(t.kind));
      h.gm.advance();
    }
  }
  const r = h.result();
  assert.deepEqual(r.faults, []);
  assert.equal(r.next.kind, 'ended');
  const observation = {
    begin,
    end: state(h),
    loc: r.positions,
    now: r.at,
    round: r.round,
    stop: r.next.reason,
    objective: r.objective,
    withdrawal: r.withdrawal,
    freedom: r.mageThreat,
    checks: r.checks,
    orders,
    paid: r.payments.map((e) => [
      e.id,
      e.actor,
      e.at,
      e.cost?.slotRank ?? e.cost?.rank,
      e.cost?.spell ?? null,
    ]),
    reactions: r.reactions.map((e) => [e.actionId, e.spell, e.status, e.caster, e.at]),
    events: r.turnLog,
    tape: digest(h.audit()),
    gap: [],
  };
  return { observation, points, statuses };
}

for (const { where, ...q } of JSON.parse(jobs)) {
  const result = {};
  for (const name of protocols) result[name] = run(q, name);
  const payload = JSON.stringify({
    input: q,
    result,
    rankEligible: false,
    edition: folder.split('/').at(-1),
  });
  writeFileSync(where, gzipSync(payload, { level: 2 }), { flag: 'wx' });
  console.log(digest(result));
}
