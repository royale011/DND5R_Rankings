import assert from 'node:assert/strict';
import { clear } from './dens_board.mjs';
import { grip } from './grasp_action.mjs';
import { B, W, stone, home, pile, places } from './vigil_knowledge.mjs';

const east = [155, 110, 0],
  west = [145, 110, 0];
// No map, turn order, current occupants, target choice, or outcome is
// available to this function. Depart from the east default only on evidence.
export function place(rule, dest, at, message) {
  if (!message || dest !== pile) return 'east';
  assert.deepEqual(Object.keys(message).sort(), [
    'expires',
    'from',
    'hand',
    'observed',
    'received',
    'recipient',
    'source',
  ]);
  if (
    message.from !== W ||
    message.recipient !== B ||
    !message.source ||
    message.observed > message.received ||
    message.received > at ||
    at - message.observed > 12 ||
    at >= message.expires
  )
    return 'east';
  return rule.distance(east, message.hand) > 5 && rule.distance(west, message.hand) <= 5
    ? 'west'
    : 'east';
}
export function report(h, b, defender, transaction) {
  const note = h.day.watch.report(),
    eye = note.sensor,
    picture = note.picture;
  const wizard = h.member(W).actor;
  const now = h.clock();
  const available = !!(
    eye &&
    eye.status === 'watching' &&
    picture &&
    picture.to === 'B13-entry' &&
    eye.until > now &&
    wizard.con === 'Arcane Eye' &&
    h.able(W) &&
    h.at(W) === home
  );
  const base = { at: now, source: eye?.id ?? null, picture: picture?.id ?? null, available };
  if (!available) return { ...base, reason: 'inactive', message: null };
  const origin = places['B13-entry'][0],
    hand = grip(b, defender.truth());
  const visible = (p) =>
    h.rule.distance(origin, p) <= 30 && clear(origin, p) && !b.dark(origin) && !b.dark(p);
  if (
    !b.boss.guarding ||
    !h.holder(stone)?.startsWith('vigil-custody/') ||
    !visible(hand) ||
    !visible(east) ||
    !visible(west) ||
    defender.location() !== pile
  )
    return { ...base, reason: 'no-view', message: null };
  // The conversation has a real six-second receipt and requires both actors.
  const share = h.situation.news === 'share' && h.at(B) === home && h.able(B);
  const message = share
    ? {
        from: W,
        recipient: B,
        observed: now,
        received: now,
        expires: eye.until,
        source: transaction,
        hand,
      }
    : null;
  return { ...base, reason: share ? 'shared' : 'withheld', message };
}
export function passenger(rule, dest, when, message) {
  if (dest !== pile) return places[dest];
  return [places[pile][0], place(rule, dest, when, message) === 'west' ? west : east];
}
