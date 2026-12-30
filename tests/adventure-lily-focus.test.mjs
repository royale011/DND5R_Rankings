import assert from 'node:assert/strict';
import test from 'node:test';
import { canMaintain, prepareGuidance, wound } from '../strength/adventure/lily_focus.mjs';
import { toolsOnBody } from '../strength/adventure/lily_dispatch.mjs';
import { completed } from '../strength/adventure/lily_window.mjs';
import { entrance } from '../strength/adventure/lily_engagement.mjs';

const actor = (id, k = 'sustain') => ({ id, card: { guidanceMode: k, guideSave: 5, trained: [] } });
const clock = (die = 5) => ({
  now: 0,
  limit: 600,
  roll() {
    return die;
  },
  note() {},
  spend(seconds) {
    this.now += seconds;
  },
});
test('one minute, same caster, same skill target and one concentration', () => {
  const a = actor('0'),
    b = actor('1'),
    c = actor('2'),
    crew = [a, b, c];
  const session = clock(),
    room = {};
  assert.ok(prepareGuidance(session, room, a, b, crew));
  assert.equal(session.now, 6);
  assert.equal(room.guidance.expiry, 66);
  assert.ok(canMaintain(room, a, b, 59));
  assert.ok(!canMaintain(room, a, b, 60));
  assert.ok(!canMaintain(room, a, c, 7));
  assert.ok(!canMaintain(room, c, b, 7));
  assert.ok(prepareGuidance(session, room, a, b, crew));
  assert.equal(session.now, 6);
  assert.ok(prepareGuidance(session, room, a, c, crew));
  assert.equal(session.now, 12);
  assert.ok(!canMaintain(room, a, b, 12));
  wound(session, room, c, 24);
  assert.ok(room.guidance);
  wound(session, room, a, 21);
  assert.ok(room.guidance);
  wound(session, room, a, 22);
  assert.equal(room.guidance, null);
});
test('another ally can act at the same time, but the same action cannot supply both Help and Guidance', () => {
  const a = actor('0', 'cooperate'),
    b = actor('1'),
    crew = [a, b];
  let t = clock();
  assert.ok(prepareGuidance(t, {}, a, b, crew));
  assert.equal(t.now, 0);
  a.card.trained.push('Athletics');
  assert.ok(prepareGuidance(t, {}, a, b, crew));
  assert.equal(t.now, 6);
  assert.ok(prepareGuidance(t, {}, a, a, crew));
  assert.equal(t.now, 12);
  a.card.guidanceMode = 'opportunistic';
  assert.ok(!prepareGuidance(t, {}, a, a, crew));
});
test('a changed bonus must be applied once and never counted as another tool', () => {
  const v = { proof: 'a', stat: [0, 4, 3, -1, 2, -1], skill: [3], levels: { Fighter: 5 } };
  const context = { extra: { a: { athleticFlair: 1 } } };
  const x = toolsOnBody(v, context);
  assert.equal(x.skill[0], 4);
  assert.equal(v.skill[0], 3);
  assert.throws(() => toolsOnBody(x, context));
  assert.ok(!x.lock);
});
test('individual tool training and choice of expertise', () => {
  const card = { proof: 'b', levels: { Rogue: 5 }, skill: [-1, 0, 6], stat: [-1, 3], trained: [] };
  const who = { card: toolsOnBody(card, { extra: { b: { sleight: true, sleightMod: 9 } } }) };
  assert.equal(entrance([who]).value, 9);
  assert.equal(entrance([who], { skill: false }).value, 6);
  assert.equal(entrance([who], { returned: false }).method, 'Athletics');
  who.card.lock.held = false;
  assert.equal(entrance([who]).method, 'Athletics');
});
test('time at the boundary is not a free check, no safe rest is imported into a field window', () => {
  const trace = [
    [118, 'backlash', '3', 0],
    [124, 'destroy', '3', 0],
    [130, 'destroy', '1', 1],
    [3730, 'short-rest'],
    [3736, 'destroy', '2', 2],
  ];
  assert.equal(completed(trace, 100, 24).first, 0);
  assert.equal(completed(trace, 100, 25).lost, 9);
  assert.deepEqual(completed(trace, 100, 6000), { first: 1, all: 0, lost: 10, equal: 6 });
  assert.throws(() => completed([trace[1], trace[1]], 100, 300));
});
