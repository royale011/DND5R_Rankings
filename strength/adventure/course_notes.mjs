// Capture a leg only at its own completion. In particular, seal() has no
// access to a map, a list of rooms, or the referee's full movement history.
import assert from 'node:assert/strict';

const label = (x) => typeof x === 'string' && x.length > 0;
const time = (n) => Number.isSafeInteger(n) && n >= 0;
const clean = (n) => (Object.is(n, -0) ? 0 : n);

export function logCourse({ actor, origin, started, expires, source, maxStep }) {
  assert.ok(
    [actor, origin, source].every(label) &&
      time(started) &&
      time(expires) &&
      started < expires &&
      Number.isFinite(maxStep) &&
      maxStep > 0,
  );
  const notes = [],
    seen = new Set();
  const sum = [0, 0, 0];
  let last = started,
    stopped = false,
    missing = 0,
    marked = false;
  function advance({ who, id, at, record, blocked, feet, displacement }) {
    assert.ok(who === actor && label(id) && !seen.has(id) && !stopped && !marked);
    assert.ok(time(at) && at < expires && at >= last && (!notes.length || at > last));
    assert.equal(typeof record, 'boolean');
    assert.equal(typeof blocked, 'boolean');
    let vector = null;
    if (!blocked && record) {
      assert.ok(
        Array.isArray(displacement) && displacement.length === 3 && displacement.every(Number.isFinite),
      );
      const distance = Math.hypot(...displacement);
      assert.ok(distance > 0 && distance <= maxStep + 1e-9 && Math.ceil(distance - 1e-9) === feet);
      vector = displacement.map(clean);
      vector.forEach((v, i) => {
        sum[i] += v;
      });
    } else {
      // Never cache a missing measurement for a later retrospective fill.
      assert.equal(displacement, null);
      if (!blocked) missing++;
    }
    seen.add(id);
    last = at;
    stopped = blocked;
    notes.push({ id, at, record, blocked, vector });
  }
  function seal({ who, id, at }) {
    assert.ok(!marked && !stopped && actor === who && notes.length && notes.at(-1).id === id && at === last);
    marked = true;
    if (missing) return null;
    // The witness is the actual displacement, not the sum of rounded movement
    // costs. A loop back to the origin is valid. Spell range is checked later.
    return Object.freeze({
      actor,
      source,
      origin,
      observed: at,
      event: id,
      count: notes.length,
      feet: Object.freeze(sum.map(clean)),
    });
  }
  return {
    advance,
    seal,
    read: () => structuredClone({ actor, source, origin, started, expires, notes, marked, missing, stopped }),
  };
}

// A qualified vector gives a direction relative to ONE reference point.
// This grants neither line of sight, an available landing, nor spell access.
export function relativeTarget(note, origin, range) {
  if (
    !note ||
    !label(origin) ||
    note.origin !== origin ||
    !Number.isFinite(range) ||
    range < 0 ||
    !Array.isArray(note.feet) ||
    note.feet.length !== 3 ||
    !note.feet.every(Number.isFinite) ||
    Math.hypot(...note.feet) > range
  )
    return null;
  return { mode: 'offset', feet: [...note.feet] };
}

export function bindTransfer(h, vision, source) {
  const from = 'wizard',
    to = 'warlock';
  const { clock, at, able, leaseFor, clean: fields } = h;
  let message = null;
  const note = () => vision.recorded(from);
  const ready = () =>
    !message && note() && [from, to].every((id) => at(id) === note().origin && able(id) && !leaseFor(id));
  const send = h.operation('explain-course', source, {
    propose: (o) => (o.actorId === from && ready() ? [{ recipient: to }] : []),
    precheck(o, d) {
      assert.ok(o.actorId === from && ready());
      assert.deepEqual(fields(d), { recipient: to });
      return { channel: 'exclusive', duration: 6, payment: null, onInterrupt: true };
    },
    begin: () => ({ ok: true }),
    interrupt: () => ({ ok: true, apply: false }),
    resolve(ctx) {
      if (!ready() || ctx.actorId !== from || ctx.attempt.recipient !== to)
        return { ok: false, reason: 'listener or course unavailable' };
      return { ok: true, apply: true, payload: structuredClone(note()) };
    },
    apply(ctx, { payload }) {
      assert.ok(ready() && ctx.actorId === from && ctx.attempt.recipient === to);
      assert.deepEqual(payload, note());
      message = { ...payload, recipient: to, received: clock(), action: ctx.actionId };
    },
  });
  const heard = (id) => (id === to && message ? structuredClone(message) : null);
  // Authority maps the signed displacement to an *actual* site. A descriptive
  // label is never substituted for the vector before this check.
  function resolve(id, anchor, site, physical, range) {
    const target = relativeTarget(heard(id), anchor, range);
    if (!target || target.feet.some((v, i) => Math.abs(v - physical[i]) > 1e-8)) return null;
    return {
      from: anchor,
      to: site,
      offset: target.feet,
      returnOffset: target.feet.map((x) => clean(-x)),
      sourceRef: source,
      basis: 'reported-course',
      event: message.action,
    };
  }
  return { send, heard, resolve, report: () => structuredClone(message) };
}
