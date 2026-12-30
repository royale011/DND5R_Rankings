// A prearranged check at the cave entrance. Only people standing here and
// the cargo they can actually bring are inputs to the courier's decision.
import assert from 'node:assert/strict';
import { gems } from './harbor.mjs';

export function localOrder({ team, objects, ready }) {
  const owners = gems.map((item) => objects.find((x) => x.id === item)?.holder);
  if (!owners.every((who) => who && team.includes(who) && ready.includes(who))) return [];
  return [...new Set(owners)];
}

export function bindRally(h, group) {
  const { get, at, clock, able, nightAt } = h;
  const people = () => group().map((x) => x.id);
  const trips = [],
    arrivals = [],
    decisions = [];
  let first = null,
    due = null,
    handled = false;
  const crew = () => people().filter((id) => at(id) === 'cove' && !trips.some((t) => t.by === id));
  function view(s) {
    const team = crew(),
      ready = team.filter(able),
      reporter = ready[0];
    const visible = reporter ? s.view(reporter).observation.visible : null;
    if (visible) assert.equal(visible.at, 'cove');
    const objects = (visible?.objects ?? [])
      .filter((x) => gems.includes(x.id) && team.includes(x.holder))
      .map((x) => ({ id: x.id, holder: x.holder }));
    return { team, ready, objects };
  }
  function arrived(s, ids) {
    if (people().length !== 4) return;
    const [caster, passenger] = ids;
    const where = view(s);
    assert.ok(ids.every((id) => where.team.includes(id)));
    const remaining = get()
      .view(caster)
      .observation.own.state.slots.slice(3)
      .reduce((a, b) => a + b, 0);
    const m = h.member(caster);
    const ability = {
      hp: m.actor.hp,
      doors: m.actor.prepared.has('Dimension Door'),
      eye: m.actor.prepared.has('Arcane Eye'),
      maintaining: m.actor.con === 'Arcane Eye',
      message: !!m.access().classCantrips?.includes('Message'),
      clairvoyance: m.actor.prepared.has('Clairvoyance'),
      healingWord: m.actor.prepared.has('Healing Word'),
      recoveryUsed: m.actor.used.has('recovery'),
      slots: [...m.actor.slots],
    };
    const event = { at: clock(), caster, passenger: passenger ?? null, remaining, ability, ...where };
    if (!first) first = event;
    arrivals.push(event);
    due = clock() + 6;
  }
  function dispatch(s) {
    if (h.situation.rescue === 'stay') return;
    if (due === null || trips.length || clock() < due || clock() >= nightAt) return;
    const observed = view(s),
      owners = localOrder(observed);
    const decision = { at: clock(), due, ...observed, owners };
    decisions.push(decision);
    due = null;
    if (!owners.length || (observed.team.length === 4 && owners.length === 1 && owners[0] === 'rogue'))
      return;
    const plans = owners.map((id) =>
      s.view(id).attempts.find((x) => x.adapterId === 'journey' && x.to === 'square'),
    );
    if (!plans.every(Boolean)) return;
    // Do not call the blocking travel helper from an active combat round.
    // Starting a real long-running action leaves the encounter clock alone.
    const session = get();
    for (const [i, by] of owners.entries()) {
      const [q] = session.quotes(by, plans[i]);
      assert.ok(q && q.duration === 7200);
      const id = session.start(q);
      trips.push({
        by,
        id,
        departure: clock(),
        due: clock() + q.duration,
        items: observed.objects.filter((x) => x.holder === by).map((x) => x.id),
      });
    }
  }
  function settle(s) {
    if (h.situation.rescue === 'stay') return false;
    if (!first) return false;
    const session = get();
    if (!trips.length && due !== null && due < nightAt) {
      // Preserve the normal group return when the original carrier and
      // all four travellers are already back.
      const v = view(s),
        now = localOrder(v);
      if (v.team.length === 4 && now.length === 1 && now[0] === 'rogue') return false;
      if (now.length) {
        if (clock() < due) session.advanceTo(due);
        dispatch(s);
      }
    }
    if (!trips.length) return false;
    handled = true;
    const others = crew();
    if (others.length + trips.length === 4 && clock() < nightAt) {
      for (const id of others) {
        const step = s.view(id).attempts.find((x) => x.adapterId === 'journey' && x.to === 'square');
        if (step) session.start(session.quotes(id, step)[0]);
      }
    }
    if (clock() < trips[0].due) session.advanceTo(trips[0].due);
    const offer = (op, ok) => (v) => v.attempts.find((d) => d.adapterId === op && ok(d));
    for (const { by: id } of trips) {
      if (at(id) !== 'square' || (clock() >= nightAt && !session.canDeliver())) continue;
      s.sceneTurn(id, (v) =>
        v.observation.visible.at === 'vane'
          ? null
          : (offer('move', (d) => d.to === 'vane')(v) ?? offer('dash', () => true)(v)),
      );
      if (at(id) === 'vane')
        s.sceneTurn(
          id,
          (v) => offer('install', (d) => d.channel === 'free')(v) ?? offer('install', () => true)(v),
        );
    }
    return true;
  }
  function delivered() {
    if (!handled || !trips.length) return false;
    const events = get().audit();
    return gems.every((item) => {
      const trip = trips.find((t) => t.items.includes(item));
      return (
        trip &&
        events.some(
          (e) =>
            e.actionId === trip.id &&
            e.type === 'completion' &&
            e.at === trip.due &&
            e.changes.some(
              (x) =>
                x.id === item &&
                x.from === 'cove' &&
                x.at === 'square' &&
                x.holder === trip.by &&
                x.oldHolder === trip.by,
            ),
        ) &&
        events.some(
          (e) =>
            e.type === 'completion' &&
            e.actorId === trip.by &&
            e.adapterId === 'install' &&
            e.at >= trip.due &&
            e.changes.some(
              (c) => c.id === item && c.oldHolder === trip.by && c.holder === null && c.at === 'vane',
            ),
        )
      );
    });
  }
  return {
    arrived,
    dispatch,
    settle,
    delivered,
    crew,
    view,
    report: () => structuredClone({ first, trips, arrivals, decisions, handled }),
    get first() {
      return first;
    },
    get sent() {
      return !!trips.length;
    },
  };
}
