// One planning interval belongs to the party. Carry the same ledger across
// requests by different characters, changes of room and re-opened menus.
import assert from 'node:assert/strict';
const hour = 3600;
const nonnegative = (n) => Number.isSafeInteger(n) && n >= 0;
const cited = (s) => typeof s === 'string' && !!s.trim();

export function chooseRefresh(now, asked, opportunity) {
  assert.ok(nonnegative(now) && typeof asked === 'boolean');
  if (asked) return 'already-asked';
  if (!opportunity) return 'no-evidence';
  const {
    source,
    renewsOnShort,
    wantsNew,
    agreed,
    ordinary,
    shelter,
    safeUntil,
    departure,
    finishBy,
    left,
  } = opportunity;
  if (ordinary === true) return 'use-existing-rest';
  if (ordinary !== false || !cited(source) || renewsOnShort !== true) return 'unproved-source';
  if (wantsNew !== true) return 'keep';
  if (agreed !== true) return 'no-agreement';
  if (!cited(shelter) || !nonnegative(safeUntil) || now + hour > safeUntil) return 'no-shelter';
  // A documented absence of a deadline is represented by null. Missing time
  // information is not the same. "left" includes travel and the remaining job.
  if (
    !cited(departure) ||
    !nonnegative(left) ||
    (finishBy !== null && (!nonnegative(finishBy) || now + hour + left > finishBy))
  )
    return 'no-time';
  return 'request';
}

export class RefreshWindow {
  #asked;
  constructor(asked) {
    assert.equal(typeof asked, 'boolean');
    this.#asked = asked;
  }
  get asked() {
    return this.#asked;
  }
  attempt(session, opportunity, pause) {
    const before = session.now;
    const reason = chooseRefresh(before, this.#asked, opportunity);
    if (reason !== 'request') return { reason, seconds: 0, completed: false };
    if (!session.actors.length || !session.actors.every((t) => t.hp >= 1 && !t.dead))
      return { reason: 'ineligible', seconds: 0, completed: false };
    this.#asked = true;
    // Only the real rest engine can confer benefits, including an unwanted new roll.
    const completed = pause('short');
    const seconds = session.now - before;
    assert.ok(
      typeof completed === 'boolean' &&
        nonnegative(seconds) &&
        (completed ? seconds === hour : seconds <= hour),
    );
    return { reason: completed ? 'rested' : 'unfinished', seconds, completed };
  }
}
