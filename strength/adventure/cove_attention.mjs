// The referee supplies individual channels. A door is neither an intruder
// nor a second Stealth roll. The policy never receives this object.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export const tables = ['strict', 'usual', 'passive', 'absorbed', 'listen', 'wider'];
export function face(seed, event, ordinal, sides) {
  for (let retry = 0; retry < 32; retry++) {
    const label = ['2D/watch/v1', seed, event, ordinal, sides, retry];
    const n = createHash('sha256').update(JSON.stringify(label)).digest().readUInt32BE();
    if (n < 2 ** 32 - (2 ** 32 % sides)) return 1 + (n % sides);
  }
  throw Error('no fair die');
}
export const quiet = (seed, event) => [face(seed, event, 1, 6), face(seed, event, 2, 6)];
export function notice({
  view,
  watch,
  visible,
  hears,
  passive,
  dc,
  disadvantaged = false,
  blind = false,
}) {
  // view is clear of walls. visible concerns the person, not the door.
  if (blind && view) return 'blindsight';
  const glimpse = view && visible;
  if (glimpse && watch) return 'observed';
  if (!glimpse && !hears) return null;
  if (dc === null) return glimpse ? 'observed' : 'sound';
  if (passive - (disadvantaged ? 5 : 0) < dc) return null;
  return glimpse ? 'passive-sight' : 'passive-hearing';
}
export function attention({ seed, table, guards, rule, screen = false }) {
  assert.ok(tables.includes(table) && guards.length === 7);
  const signals = [],
    looks = [],
    contacts = [],
    used = new Set(),
    queue = [];
  let alarm = null,
    previous = null;
  const alerted = ['usual', 'listen', 'wider'].includes(table);
  const distracted = table === 'absorbed';
  function inspect(ev, guard) {
    const distance = rule.distance(ev.point, guard.point);
    const view = ev.area !== 'inside' && !(screen && ev.area === 'lock');
    const hears = ev.audible !== null && distance <= ev.audible;
    const visible = !ev.magic;
    return { view, hears, visible, distance };
  }
  const detect = (ev, observer, method) =>
    (alarm = { who: observer.id, at: ev.at, point: ev.point, area: ev.area, event: ev.key, method });
  function commit({ at, point, area, key, noise, dc, magic }) {
    assert.ok(!alarm);
    const dice = quiet(seed, noise),
      audible = (dice[0] + dice[1]) * 5;
    const ev = { at, point, area, key, noise, dice, audible, dc, magic };
    previous = ev;
    let responder = null;
    const senses = [];
    for (const g of guards) {
      const seen = inspect(ev, g);
      const watch = table === 'strict' && g.id === 'assassin';
      const reason = notice({ ...seen, watch, passive: g.passive, dc, disadvantaged: distracted });
      senses.push([g.id, seen.distance, seen.view, seen.hears, watch, reason]);
      if (reason && !alarm) detect(ev, g, reason);
      // The first listener in a stable roster, not the best Perception.
      if (seen.hears && !responder) responder = g;
    }
    contacts.push({ ...ev, senses });
    if (alarm || !alerted || !responder || !['west', 'pick', 'swing'].includes(key)) return;
    const feature = key === 'west' ? 'west' : 'lock';
    if (used.has(feature)) {
      // One listener cannot take two actions. The same turn's visible
      // swing can specify which feature made the original sound.
      const waiting = queue.find((v) => v.feature === feature && v.at === at);
      if (
        waiting &&
        key === 'swing' &&
        table !== 'listen' &&
        inspect(
          ev,
          guards.find((x) => x.id === waiting.who),
        ).view
      )
        waiting.aimed = true;
      return;
    }
    // Only a door actually moving in view can focus a look on a landmark.
    // Otherwise the listener can search the room, not pinpoint a creature.
    const aimed = table !== 'listen' && key !== 'pick' && inspect(ev, responder).view;
    const cue = { at, key, feature, who: responder.id, aimed, due: at + 6 };
    signals.push(cue);
    queue.push(cue);
    used.add(feature);
  }
  function respond({ at, point, area, magic, dc }) {
    const spent = new Set();
    while (!alarm && queue.length && queue[0].due <= at) {
      const cue = queue.shift();
      assert.ok(at === cue.due && !spent.has(cue.who));
      spent.add(cue.who);
      const g = guards.find((x) => x.id === cue.who);
      // Only a still-audible activity from this interval supports a
      // hearing check. A noise at another point cannot locate the mover.
      const audible =
        previous && previous.at === at - 6 && previous.point.every((v, i) => v === point[i])
          ? previous.audible
          : null;
      const ev = { at, point, area, dc, magic, audible, key: 'look' };
      const view = inspect(ev, g);
      const direct = cue.aimed && cue.feature === area && view.view && view.visible;
      const canSearch = (view.view && view.visible) || view.hears;
      const die = !direct && canSearch ? face(seed, 'search/' + cue.feature + '/' + g.id, 1, 20) : null;
      const result = direct
        ? 'focused'
        : canSearch && (dc === null || die + g.passive - 10 >= dc)
          ? 'search'
          : null;
      looks.push({ ...ev, cue, ...view, die, mod: g.passive - 10, result });
      if (result) detect(ev, g, result);
    }
    return alarm;
  }
  return {
    commit,
    respond,
    alarmed: () => alarm,
    report: () => structuredClone({ signals, looks, contacts, alarm, pending: queue }),
  };
}
