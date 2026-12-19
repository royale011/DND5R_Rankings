// A bounded follow-up for a second, personal cue. There is no clock while
// idle, no whispered position transfer and no target supplied by the Guide.
import assert from 'node:assert/strict';
import { route, segment, guideStep, vault, west, equal } from './treasury_floor.mjs';
import { face } from './cove_attention.mjs';

export function notify(log) {
  const sound = log.contacts.at(-1);
  if (!sound || sound.key !== 'swing' || log.alarm) return null;
  const check = log.looks.find((q) => q.cue.feature === 'lock');
  if (
    !check ||
    check.cue.key !== 'pick' ||
    check.result ||
    check.at > sound.at ||
    check.cue.at >= sound.at
  )
    return null;
  const heard = (event) => event.senses.filter((q) => q[3]).map((q) => q[0]);
  const click = log.contacts.find((e) => e.key === 'pick' && e.at === check.cue.at);
  assert.ok(click);
  const before = heard(click),
    now = heard(sound);
  const eligible = now.filter((id) => before.includes(id));
  if (!eligible.length) return null;
  return { when: sound.at, prior: click.at, search: check.at, before, now, eligible };
}

export function investigate({ mode, guards, rule, seed }) {
  const { floor, speed, delay, staff } = mode;
  assert.ok(
    ['around', 'climb', 'clear'].includes(floor) &&
      ['walk', 'rush', 'stay'].includes(speed) &&
      [0, 6].includes(delay) &&
      ['one', 'pair'].includes(staff),
  );
  let cue = null,
    alarm = null,
    contact = null;
  const assignments = [],
    turns = [],
    decisions = [];
  const unit = (name) => guards.find((g) => g.id === name);
  const positions = () => guards.map((g) => g.point);
  function offer(log) {
    if (cue) return;
    cue = notify(log);
    if (!cue || speed === 'stay') return;
    const count = staff === 'one' ? 1 : 2;
    for (const id of cue.eligible.slice(0, count)) {
      const role = assignments.length ? 'exit' : 'inspect';
      assignments.push({
        id,
        role,
        origin: [...unit(id).point],
        state: 'out',
        due: cue.when + 6 + delay,
      });
    }
  }
  function interview(guard, hero, last) {
    const { at, dc, point, magic } = hero;
    // A sound at the current position had to reach this listener when
    // emitted. Walking closer later does not make the old noise audible.
    const hears = !!(
      last &&
      last.at === at - 6 &&
      ['step', 'lift'].includes(last.key) &&
      equal(last.point, point) &&
      rule.distance(guard.point, point) <= last.audible &&
      last.senses.some((z) => z[0] === guard.id && z[3])
    );
    const sees = !magic && point[0] >= 305 && point[1] === 230;
    const dice = [];
    if (hears || sees) {
      const key = 'inspect/vault/' + guard.id;
      dice.push(face(seed, key, 1, 20));
      if (!hears) dice.push(face(seed, key, 2, 20));
    }
    const found = !!dice.length && Math.min(...dice) + guard.passive - 10 >= dc;
    return { dc, hears, sees, dice, found };
  }
  function begin(hero, last) {
    if (!cue) return;
    for (const job of assignments) {
      if (job.state === 'home' || job.state === 'post' || hero.at < job.due) continue;
      assert.equal(job.due, hero.at);
      const g = unit(job.id);
      const here = [...g.point],
        returning = job.state === 'back';
      const target = returning ? job.origin : job.role === 'exit' ? west : vault;
      const friends = guards.filter((z) => z.id !== job.id).map((z) => z.point);
      // Public terrain and allies only. No access to the hidden mover.
      const plan = route(rule, here, target, { floor });
      assert.ok(plan);
      let section = segment(rule, plan, 30, floor, friends);
      const dash = !returning && speed === 'rush' && !equal(section.cells.at(-1), target);
      if (dash) section = segment(rule, plan, 60, floor, friends);
      const row = {
        id: job.id,
        at: hero.at,
        from: here,
        to: target,
        phase: job.state,
        hero: hero.point,
        cells: section.cells,
        feet: section.feet,
        action: dash ? 'dash' : null,
      };
      turns.push(row);
      // If they would meet, stop BEFORE crossing the occupied square.
      const hit = section.cells.findIndex((z) => equal(z, hero.point));
      if (hit >= 0) {
        assert.ok(hit > 0);
        const walk = segment(rule, section.cells.slice(0, hit), dash ? 60 : 30, floor, friends);
        row.cells = walk.cells;
        row.feet = walk.feet;
        g.point = walk.cells.at(-1);
        contact = { at: hero.at, who: g.id, point: hero.point };
        return;
      }
      g.point = section.cells.at(-1);
      assert.ok(!friends.some((p) => equal(p, g.point)));
      job.due += 6;
      if (!equal(g.point, target)) continue;
      if (returning) {
        job.state = 'home';
        continue;
      }
      if (job.role === 'exit') {
        job.state = 'post';
        continue;
      }
      if (dash) continue;
      row.action = 'search';
      row.check = interview(g, hero, last);
      if (row.check.found) {
        alarm = { at: hero.at, who: g.id, point: hero.point };
        return;
      }
      job.state = 'back';
    }
  }
  let stoppedAtExit = false;
  function choose({ t, position, ordinary, path, carry, wait }) {
    if (!assignments.length || position[0] < west[0] || equal(position, west)) return ordinary;
    const people = positions();
    const inside = position[0] > vault[0];
    // The open door reveals the threshold from inside. The full aisle
    // is only available once the Guide is out of the side chamber.
    const visible = inside
      ? people.filter((q) => q[0] >= 300 && q[1] === 230)
      : people.filter((q) => !equal(q, west) || equal(ordinary, west));
    stoppedAtExit = visible.some((q) => equal(q, west)) && equal(ordinary, west);
    if (stoppedAtExit) {
      decisions.push({ at: t, from: position, ordinary, next: null, visible });
      return null;
    }
    const ahead = inside ? [...path].filter((q) => q[0] >= 300 && q[1] === 230) : path;
    const held = visible.some((q) => equal(q, ordinary));
    let next = ordinary;
    if (inside && position[0] === 310 && visible.length) next = null;
    else if (!inside) next = wait && held ? null : guideStep(rule, position, ahead, visible, carry);
    if (next && visible.some((p) => equal(p, next))) next = null;
    if (next === null || !equal(next, ordinary)) {
      decisions.push({ at: t, from: position, ordinary, next, visible });
    }
    return next;
  }
  return {
    offer,
    begin,
    choose,
    alarm: () => alarm,
    contact: () => contact,
    posted: () => stoppedAtExit,
    occupied: (p) => positions().some((q) => equal(q, p)),
    report: () => structuredClone({ cue, assignments, turns, decisions, alarm, contact }),
  };
}
