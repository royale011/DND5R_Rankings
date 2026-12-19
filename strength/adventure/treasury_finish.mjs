// Continue the very same Session. There is no return-to-town operation
// between the Guide's first delivery and any subsequent scouting.
import assert from 'node:assert/strict';
import { way, hearing, anchor } from './treasury_track.mjs';

export function afterFirst(game, first, world, policy) {
  const caster = 'wizard',
    courier = 'warlock',
    guide = 'rogue';
  const member = (id) => game.party.actors.find((m) => m.id === id).actor;
  const where = (id) => game.session.position(id).at;
  const begin = game.session.audit().length;
  const find = (v, k, ok = () => true) => v.attempts.find((e) => e.adapterId === k && ok(e));
  const instant = (id, k, test) => {
    // Budget a separate six seconds for each statement. Don't start it
    // during the speaker's own last movement or scouting turn.
    game.session.advanceTo(Math.max(game.session.now, game.session.nextOwnTurnAt(id)));
    const v = find(game.view(id), k, test);
    if (!v) return false;
    game.execute(id, v);
    return true;
  };
  function use(id, k, match) {
    let did = false;
    game.sceneTurn(id, (v) => {
      if (did) return null;
      const opt = find(v, k, match);
      if (opt) did = true;
      return opt;
    });
    return did;
  }
  const study = {
    prepared: member(caster).prepared.has('Arcane Eye'),
    before: [...member(caster).slots],
    bardBefore: [...member(courier).slots],
    start: game.session.now,
  };
  const end = (stage) => {
    const log = game.session.audit().slice(begin);
    const details = game.result().coveDay;
    assert.deepEqual(game.session.assessment().executionFaults, []);
    return {
      ...study,
      stage,
      end: game.session.now,
      eye: details.eye,
      relay: details.relay,
      casterSlots: [...member(caster).slots],
      bardSlots: [...member(courier).slots],
      places: [caster, 'cleric', courier, guide, 'B6-gem', 'B13-gem'].map((id) => [
        id,
        where(id),
        game.session.position(id).holder,
      ]),
      jumps: log
        .filter((t) => t.type === 'completion')
        .flatMap((t) => (t.information ?? []).filter((e) => e?.outcome && e?.offset)),
      actions: log
        .filter((t) => t.type === 'completion' && [caster, guide, courier].includes(t.actorId))
        .map((t) => [
          t.actorId,
          t.actionId,
          t.adapterId,
          t.channel,
          t.startedAt,
          t.at,
          t.declaration.to ?? null,
          t.declaration.companion ?? null,
          t.declaration.rank ?? null,
          t.declaration.item ?? null,
          t.declaration.target ?? null,
        ]),
      charges: log
        .filter((t) => t.type === 'payment')
        .map((t) => [
          t.actorId,
          t.actionId,
          t.at,
          t.accepted,
          t.before[t.actorId].state.slots,
          t.after[t.actorId].state.slots,
        ]),
    };
  };
  if (first.stop !== 'returned') return end('not-back');
  if (study.prepared) assert.ok(instant(guide, 'describe-return-route'));
  assert.ok(
    use(guide, 'give', (d) => d.item === 'B6-gem' && d.target === 'cleric' && d.channel === 'free'),
  );
  assert.equal(game.session.position('B6-gem').holder, 'cleric');
  if (!study.prepared) return end('no-eye');
  if (policy.far)
    for (const place of way.slice(1)) assert.ok(use(caster, 'move', (d) => d.to === place));
  if (!use(caster, 'cast:Arcane Eye')) return end('unavailable');
  study.voice = hearing(world.seed, where(caster), 'eye');
  if (study.voice.heard) return end('voice');
  if (policy.far)
    for (const place of [...way].reverse().slice(1))
      assert.ok(use(caster, 'move', (d) => d.to === place));
  for (let i = 0; i < 96; i++) {
    const sight = game.view(caster).observation.visible.coveDay.eye;
    if (sight.picture) break;
    if (!sight.active) return end('sensor-stop');
    assert.ok(use(caster, 'guide-eye', (d) => d.record === (i !== policy.skip)));
  }
  assert.ok(game.view(caster).observation.visible.coveDay.eye.picture);
  if (!instant(caster, 'explain-course')) return end('no-course');
  const note = game.view(courier).observation.visible.coveDay.survey;
  assert.equal(note.origin, 'cove');
  study.anchors = (policy.far ? way : ['cove']).map((site) => anchor(note.feet, site));
  const site = study.anchors.findLast((a) => a.feet <= 500).place;
  for (const target of way.slice(1, way.indexOf(site) + 1))
    for (const id of [courier, guide]) assert.ok(use(id, 'move', (d) => d.to === target));
  assert.equal(where(courier), site);
  if (!instant(guide, 'offer-passage', (d) => d.to === courier)) return end('no-agreement');
  if (
    !use(
      courier,
      'cast:Dimension Door',
      (d) => d.rank === 4 && d.to === 'B13-entry' && d.companion === guide,
    )
  )
    return end('no-jump');
  study.departure = hearing(world.seed, site, 'door');
  assert.ok(where(guide) === where(courier) && where(guide) === 'B13-entry');
  return end('arrived');
}
