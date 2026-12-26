import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { agreement, assist, act, leaveAfter } from '../strength/adventure/table_policy.mjs';
import { sequence } from '../strength/adventure/draw_strike.mjs';
import { attach, scoped, windowOf, ledger } from '../strength/adventure/draw_scopes.mjs';
import { jobs } from '../strength/adventure/draw_jobs.mjs';
import { stream } from '../strength/adventure/contest_rounds.mjs';
import { guideChecks } from '../strength/adventure/harbor_rolls.mjs';

const info = { recognized: true, coordination: false, waitRounds: 0, hold: false, firstAid: false };
const opener = {
  round: 0,
  room: '13',
  humming: true,
  quiet: false,
  work: true,
  carrying: false,
  vessel: false,
};
const main = agreement(info);
const menu = (action, drag = false, rank = 0, patient = 'a') => ({ action, patient, rank, drag });
test('an unbriefed party cannot coordinate on hidden facts or select by a score', () => {
  for (const extra of [
    'score',
    'net',
    'cohort',
    'future',
    'role',
    'seed',
    'reaction',
    'targetHP',
    'rankEligible',
    'access',
    'otherTeam',
  ]) {
    assert.throws(() => agreement({ ...info, [extra]: 0 }));
    assert.throws(() => act(main, { ...opener, [extra]: 0 }));
    assert.throws(() => assist(main, [{ ...menu('aid-check'), [extra]: 0 }]));
  }
  assert.throws(() => agreement({ ...info, waitRounds: 1 }));
  assert.throws(() => agreement({ ...info, recognized: false, coordination: true, waitRounds: 1 }));
  const seen = { ...opener, room: '11c', vessel: true };
  assert.equal(act(agreement({ ...info, recognized: false }), seen), 'exit');
  assert.equal(act(main, seen), 'body');
  assert.equal(act(main, { ...opener, quiet: true }), 'exit');
  assert.equal(act(main, { ...opener, work: false }), 'wait');
  assert.equal(act(main, { ...opener, work: false, round: 3 }), 'exit');
  assert.equal(act(main, { ...opener, carrying: true, quiet: true }), 'carry');
  const policy = readFileSync(new URL('../strength/adventure/table_policy.mjs', import.meta.url), 'utf8');
  assert.doesNotMatch(policy, /^\s*import|\b(?:require|process|globalThis|Math\.random)\b/m);
});
test('same decision requirements, independent actual offers and no speculative payment', () => {
  const choices = [menu('aid-check'), menu('aid-lift')];
  assert.equal(assist(main, choices).action, 'aid-lift');
  assert.equal(assist(main, [choices[0], menu('aid-lift', true)]).action, 'aid-check');
  assert.equal(assist(agreement({ ...info, firstAid: true }), choices).action, 'aid-check');
  const magic = [
    ...choices,
    menu('help-mass', false, 9),
    menu('help-bonus', false, 3),
    menu('help-bonus', false, 1),
  ];
  assert.deepEqual(assist(main, magic), menu('help-bonus', false, 1));
  assert.equal(assist(main, [...magic, menu('help-bonus', false, 1, 'b')]).action, 'help-mass');
  assert.equal(assist(main, []), null);
  assert.equal(leaveAfter(main, 2, false), false);
  assert.equal(leaveAfter(main, 3, false), true);
  assert.equal(leaveAfter(main, 0, true), true);
  assert.equal(leaveAfter(agreement({ ...info, hold: true }), 0, true), false);
});
class Die {
  constructor() {
    this.n = 0;
  }
  uniform() {
    return ++this.n / 64;
  }
  die(sides) {
    return 1 + Math.floor(this.uniform() * sides);
  }
}
function start(separate, noise) {
  const day = { r: new Die(), rd: [new Die(), new Die(), new Die(), new Die()], envSeed: 314 };
  attach(day, '2A', separate, noise);
  windowOf(day, 'turn', 1, 18);
  return day;
}
test('discarded variate affects the legacy stream, never another job on the new one', () => {
  for (const separate of [false, true]) {
    const a = start(separate, false),
      b = start(separate, true);
    const check = (d) => scoped(d, d.r, 'save', 'a', 1).uniform();
    assert.equal(check(a) === check(b), separate);
    if (separate) {
      scoped(a, a.r, 'save', 'b', 1).uniform();
      assert.equal(check(a), check(b));
      assert.equal(a.rd[0].die(8), b.rd[0].die(8));
      assert.notEqual(check(a), check(a));
      const proof = ledger(a);
      proof[0][1][0] = 0;
      assert.notDeepEqual(proof, ledger(a));
      windowOf(a, 'turn', 2, 18);
      windowOf(b, 'turn', 2, 18);
      assert.equal(check(a), check(b));
    }
  }
});
test('search and alarms do not advance later skill, memory or personnel checks', () => {
  for (let seed = 1; seed <= 20; seed++) {
    const before = jobs('4B', seed),
      after = jobs('4B', seed);
    const face = before('first');
    face(20);
    face(20);
    after('first')(20);
    before('alarm', 'Wizard')(20);
    assert.equal(
      before('urge', 'trade-authority', 'trade')(20),
      after('urge', 'trade-authority', 'trade')(20),
    );
    assert.equal(before('first')(20), after('first')(20));
    const left = guideChecks(seed),
      right = guideChecks(seed);
    left('cove', 'Stealth', true);
    left('B5-lock', 'Tools', true);
    right('B5-lock', 'Tools', false);
    assert.deepEqual(left('B5-lock', 'Tools', false), right('B5-lock', 'Tools', false));
    assert.deepEqual(left('B6-door', 'Tools', true), right('B6-door', 'Tools', true));
  }
});
test('B13 retains the first roll and isolates every repeated attempt within a turn', () => {
  function replay(extra) {
    const die = stream(12104110),
      key = sequence();
    const first = key(6, 'cleric', 'cleric', 'basic', extra ? 'mantle-1' : 'Sablewing');
    const face = (addr) => die('6/cleric/' + addr('cleric/basic/attack'), 20);
    assert.equal(face(first), 15);
    if (extra) assert.equal(face(first), 13);
    const second = key(6, 'cleric', 'cleric', 'basic', 'Sablewing');
    assert.notEqual(second('acid'), first('acid'));
    assert.equal(key(7, 'cleric', 'cleric', 'basic', 'Sablewing')('acid'), 'acid');
    return face(second);
  }
  assert.equal(replay(true), 13);
  assert.equal(replay(false), 13);
});
