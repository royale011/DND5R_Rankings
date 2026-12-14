// Observer only. Read the committed movement and cost before comparing teams.
import assert from 'node:assert/strict';
export function verifyCourse({ game, r, world, policy, events, actions, spells, prep, hash }) {
  const { eye, relay, plans } = r.coveDay;
  const steps = actions('guide-eye');
  const entry = actions('cast:Arcane Eye');
  const talks = actions('explain-course');
  const starts = events.filter((e) => e.type === 'start');
  const at = events.filter((e) => e.type === 'start').map((e) => [e.at, e.actorId, e.declaration]);
  const n = eye.course?.notes ?? [];
  assert.equal(steps.length, n.length);
  assert.equal(eye.log.length, n.length);
  assert.ok(entry.length <= 1);
  assert.equal(!!entry.length, !!eye.course);
  if (entry.length) {
    assert.equal(eye.course.source, entry[0].actionId);
    assert.equal(eye.course.started, entry[0].at);
  }
  const notes = policy.notes ?? 'active';
  for (const [i, event] of steps.entries()) {
    const line = n[i],
      leg = eye.log[i];
    assert.equal(event.actorId, 'wizard');
    assert.equal(event.channel, 'bonus');
    assert.equal(event.at, line.at);
    assert.equal(event.actionId, line.id);
    assert.equal(event.actionId, leg.id);
    assert.equal(line.blocked, leg.obstructed);
    assert.equal(line.record, event.declaration.record);
    assert.equal(line.record, notes !== 'view' && notes !== i + 1);
    assert.equal(!!line.vector, line.record && !line.blocked);
    assert.ok(
      event.at >= entry[0].at && event.at < entry[0].at + 3600 && (!i || steps[i - 1].at + 6 <= event.at),
    );
    if (line.vector) assert.equal(Math.ceil(Math.hypot(...line.vector) - 1e-9), leg.feet);
  }
  const complete = !!eye.picture && n.length > 0 && n.every((s) => s.vector);
  assert.equal(talks.length, Number(complete && policy.tell !== false));
  assert.equal(!!relay, !!talks.length);
  if (relay) {
    const [e] = talks;
    assert.ok(e.actorId === 'wizard' && e.declaration.recipient === 'warlock' && e.at - e.startedAt === 6);
    assert.equal(e.actionId, relay.action);
    assert.ok(e.startedAt >= eye.picture.at && relay.event === eye.picture.id && e.at === relay.received);
    assert.deepEqual(relay.feet, [-215, -380, 0]);
    assert.equal(relay.count, steps.length);
  }
  for (const p of plans) {
    if (p.zone === 'square') assert.equal(p.offer, null);
    if (p.id === 'warlock' && p.offer) assert.ok(relay && relay.received < p.at);
  }
  const studied = prep.find((p) => p.window === 'short-rest');
  const promises = plans.filter((p) => p.zone === 'square');
  if (promises.length) {
    const event = actions('offer-return-plan').find((e) => e.actionId === promises[0].action);
    assert.ok(event.at - event.startedAt === 6 && event.actorId === 'warlock');
    assert.deepEqual(event.declaration.listeners, ['rogue', 'wizard']);
    assert.equal(event.declaration.conditional, promises[0].conditional);
    assert.equal(promises.length, 1);
    assert.equal(
      promises[0].conditional,
      game.party.actors.find((a) => a.id === 'warlock').actor.p.cls === 'Warlock',
    );
    if (studied) assert.ok(promises[0].at < studied.at);
  }
  const transits = actions('cast:Dimension Door').map((e) => {
    const q = e.information.find((x) => x.outcome);
    assert.ok(e.payment?.paid);
    assert.deepEqual(q.ids, [e.actorId, 'rogue']);
    const loss = q.faces.reduce((t, x) => t + x, 0);
    for (const id of q.ids) assert.equal(e.before[id].state.hp - e.after[id].state.hp, loss);
    return {
      at: e.at,
      outcome: q.outcome,
      from: q.from,
      to: q.to,
      actor: e.actorId,
      offset: q.offset,
      damage: q.faces,
    };
  });
  const witness = (action) => {
    const last = starts.findIndex((e) => e.actionId === action.actionId);
    assert.ok(last >= 0);
    return hash(at.slice(0, last + 1));
  };
  const prefix = (step) => {
    const end = at.findIndex((v) => v[0] === step.at && v[1] === 'wizard' && v[2].adapterId === 'guide-eye');
    assert.ok(end >= 0);
    return hash(at.slice(0, end + 1));
  };
  return {
    log: n,
    source: eye.course?.source ?? null,
    picture: eye.picture?.at ?? null,
    status: eye.sensor?.status ?? null,
    message: relay,
    pledge: promises[0]?.conditional ?? null,
    transits,
    frontiers: [12, 22, 25, 33].map((k) => (steps.length >= k ? prefix(steps[k - 1]) : null)),
    throughPayment: transits.length ? witness(actions('cast:Dimension Door')[0]) : null,
    throughFirst: steps.length ? prefix(steps[0]) : null,
    throughLast: steps.length ? prefix(steps.at(-1)) : null,
    reading: studied ? [studied.at, studied.readable] : null,
    early: hash(at.filter((a) => a[0] <= (entry[0]?.at ?? 0))),
  };
}
