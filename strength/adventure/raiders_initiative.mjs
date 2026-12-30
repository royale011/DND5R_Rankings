// Only for the open-street 2A encounter. Split forces with separate
// assignments remain separate units even when they share a stat block.
import assert from 'node:assert/strict';

export function unitFor(actor, variant) {
  assert.ok(['individual', 'units', 'type'].includes(variant));
  const {group:section, kind, id} = actor;
  assert.ok(id && kind);
  if (variant === 'individual') return id;
  if (variant === 'type') return kind;
  if (kind === 'Magmin') {
    assert.ok(['western-tent', 'eastern-tent'].includes(actor.building));
    return actor.building;
  }
  if (kind === 'Commoner') {
    assert.ok(['north', 'south'].includes(section));
    return section;
  }
  return kind;
}

export function makeOrder(variant, roster, evidence) {
  const table = new Map();
  return (ix, die) => {
    const r = roster[ix];
    assert.ok(r && !r.m.initEdge && r.e.ownerPC === undefined && r.e.controlledBy === undefined);
    const key = unitFor(r, variant);
    const leader = table.get(key);
    let group;
    if (!leader) {
      group = {source: r.id, face: die.die(20), mod:r.m.init};
      table.set(key, group);
    } else {
      // Reserve the old address to keep every other unit's draw the same.
      // The unused word is never turned into an initiative check.
      die.uniform();
      group=leader;
      assert.equal(group.mod,r.m.init);
    }
    evidence.push({id:r.id, unit:key, ...group});
    return group.face+group.mod;
  };
}
