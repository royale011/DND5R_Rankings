// One immutable last offer, only for this pinned caster/menu. The selector
// and payment are still called against the live actor on every real cast.
let previousSpells = new WeakMap();
const checkOffers = process.env.STEADING_CROSSCHECK === 'on';
function spellsAt(i) {
  const m = roster[i],
    a = m.actor,
    access = m.access(),
    snap = m.io.snapshot();
  const old = previousSpells.get(m);
  if (
    old &&
    old.access === access &&
    (old.snap === snap || equalSnapshot(old.snap, snap)) &&
    old.profile === a.p &&
    old.sources === m.sourceInventory &&
    old.window === a.window &&
    old.able === able(a)
  ) {
    if (
      checkOffers &&
      !equalSnapshot(
        old.answers,
        Object.keys(data.spells).filter((n) => BOUND.has(n) && spellReady(i, n)),
      )
    )
      throw Error('changed menu');
    return old.answers;
  }
  const answers = Object.freeze(Object.keys(data.spells).filter((n) => BOUND.has(n) && spellReady(i, n)));
  if (
    !a.p.publication &&
    Object.isFrozen(access) &&
    ['Wizard', 'Rogue', 'Warlock', 'Cleric'].includes(a.p.cls)
  ) {
    previousSpells.set(m, {
      access,
      snap: structuredClone(snap),
      profile: a.p,
      sources: m.sourceInventory,
      window: a.window,
      able: able(a),
      answers,
    });
  }
  return answers;
}
