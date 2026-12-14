import test from 'node:test';
import assert from 'node:assert/strict';
import { grid, modes } from '../strength/adventure/grid_geometry.mjs';
import { space, PAD, mount, footprint } from '../strength/adventure/contest_space.mjs';
import { contest, won, dragonDead, stream, initiative } from '../strength/adventure/contest_rounds.mjs';
import { keepsReturn, retreat } from '../strength/adventure/contest_actions.mjs';
import { order } from '../strength/adventure/reach_contact.mjs';

const seed = 9146374;
function hero(id, dex = 3) {
  return {
    id,
    actor: {
      p: { stat: [1, dex, 2, 1, 2, 0], ac: 15, hp: 64, save: [1, dex, 2, 1, 2, 0], cls: 'Guide' },
      hp: 64,
      temp: 0,
      slots: [],
      dead: false,
    },
  };
}
function mock() {
  const crew = { pilot: hero('wizard'), guide: hero('rogue') };
  const entry = { rolls: order(seed, 'wizard', { wizard: 3, rogue: 3 }) };
  return contest({ seed, rule: grid(), crew, entry, focus: 'nearest', offTurn: () => false });
}
test('killing the leader and clearing the room are separate', () => {
  const b = mock();
  assert.equal(won(b.foes), false);
  assert.equal(dragonDead(b.foes), false);
  b.harm(b.boss, 195, 'fixture');
  assert.equal(dragonDead(b.foes), true);
  assert.equal(won(b.foes), false);
  assert.equal(won([b.boss]), false);
  for (const v of b.foes.slice(1)) b.harm(v, 22, 'fixture');
  assert.ok(won(b.foes));
  assert.throws(() => b.harm(b.boss, 1, 'fixture'));
  assert.deepEqual(b.reveal().defeated, ['Sablewing', 'mantle-0', 'mantle-1', 'mantle-2']);
});
test('reserve the last eligible slot, including when only a higher slot remains', () => {
  assert.ok(!keepsReturn([3, 3, 1, 0, 1], 5));
  assert.ok(!keepsReturn([4, 3, 3, 1, 0], 4));
  assert.ok(keepsReturn([4, 3, 3, 0, 2], 5));
  assert.ok(keepsReturn([1, 1, 1, 0, 1], 2));
});
test('combat decision uses ally condition, cargo and predeclared policy', () => {
  const ally = { hp: 32, max: 64, actor: { slots: [4, 2] } };
  assert.equal(retreat('clear', [ally], false), false);
  assert.equal(retreat('escape', [ally], false), true);
  assert.equal(retreat('recover', [ally], false), true);
  ally.hp = 33;
  assert.equal(retreat('recover', [ally], false), false);
  assert.equal(retreat('recover', [ally], true), true);
  assert.ok(retreat('recover', [ally, { hp: 0 }], false));
  assert.throws(() => retreat('pick-after-outcome', [ally], false));
});
test('extra teammates do not reroll the earlier initiative', () => {
  const crew = { pilot: hero('wizard'), guide: hero('rogue') };
  const entry = { rolls: order(seed, 'wizard', { wizard: 3, rogue: 3 }) };
  const pair = initiative(seed, entry, crew);
  const team = initiative(seed, entry, { ...crew, second: hero('warlock', 2), guard: hero('cleric', 2) });
  assert.deepEqual(
    team.filter((v) => v.index < 4),
    pair,
  );
  assert.equal(team.length, 6);
  assert.equal(team.find((v) => v.role === 'Darkmantles').mod, 3);
  assert.equal(team.find((v) => v.role === 'Sablewing').mod, 12);
});
test('separate rolls for new actions preserve matched checks', () => {
  const a = stream(seed),
    b = stream(seed);
  a('extra action', 8);
  for (let i = 0; i < 6; i++) assert.equal(a('shared action', 20), b('shared action', 20));
});
test('a form is removed when the caster loses concentration', () => {
  const b = mock();
  const subject = b.by('rogue'),
    payer = b.by('wizard');
  subject.form = 'ape';
  subject.source = payer.id;
  subject.actor.temp = 168;
  payer.actor.con = 'Polymorph';
  b.release();
  assert.equal(subject.ac, 12);
  payer.actor.con = '';
  b.release();
  assert.equal(subject.actor.temp, 0);
  assert.equal(subject.hp, 64);
  assert.equal(subject.ac, 15);
});
for (const mode of modes) {
  test(mode + ' prices each flight against occupied cells and stops before overspending', () => {
    const rule = grid(mode),
      map = space(rule);
    const dragon = { id: 'Sablewing', point: mount, hp: 195 },
      pilot = { id: 'p', point: PAD.pilot, hp: 73, pc: true, sheltered: true };
    assert.equal(map.distance(dragon, pilot), mode === 'square' ? 55 : 75);
    assert.ok(map.screens(dragon, pilot) && map.screens(pilot, dragon));
    const path = map.advance(dragon, pilot, [dragon, pilot], 80, 10, true);
    assert.equal(rule.walk(path.cells).feet, path.feet);
    assert.ok(path.feet <= 80 && map.distance(dragon, pilot) <= 10 && !map.screens(pilot, dragon));
    assert.ok(!map.valid(dragon, pilot.point, [pilot]));
    const ray = map.ray(dragon, pilot, 60);
    assert.ok(map.lineHits(ray, pilot));
    assert.ok(ray.cells.every((p) => rule.distance(ray.start, p) <= 60));
  });
  test(mode + ' pays for two non-overlapping landings, even after a size change', () => {
    const rule = grid(mode);
    const cells = [PAD.pilot, PAD.guide, PAD.second, ...footprint({ form: 'ape', point: PAD.guard })];
    assert.equal(new Set(cells.map(String)).size, 12);
    assert.equal(rule.distance(PAD.second, PAD.guard), 5);
    assert.equal(rule.distance(PAD.pilot, PAD.guide), 5);
  });
}
