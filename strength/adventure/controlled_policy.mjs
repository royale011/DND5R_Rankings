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
    // This table announces a hit, not the attack total. Never query whether
    // Shield would turn *this* hit into a miss or how much damage it would deal.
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
