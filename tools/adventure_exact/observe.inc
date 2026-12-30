// Visibility may be reused only while the facts of the same room agree.
// Knowledge, actual death and timestamps are updated on every call.
const readCover = coverReader(creatureCover);
const allRows = [...pcs, ...rows],
  groups = forceIds.map((ids) => ids.map((id) => byId.get(id)));
const geometryKeys = [],
  sets = new Map();
function observation() {
  let count = 0,
    changed = false;
  const add = (value) => {
    if (!Object.is(geometryKeys[count], value)) {
      geometryKeys[count] = value;
      changed = true;
    }
    count++;
  };
  const point = (q) => {
    add(q?.[0]);
    add(q?.[1]);
    add(q?.[2]);
  };
  add(doors.get('front-gate').open);
  add(clock() < EPOCH + 1800);
  add(sourceKey("Devil's Sight"));
  for (const r of allRows) {
    add(r);
    point(r.xy);
    add(r.area);
    add(r.kind);
    add(r.width);
    add(r.bodyWidth);
    add(r.size);
    add(r.surface);
    add(r.height);
    add(r.actor.prone);
    add(r.departed);
    if (r.pc !== undefined) {
      add(r.actor.hp > 0);
      add(r.actor.dead);
      add(r.sleep);
    }
  }
  for (const r of rows)
    for (const item of r.items) {
      if (
        (item.name === 'Torch' || item.name === 'Hooded Lantern') &&
        item.litAt !== null &&
        clock() < item.until &&
        (item.held || item.point)
      ) {
        add(r);
        add(item.name);
        add(item.held);
        point(item.held ? r.xy : item.point);
      }
    }
  add('spells');
  for (const e of effects.current('Light')) {
    const owner = stock.inventory?.lightHolder(e.itemId),
      holder = owner && byId.get(owner);
    add(e.itemId);
    add(holder);
    point(holder?.xy ?? ground.get(e.itemId));
  }
  add('hidden');
  for (const e of effects.current('Invisibility')) {
    add(e);
    for (const target of e.targets) add(target);
  }
  if (!changed && geometryKeys.length === count) return sets;
  geometryKeys.length = count;
  const cover = readCover(bodies()),
    light = byTarget(illuminated);
  sets.clear();
  for (const p of pcs)
    if (p.actor.hp > 0 && !p.actor.dead) {
      const targets = rows.filter((r) => visible(p, r, cover, light));
      sets.set(p, { targets, whole: groups.map((g) => g.every((r) => targets.includes(r))) });
    }
  return sets;
}
function observe() {
  for (const [p, { targets, whole }] of observation()) {
    const k = knowledge.get(p.id);
    k.places.add(p.node);
    if (['secret', 'treasure'].includes(p.area)) k.search.add('entered-secret-route');
    for (let i = 0; i < 2; i++) {
      if (whole[i]) k.formations.add(i + 1);
      if (groups[i].every((r) => k.actions.get(r.id)?.dead === true)) k.halted.add('force' + (i + 1));
    }
    for (const r of targets) {
      k.seen.add(r.id);
      k.actions.set(r.id, {
        at: clock(),
        stupor: hypnotized(r),
        down: r.actor.hp === 0,
        dead: r.actor.dead,
        action: r.lastAction ?? null,
      });
    }
  }
}
