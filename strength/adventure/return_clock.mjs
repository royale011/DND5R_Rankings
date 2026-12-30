// The original trial still stops at nightfall. In an independent replay,
// follow items, not merely people, to distinguish each interpretation.
import assert from 'node:assert/strict';

export function inspectReturn({ starts, end, party, installed, nightAt, hash }) {
  const cutoff = 61200;
  const gems = ['B6-gem', 'B13-gem'];
  const early = starts.filter((e) => e.at < cutoff).map((e) => [e.at, e.actorId, e.declaration]);
  const stamped = end.filter((e) => e.at < cutoff).map((e) => [e.at, e.actorId, e.declaration, e.changes]);
  const road = starts.filter(
    (e) =>
      e.adapterId === 'journey' &&
      e.declaration.to === 'square' &&
      e.at > (end.find((c) => c.adapterId === 'take' && c.declaration.item === 'B6-gem')?.at ?? Infinity),
  );
  const leaving = road[0]?.at ?? null;
  if (road.length) {
    assert.deepEqual(road.map((e) => e.actorId).sort(), party);
    assert.ok(road.every((e) => e.at === leaving));
  }
  const items = gems.map((id, i) => {
    const receipt = [];
    let holder = null,
      place = i ? 'B13-hoard' : 'B6-room',
      picked = null,
      cove = null,
      home = null,
      mounted = null;
    for (const [index, e] of end.entries()) {
      for (const change of e.changes.filter((x) => x.id === id)) {
        assert.equal(change.oldHolder, holder);
        assert.equal(change.from, place);
        holder = change.holder;
        place = change.at;
        receipt.push([index, e.at, e.adapterId, place, holder]);
        if (e.adapterId === 'take') {
          assert.equal(picked, null);
          assert.ok(holder === e.actorId && party.includes(holder));
          picked = e.at;
        }
        if (place === 'cove' && holder) cove = e.at;
        if (place === 'square' && holder) {
          assert.ok(
            cove !== null &&
              cove <= leaving &&
              e.adapterId === 'journey' &&
              e.startedAt === leaving &&
              e.at === leaving + 7200,
          );
          home = e.at;
        }
        if (e.adapterId === 'install') {
          assert.ok(home !== null && place === 'vane' && holder === null && mounted === null);
          mounted = e.at;
        } else assert.ok(party.includes(holder));
      }
    }
    assert.equal(mounted, installed[i]);
    return { picked, cove, home, mounted, receipt };
  });
  return { items, leaving, nightAt, firstActions: hash(early), firstTransfers: hash(stamped) };
}
