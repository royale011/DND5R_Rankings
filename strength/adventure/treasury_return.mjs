// A separate attempt from the actual arrival. Never supply the actor with
// referee-only perception, spare knowledge of the loot or a free return.
import assert from 'node:assert/strict';
import { face } from './cove_attention.mjs';
const bard = 'warlock',
  guide = 'rogue',
  guard = 'cleric';
const eye = 'B6-gem',
  stone = 'B13-gem',
  dd = 'cast:Dimension Door';
const actors = ['wizard', guard, bard, guide];

export function noise(seed, key = 'hand') {
  return [1, 2].map((i) => face(seed, 'voice/' + key, i, 6)).reduce((x, y) => x + y);
}
export function sample(h, briefings) {
  const { at, able, clock, channelFree, holder } = h;
  let view = null;
  function offered(id) {
    return (
      id === bard &&
      !view &&
      channelFree(id, 'main') &&
      holder(eye) === guard &&
      [bard, guard].every((t) => at(t) === 'cove' && able(t)) &&
      briefings.get(id)?.facts.includes('blue sapphire eyes')
    );
  }
  const action = h.action(
    'compare-sapphire',
    'project:2D-assess-loot',
    (o) => (offered(o.actorId) ? [{}] : []),
    (ctx) => {
      assert.equal(ctx.actorId, bard);
      assert.ok(holder(eye) === guard && at(guard) === at(bard) && at(bard) === 'cove');
      return {
        ok: true,
        apply: true,
        payload: {
          at: clock(),
          actor: ctx.actorId,
          action: ctx.actionId,
          who: guard,
          item: eye,
          from: briefings.get(ctx.actorId).actionId,
        },
      };
    },
    (_, r) => {
      view = r.payload;
    },
  );
  return { action, read: () => view, by: (id) => view !== null && view.actor === id };
}
export function finish(s, n, policy) {
  const pos = (id) => s.session.position(id);
  const at = (id) => pos(id).at;
  const mark = s.session.audit().length;
  const call = (v, op, where) => v.attempts.find((d) => d.adapterId === op && (!where || where(d)));
  const inspect = () => s.view(bard).observation.visible.coveDay.reach;
  function turn(id, fn) {
    let used = false;
    s.sceneTurn(id, (v) => {
      const opt = fn(v);
      if (opt) used = true;
      return opt;
    });
    return used;
  }
  function once(id, op, where) {
    let done = false;
    return turn(id, (v) => {
      if (done) return null;
      const opt = call(v, op, where);
      done = !!opt;
      return opt;
    });
  }
  const end = (stage) => {
    const r = s.result();
    assert.deepEqual(s.session.assessment().executionFaults, []);
    const log = s.session.audit().slice(mark);
    return {
      stage,
      at: s.session.now,
      rankEligible: false,
      places: [...actors, eye, stone].map((id) => [id, at(id), pos(id).holder]),
      alarm: r.alarm,
      strides: s.strides(),
      companion: [165, 90, 0],
      observed: s
        .contacts()
        .filter((v) => v.zone?.startsWith('B13-'))
        .map((v) => [
          v.at,
          v.actorId,
          v.zone,
          v.point ?? null,
          v.seen,
          v.contacts.map((w) => [w.id, w.cover, w.distanceFt, w.channels, w.found, w.stealthDC]),
        ]),
      reach: r.coveDay.reach,
      trained: cantrip,
      party: r.victims.map((v) => [v.id, v.hp, v.dead, v.at]),
      spells: s.party.actors.map((m) => [m.id, [...m.actor.slots], m.actor.hp]),
      crew: r.coveDay.briefings.map((q) => [q.id, q.actionId, q.facts]),
      completed: log
        .filter((t) => t.type === 'completion' && actors.includes(t.actorId))
        .map((t) => [
          t.actorId,
          t.actionId,
          t.adapterId,
          t.channel,
          t.startedAt,
          t.at,
          t.declaration.item ?? t.declaration.to ?? null,
          t.declaration.companion ?? null,
          t.effects
            .filter((e) => e.kind === 'custody')
            .map((e) => [e.entityId, e.fromHolder, e.toHolder, e.at]),
        ]),
      debit: log
        .filter((t) => t.type === 'payment')
        .map((t) => [
          t.actorId,
          t.actionId,
          t.accepted,
          t.before[t.actorId].state.slots,
          t.after[t.actorId].state.slots,
        ]),
      returnTrip: log
        .filter((t) => t.type === 'completion' && t.adapterId === dd)
        .map((e) => e.information[0]),
    };
  };
  const cantrip = inspect().learned;
  assert.equal(n.stage, 'arrived');
  if (n.departure.heard) return end('shore-alert');
  if (s.result().alarm) return end('entry-contact');
  const consent = call(s.view(guide), 'offer-passage', (d) => d.to === bard);
  assert.ok(consent);
  s.execute(guide, consent);
  assert.ok(once(bard, 'inspect-hoard'));
  const finding = inspect().inspection;
  if (!finding || finding.finding !== 'loose') return end('unidentified');
  if (policy.retrieval === 'hand' && cantrip) {
    if (!once(bard, 'cast:Mage Hand', (d) => d.target === stone)) return end('no-grant');
    if (inspect().alert) return end('hand-contact');
    assert.ok(once(bard, 'draw-sapphire'));
    assert.ok(once(guide, 'take', (d) => d.item === stone && d.channel === 'free'));
  } else {
    // Point to the recognised blue stone. The scout and the Bard are
    // beside one another, outside combat, with a prearranged signal.
    s.session.advanceTo(s.session.nextOwnTurnAt(bard));
    // An already invisible scout does not repeat Hide. Use remaining movement.
    const path = ['B13-turn', 'B13-cover', 'B13-hoard', 'take', 'B13-cover', 'B13-turn', 'B13-entry'];
    for (let i = 0; i < 3 && path.length; i++) {
      const used = turn(guide, (v) => {
        if (!path.length || inspect().alert) return null;
        const opt =
          path[0] === 'take'
            ? call(v, 'take', (d) => d.item === stone && d.channel === 'free')
            : call(v, 'move', (d) => d.to === path[0]);
        if (opt) path.shift();
        return opt;
      });
      if (s.result().alarm || inspect().alert) return end('guide-contact');
      assert.ok(used);
    }
    assert.equal(path.length, 0);
  }
  assert.equal(pos(stone).holder, guide);
  assert.ok(once(bard, dd, (d) => d.to === 'cove' && d.companion === guide && d.rank === 4));
  assert.ok(
    actors.every((id) => at(id) === 'cove') && pos(eye).holder === guard && pos(stone).holder === guide,
  );
  s.session.advanceTo(Math.max(s.session.now, ...actors.map((id) => s.session.nextOwnTurnAt(id))));
  assert.ok(s.session.now < n.deadline);
  s.journey(actors, 'square');
  for (const [id, item] of [
    [guard, eye],
    [guide, stone],
  ]) {
    turn(id, (v) =>
      at(id) === 'vane' ? null : (call(v, 'move', (d) => d.to === 'vane') ?? call(v, 'dash')),
    );
    assert.equal(at(id), 'vane');
    assert.ok(once(id, 'install', (d) => d.item === item && d.channel === 'free'));
    assert.ok(at(item) === 'vane' && pos(item).holder === null);
  }
  return end('installed');
}
