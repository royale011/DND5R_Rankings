import assert from 'node:assert/strict';
import test from 'node:test';
import { support, charge, carry } from '../strength/adventure/lily_gifts.mjs';

function fixture(style, hero = 'Soulknife', canUse = true) {
  const card = (proof, levels) => ({ proof, levels, access: {}, trained: [] });
  const deck = [
    { ...card('hero', { Rogue: 5 }), lock: { held: true, trained: true, sleight: canUse } },
    card('bard', { Bard: 5 }),
    { ...card('druid', { Druid: 5 }), access: { Guidance: 2 } },
    card('fourth', { Wizard: 5 }),
  ];
  const actors = deck.map((x, j) => ({
    hp: 35,
    card: x,
    id: String(j),
    stock: { wind: 0, song: j === 1 ? 4 : 0 },
    rev: 0,
  }));
  const session = {
    actors,
    now: 0,
    note() {},
    spend(n) {
      this.now += n;
      return true;
    },
    roll(tag, a, d) {
      return d;
    },
  };
  const engine = { actors: { hero: { short: hero }, bard: {}, druid: {}, fourth: {} } };
  const p = support(style, deck, deck, engine);
  return { actors, session, p, task: { who: actors[0], method: 'Tools' } };
}
test('No skill, no Guidance on a bare tool check. Tool proficiency can enable the knack.', () => {
  const { session, p, actors, task } = fixture('pool', 'Soulknife', false);
  p.prepare(session, task, {}, true);
  assert.equal(p.stats.lockGuide, 0);
  assert.equal(p.stats.psiCheck, 1);
  assert.equal(p.test(session, actors[0], 'door', 1, 15), 9);
  assert.equal(p.stats.psiHit, 0);
});
test('A gifted die costs a use when granted. The recipient can save it until the hour elapses.', () => {
  const { session, p, actors, task } = fixture('pool');
  p.prepare(session, task, {}, true);
  assert.equal(session.now, 12);
  assert.equal(actors[1].stock.song, 3);
  assert.equal(p.test(session, actors[0], 'door', 5, 15), 17);
  const item = p.handoff();
  const day = { party: actors.map((a, j) => ({ inspire: j === 1 ? 4 : 0, psi: j === 0 ? 6 : 0 })) };
  charge(day, { benefit: item, snapshot: actors });
  assert.equal(day.party[1].inspire, 3);
  assert.equal(day.party[0].psi, 5);
  assert.equal(p.stats.carried, 1);
  assert.equal(p.stats.spentSong, 0);
  carry(session, item);
  assert.equal(actors[0].inspired, 8);
  assert.equal(actors[0].expires, 3606);
  const gone = { now: 3606, actors: [{ id: '0' }] };
  carry(gone, { ...item, tally: { expired: 0 } });
  assert.equal(gone.actors[0].inspired, undefined);
  assert.throws(() => p.handoff());
});
test('Neither a failed inspiration nor an expired cantrip is rolled on another attempt', () => {
  const { session, p, actors, task } = fixture('repeat', 'Thief');
  p.prepare(session, task, {}, true);
  assert.equal(p.test(session, actors[0], 'door', 1, 15), 13);
  assert.equal(p.test(session, actors[0], 'door', 1, 15), 5);
  session.now += 60;
  assert.equal(p.test(session, actors[0], 'door', 1, 15), 1);
  assert.equal(p.stats.spentSong, 1);
  assert.equal(p.stats.songHit, 0);
  assert.equal(p.stats.guideRoll, 2);
  assert.equal(p.handoff().bard, null);
});
test('No vocal opening, no new cast', () => {
  const { session, p, task } = fixture('skill');
  p.prepare(session, task, {}, false);
  assert.equal(session.now, 0);
  assert.equal(p.stats.spell, 0);
});
