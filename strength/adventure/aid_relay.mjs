// Only the explicit measured-grid comparison records the commanded vectors.
// Neither geometry nor observations are available to a non-recipient.
import assert from 'node:assert/strict';

export function traceCourse(steps, picture, measure) {
  if (!picture) return null;
  assert.ok(steps.length > 0 && picture.id === steps.at(-1).id && picture.at === steps.at(-1).at);
  let last = 'cove',
    when = -1;
  const sum = [0, 0, 0];
  for (const step of steps) {
    assert.ok(step.from === last && step.at > when && step.obstructed === false);
    const v = measure(step.from, step.to);
    assert.ok(
      v.length === 3 && Math.ceil(Math.hypot(...v) - 1e-9) === step.feet && step.feet > 0 && step.feet <= 30,
    );
    v.forEach((d, i) => {
      sum[i] += d;
    });
    last = step.to;
    when = step.at;
  }
  assert.ok(last === picture.to && picture.from === 'cove' && Math.hypot(...sum) <= 500);
  // No rounding an uncertain report to a nearby square.
  const offset = sum.map((x) => {
    assert.ok(Math.abs(x - Math.round(x)) < 1e-8);
    return Math.round(x) || 0;
  });
  return {
    offset,
    returnOffset: offset.map((x) => -x || 0),
    from: picture.from,
    to: picture.to,
    steps: steps.length,
    picture: picture.id,
  };
}

export function bindRelay(h, vision, measure, source) {
  const from = 'wizard',
    to = 'warlock';
  const { clock, at, able, leaseFor, clean } = h;
  let message = null;
  const available = () => !message && [from, to].every((id) => at(id) === 'cove' && able(id) && !leaseFor(id));
  const ready = () => measure && available() && vision.itinerary(from);
  const send = h.operation('report-displacement', source, {
    propose: (o) => (o.actorId === from && ready() ? [{ recipient: to }] : []),
    precheck(o, d) {
      assert.ok(o.actorId === from && ready());
      assert.deepEqual(clean(d), { recipient: to });
      return { channel: 'exclusive', duration: 6, payment: null };
    },
    resolve() {
      if (!ready()) return { ok: false, reason: 'route unavailable' };
      const { log, picture } = vision.report();
      return { ok: true, apply: true, payload: traceCourse(log, picture, measure) };
    },
    apply(ctx, { payload }) {
      assert.ok(ready() && ctx.actorId === from && ctx.attempt.recipient === to);
      message = { ...payload, speaker: from, recipient: to, at: clock(), action: ctx.actionId, sourceRef: source };
    },
  });
  return {
    send,
    heard: (id) => (id === to && message ? structuredClone(message) : null),
    report: () => structuredClone(message),
  };
}

export function receipt(events, day, mode) {
  const done = events.filter((e) => e.type === 'completion' && e.adapterId === 'report-displacement');
  const r = day.relay;
  assert.equal(done.length, r ? 1 : 0);
  assert.equal(Boolean(r), mode && Boolean(day.eye.picture));
  if (!r) return null;
  const e = done[0];
  assert.equal(e.actionId, r.action);
  assert.ok(e.actorId === 'wizard' && e.declaration.recipient === 'warlock' && r.recipient === 'warlock');
  assert.ok(e.at === r.at && e.at - e.startedAt === 6 && e.startedAt >= day.eye.picture.at);
  assert.equal(day.eye.picture.id, r.picture);
  assert.ok(r.steps === day.eye.log.length && r.steps === 33);
  assert.deepEqual(r.offset, [-215, -380, 0]);
  assert.deepEqual(r.returnOffset, [215, 380, 0]);
  assert.ok(day.plans.filter((x) => x.id === 'warlock' && x.offer).every((x) => x.at > e.at));
  return {
    at: r.at,
    pictureAt: day.eye.picture.at,
    steps: r.steps,
    speaker: e.actorId,
    recipient: r.recipient,
    offset: r.offset,
  };
}
