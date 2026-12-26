// Reuse the same casting for the selected Athletics checks. This control has
// only one provider. All participants in this branch are in reach with their
// gear. Another concentration effect or a rest lasts beyond this short buff.
export function canMaintain(room, owner, a, now) {
  const c = room.guidance;
  return c && c.caster === owner.id && c.target === a.id && now + 6 < c.expiry;
}

export function prepareGuidance(session, room, caster, a, workers) {
  if (!caster) return false;
  const mode = caster.card.guidanceMode;
  if (mode && canMaintain(room, caster, a, session.now)) {
    session.note('already-guided', caster.id, a.id);
    return true;
  }
  if (mode === 'opportunistic' && caster === a) return false;
  const helper = workers.find((w) => w !== a && w.card.trained.includes('Athletics'));
  const together = mode && mode !== 'sustain' && a !== caster && caster !== helper;
  if (session.now + (together ? 6 : 12) > session.limit) return false;
  if (!together) session.spend(6);
  session.note('guidance', caster.id, a.id);
  if (mode) room.guidance = { caster: caster.id, target: a.id, expiry: session.now + 60 };
  return true;
}

export function wound(session, room, a, hit) {
  const c = room.guidance;
  if (!c || c.caster !== a.id || c.expiry <= session.now) return;
  const dc = Math.min(30, Math.max(10, Math.floor(hit / 2)));
  const total = session.roll('maintain', a, 20) + a.card.guideSave;
  session.note('concentration', a.id, dc, total);
  if (total < dc) room.guidance = null;
}
