// A project control, not a class. Keep the existing seat, equipment, clock,
// movement, recovery and Actor. There is no casting or class authority.
import { Actor, prepareProfiles } from './native.mjs';
import { bindCastingActor, bindCastingIO } from './casting_inventory.mjs';
import { bindMartialResources } from './martial_resources.mjs';
import { check } from './live_actor.mjs';

export function referenceRow(member, sel) {
  check(
    member.id === 'warlock' &&
      !member.grants &&
      !member.interventionHistory &&
      !member.cunningHistory &&
      !member.scribing,
    'invalid ordinary seat',
  );
  check(
    sel.identity === 'Ref' &&
      sel.level === 10 &&
      sel.profile.cls === 'Ref' &&
      !sel.profile.known.length &&
      !sel.profile.trained.length &&
      !sel.martial.resources.length,
    'unreviewed reference',
  );
  return { member: { ...member }, sel, reference: true, sourceInventory: Object.freeze([]) };
}

export function bindReference(r, world, authority) {
  const {
    member: { id, inventory, lastLongRestFinished },
    sel,
    sourceInventory,
  } = r;
  const [p] = prepareProfiles([{ ...structuredClone(sel.profile), adventureActorId: id }], world);
  world.adventurePrepared[id] = { prepared: [], arcanum: [] };
  const actor = new Actor(p, world, 0, 0, 'original');
  bindCastingActor(inventory, actor);
  const { io } = bindMartialResources({ ...authority, actor, sel, inventory });
  r.actor = actor;
  r.io = io;
  const { snapshot, enumerate, commit, plan } = io;
  const visible = Object.freeze({ snapshot, enumerate, commit, plan });
  bindCastingIO(inventory, actor, visible);
  const empty = Object.freeze([]);
  const access = Object.freeze({
    cls: p.cls,
    level: p.level,
    prepared: empty,
    ordinaryPrepared: empty,
    arcanum: empty,
    grants: empty,
  });
  return Object.freeze({
    id,
    identity: sel.identity,
    actor,
    io: visible,
    access: () => access,
    sourceInventory,
    selection: sel.sourceId,
    lastLongRestFinished,
  });
}
