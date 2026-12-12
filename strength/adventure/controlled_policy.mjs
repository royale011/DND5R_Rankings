// Only observations enter these policies. In particular, no total from the
// next attack, private DC, damage dice, actual outcome or case key is passed.
export function warning(view) {
  if (view.goal === 'endure a visible weapon') {
    if (view.available.includes('Armor of Agathys') && !view.temp) return ['Armor of Agathys', 'Dodge'];
    if (view.available.includes('Cure Wounds') && view.hp * 2 < view.maxHp) return ['Cure Wounds'];
    return ['Dodge'];
  }
  if (view.goal === 'face a Dexterity hazard') return ['Dodge'];
  if (view.goal === 'keep a spell') return view.concentrating ? [] : ['Bless'];
  if (view.goal === 'support the group') return view.concentrating ? [] : ['Bless'];
  return [];
}

export function react(view) {
  if (view.trigger === 'visible casting with components') return 'Counterspell';
  if (view.trigger === 'Magic Missile targeting') return 'Shield';
  if (view.trigger === 'attack hit') {
    if (view.hasShield && !view.shieldActive) return 'Shield';
    if (view.visible && view.uncannyDodge) return 'Uncanny Dodge';
  }
  return null;
}

export function care(view) {
  if (view.dead) return ['Revivify'];
  if (view.wantStable && view.hp === 0) return ['Spare the Dying', 'First Aid', 'Healing Word'];
  if (view.missing >= 35 && view.hp > 0) return ['Heal', 'Cure Wounds', 'Healing Word'];
  return view.hp === 0 ? ['Healing Word', 'Cure Wounds'] : ['Cure Wounds', 'Healing Word'];
}

// Ordered alternatives for a *public request*, not a table of answers. A
// ticket here is only intent: custody, range, actions and recipients are
// rechecked by the effect. No testimony, sealed text, private stance, contents
// of another inventory, other Actor's preparations or future roll is an input.
export function civilMethods({request, gear, prepared, quiet, refused}) {
  const has = name => gear.includes(name);
  const spell = name => prepared.includes(name);
  switch (request) {
    case 'open lock': return [has("Thieves' Tools") && 'pick', !quiet && spell('Knock') && 'Knock',
      !quiet && has('Chime of Opening') && 'chime'].filter(Boolean);
    case 'obtain testimony': return !refused ? ['ask'] : spell('Suggestion') ? ['Suggestion'] : [];
    case 'read page': return [spell('Comprehend Languages') && 'Comprehend Languages',
      has('Helm of Comprehending Languages') && 'helm'].filter(Boolean);
    case 'interview animal': return [spell('Speak with Animals') && 'Speak with Animals',
      has('Ring of Animal Influence') && 'ring'].filter(Boolean);
    case 'send dispatch': return [spell('Sending') && 'Sending', has('Sending Stones') && 'stone', 'courier'].filter(Boolean);
    case 'exchange mentally': return has('Helm of Telepathy') ? ['telepathy'] : [];
    default: throw Error('unknown civil request');
  }
}
