// Only enrolled 2A entities made by giants_turns. Retain one fully copied
// value per actor. Version is calculated from the original unsorted body.
import { isDeepStrictEqual } from 'node:util';
import { npcSnapshot } from './session.mjs';

const flat = (v) => v == null || ['boolean', 'string', 'number'].includes(typeof v);
const equalList = (a, b) => a.length === b.length && a.every((n, i) => Object.is(n, b[i]));
function equalFields(obj, copy) {
  let len = 0;
  for (const k in obj) {
    if (!Object.hasOwn(obj, k)) return false;
    if (copy[len++] !== k || !Object.is(copy[len++], obj[k])) return false;
  }
  return len === copy.length;
}
function equalHeld(map, keys) {
  if (!map) return !keys.length;
  if (map.size * 2 !== keys.length) return false;
  let i = 0;
  for (const [k, v] of map) if (keys[i++] !== k || !Object.is(v, keys[i++])) return false;
  return true;
}
export function watchBody(r, m, actor, build) {
  let last = null;
  const constant = r.id,
    kind = r.kind;
  const audit = process.env.RECHECK_MANIFEST === 'true';
  return () => {
    const saved = last?.row.state;
    if (
      saved &&
      Object.is(saved.sourceRef, m.sourceRef) &&
      flat(m.sourceRef) &&
      last.id === constant &&
      last.kind === kind &&
      Object.is(saved.hp, actor.hp) &&
      saved.dead === !!actor.dead &&
      saved.stable === !!actor.stable &&
      saved.prone === !!actor.prone &&
      Object.is(saved.successes, actor.successes ?? 0) &&
      Object.is(saved.failures, actor.failures ?? 0) &&
      Object.is(saved.temp, actor.temp ?? 0) &&
      Object.is(saved.width, r.width) &&
      Object.is(saved.initiative, r.e.order ?? null) &&
      saved.departed === r.departed &&
      saved.burning === r.burning &&
      Object.is(saved.controlledBy, r.controlledBy ?? null) &&
      Object.is(saved.rider, r.rider ?? null) &&
      equalList(r.xy, saved.point ?? saved.lastLocalPoint) &&
      equalList(r.held, saved.held) &&
      equalHeld(r.heldItems, last.equipment) &&
      equalFields(r.stock, last.stock)
    ) {
      if (audit && !isDeepStrictEqual(last.row, npcSnapshot(build()))) throw Error('different NPC');
      return last.row;
    }
    const row = npcSnapshot(build());
    const equipment = [...(r.heldItems ?? [])].flat();
    const stock = Object.entries(r.stock).flat();
    if (equipment.every(flat) && stock.every(flat)) last = { row, stock, equipment, id: constant, kind };
    else last = null;
    return row;
  };
}
