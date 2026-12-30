// The boost is chosen at the table from observed danger, not the score.
// Concentration belongs to the caster. A new helper does not refresh it.
import assert from 'node:assert/strict';

export function refresh(card, index, grants, engine) {
  const actor = engine.actors[card.proof];
  assert.ok(actor && Number.isInteger(actor.save[2]));
  const check = grants.get(index + '/' + card.proof);
  if (!check) {
    assert.equal(card.omitted.length, 0);
    return { ...card, resist: actor.save[2] };
  }
  const extra = { ...card.access };
  assert.ok(
    card.omitted.length && card.omitted.join('|') === check.grants && actor.prime === check.modifier,
  );
  for (const spell of card.omitted) {
    assert.ok(actor.known.includes(spell) && !Object.hasOwn(extra, spell));
    extra[spell] = check.modifier;
  }
  return { ...card, access: extra, resist: actor.save[2], restored: card.omitted, omitted: [] };
}

export function enhance(session, crew, worker) {
  const policy = session.policy;
  if (!policy || policy === 'restored') return false;
  if (session.strengthEffect && session.strengthEffect.until <= session.now + 6)
    session.strengthEffect = null;
  if (crew.some((z) => z !== worker && z.card.trained.includes('Athletics'))) return false;
  if (session.strengthEffect?.target === worker.id) return true;
  if (policy !== 'proactive' && !session.alerted) return false;
  const actor = crew.find(
    (a) =>
      (policy !== 'noMaterial' || a.card.levels.Psion === 5) &&
      (a !== worker || policy !== 'otherOnly') &&
      session.options(a, 'Enhance Ability', 2).length &&
      (!Object.hasOwn(a.card.access, 'Guidance') ||
        crew.some((c) => c !== a && Object.hasOwn(c.card.access, 'Guidance'))),
  );
  if (!actor || session.limit < session.now + 12) return false;
  const paid = session.cast(actor, 'Enhance Ability', 2);
  assert.ok(paid >= 2);
  session.strengthEffect = { owner: actor.id, target: worker.id, until: session.now + 3600 };
  session.note('strength', actor.id, worker.id, paid);
  return true;
}

export function reacts(session, worker, hit) {
  session.alerted = true;
  const s = session.strengthEffect;
  if (!s || s.owner !== worker.id || s.until <= session.now) return;
  const dc = Math.max(10, Math.min(30, Math.floor(hit / 2)));
  const total = session.roll('enhance-save', worker, 20) + worker.card.resist;
  session.note('check-strength', worker.id, dc, total);
  if (total < dc) session.strengthEffect = null;
}

export function guidance(session, crew) {
  const chosen = crew.find(
    (a) => Object.hasOwn(a.card.access, 'Guidance') && a.id !== session.strengthEffect?.owner,
  );
  if (chosen) return chosen;
  const one = crew.find((a) => Object.hasOwn(a.card.access, 'Guidance'));
  if (one && session.strengthEffect?.owner === one.id)
    throw new Error('one caster cannot supply both effects');
  return one;
}

export function active(session, target) {
  return session.strengthEffect?.target === target.id && session.now < session.strengthEffect.until;
}
