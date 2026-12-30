// This module belongs to the 2D authority. It never gives an action plan
// information about encounters, a best move, or an unfinished outcome.
import assert from 'node:assert/strict';

export const gems = Object.freeze(['B6-gem', 'B13-gem']);
export const source = '5etools-src/data/adventure/adventure-drde-bts.json#/adventureData/0/data/1/entries/8';
const transport = (id, ctx) => ctx.positions.find((x) => x.id === id);
const loaded = (id, ctx) => transport(id, ctx)?.holder === ctx.actorId && transport(id, ctx)?.at === 'cove';
const leg = (ctx) => ctx.attempt.to === 'square' && transport(ctx.actorId, ctx)?.at === 'cove';

// Called by begin(), after the live quote was rechecked and the actor
// occupied the road action. A promise or a quote does not enter the audit.
export function embark(ctx, night) {
  if (!leg(ctx)) return { ok: true };
  assert.ok(ctx.phase === 'begin' && ctx.startedAt === ctx.now && ctx.now < night);
  return {
    ok: true,
    information: [{ sourceRef: source, kind: 'cove-departure', cargo: gems.filter((id) => loaded(id, ctx)) }],
  };
}

function cargo(event, night) {
  if (
    event.type !== 'begin' ||
    event.adapterId !== 'journey' ||
    event.declaration.to !== 'square' ||
    event.at !== event.startedAt ||
    event.at >= night
  )
    return null;
  const ticket = event.information.find((f) => f.sourceRef === source && f.kind === 'cove-departure');
  if (!ticket) return null;
  assert.ok(
    Array.isArray(ticket.cargo) &&
      ticket.cargo.every((g) => gems.includes(g)) &&
      new Set(ticket.cargo).size === ticket.cargo.length,
  );
  return ticket.cargo;
}

// Return markers are issued only by a journey which actually resolves.
// Session commits them atomically with the actor and carried item transfers.
export function land(ctx, events, night) {
  if (!leg(ctx)) return [];
  const started = events.find((e) => e.actionId === ctx.actionId && e.type === 'begin');
  assert.ok(
    started && started.actorId === ctx.actorId && ctx.startedAt === started.at && ctx.now === started.due,
  );
  const manifest = cargo(started, night);
  assert.ok(manifest);
  return manifest
    .filter((id) => loaded(id, ctx))
    .map((subject) => ({ kind: 'observed', subject, field: 'cove-return', value: 'on-time' }));
}

// At the boundary admit only real in-flight journeys or delivered cargo.
// A cancelled movement must not open a new window. Only this bounded lane
// is implemented here; other methods require their own committed transfers.
export function returning(events, night, active, positions) {
  const passage = new Map(),
    delivered = new Set();
  for (const e of events) {
    const ids = cargo(e, night);
    if (ids) passage.set(e.actionId, { actor: e.actorId, ids });
    if (!passage.has(e.actionId)) continue;
    if (e.type === 'completion') {
      const { actor, ids } = passage.get(e.actionId);
      for (const id of ids)
        if (
          e.changes.some(
            (c) =>
              c.id === id &&
              c.from === 'cove' &&
              c.at === 'square' &&
              c.holder === actor &&
              c.oldHolder === actor,
          )
        )
          delivered.add(id);
    }
    if (['completion', 'interruption', 'failure'].includes(e.type)) passage.delete(e.actionId);
  }
  const allowed = new Set();
  for (const a of active) {
    const transit = passage.get(a.id);
    if (!transit || transit.actor !== a.actorId || a.due < night) continue;
    for (const id of transit.ids) {
      const p = positions.find((x) => x.id === id);
      if (p?.at === 'cove' && p.holder === a.actorId) delivered.add(id);
    }
    allowed.add(a.id);
  }
  return gems.every((id) => delivered.has(id)) ? allowed : null;
}

export function atVillage(position, action) {
  if (!['square', 'vane'].includes(position)) return false;
  switch (action.adapterId) {
    case 'move':
      return position === 'square' && action.to === 'vane';
    case 'dash':
      return position === 'square';
    case 'install':
      return position === 'vane' && gems.includes(action.item);
    case 'give':
      return gems.includes(action.item);
    case 'stow':
      return true;
    default:
      return false;
  }
}
