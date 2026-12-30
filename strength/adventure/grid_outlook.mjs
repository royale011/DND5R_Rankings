// Each check starts from the identical post-theft snapshot. No subsequent
// pursuit or score is inferred from hearing the initial conversation.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';

const ids = ['Wizard', 'Bard', 'Sorcerer', 'Rogue'];
const heard = (h, key) =>
  ids.filter((id) =>
    h
      .seat(id)
      .view()
      .facts.some((f) => f.subject === key),
  );
function play(h, id, adapterId, to) {
  const s = h.seat(id),
    before = h.now();
  const q = s.quote({ adapterId, ...(to ? { to } : {}) });
  const { due } = s.start(q);
  h.advance(due);
  return due - before;
}
async function exercise(folder, mode) {
  const load = (name) => import(pathToFileURL(folder + '/adventure/outlook' + name + '.mjs'));
  const { openOutlook } = await load('');
  const { nextOutlookAction } = await load('_policy');
  const h = openOutlook();
  const witnesses = heard(h, 'witnesses');
  assert.deepEqual(witnesses, mode === 'legacy' ? ['Bard', 'Sorcerer'] : ids);
  assert.deepEqual(heard(h, 'Malaina-secret'), []);
  const quiet = openOutlook({ deaf: ['Wizard'], unsharedLanguage: ['Rogue'] });
  assert.deepEqual(heard(quiet, 'witnesses'), ['Bard', 'Sorcerer']);
  // A deaf character may speak. Check the recipients of the answer.
  play(quiet, 'Wizard', 'ask');
  quiet.advance(14);
  assert.deepEqual(heard(quiet, 'Malaina-secret'), ['Bard', 'Sorcerer']);
  assert.throws(() => quiet.seat('Rogue').quote({ adapterId: 'ask' }));
  play(h, 'Bard', 'ask');
  play(h, 'Wizard', 'step', [0, 0]);
  play(h, 'Wizard', 'cross');
  play(h, 'Wizard', 'land');
  h.advance(15);
  const listeners = heard(h, 'Malaina-secret');
  assert.deepEqual(listeners, ['Bard', 'Sorcerer', 'Rogue']);
  const p = openOutlook();
  const move = (to) => play(p, 'Wizard', 'step', to);
  const seat = p.seat('Wizard');
  const quote = (to) => seat.quote({ adapterId: 'step', to });
  if (mode === 'legacy') {
    assert.throws(() => quote([0, -1]));
    return { mode, witnesses, listeners };
  }
  assert.throws(() => quote([-2, 1])); // no shortcut through Malaina and another actor
  assert.ok(!seat.view().legalSteps.some(([x, y]) => x === -2 && y === 1));
  const first = move([0, -1]);
  const ask = nextOutlookAction(seat.view(), { ask: true });
  assert.equal(ask.adapterId, 'ask');
  assert.ok(seat.quote(ask)); // (2,1), audible under both rules
  const second = move([-1, -2]);
  assert.deepEqual([first, second], [1, mode === 'square' ? 1 : 2]);
  const fresh = openOutlook();
  play(fresh, 'Wizard', 'step', [0, -1]);
  fresh.advance(fresh.now() + 6);
  assert.equal(play(fresh, 'Wizard', 'step', [-1, -2]), 1);
  const check = openOutlook();
  play(check, 'Wizard', 'step', [0, 0]);
  play(check, 'Wizard', 'cross');
  play(check, 'Wizard', 'land');
  // One side of a diagonal off the narrow shelf is empty space.
  assert.throws(() => check.seat('Wizard').quote({ adapterId: 'step', to: [-1, 1] }));
  assert.deepEqual(check.seat('Wizard').view().legalSteps, [[0, 1]]);
  return { mode, witnesses, listeners, first, second };
}
const output = [];
for (const [i, folder] of process.argv.slice(2).entries())
  output.push(await exercise(folder, ['legacy', 'square', 'alternating'][i]));
assert.equal(output.length, 3);
console.log(JSON.stringify(output));
