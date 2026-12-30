import assert from 'node:assert/strict';
import { rule } from './expedition_pack.mjs';

const base = { policy: 'hills', feet: 50, anchor: 'strong', hearing: 'natural', distance: 40, guide: true };
export const plans = Object.freeze(
  Object.fromEntries(
    Object.entries({
      silence: { rest: 'long', prepare: 'Silence', clearPath: true, guide: false, ritual: true },
      silenceSlot: { rest: 'long', prepare: 'Silence', clearPath: true, guide: false, ritual: false },
      blocked: { rest: 'long', prepare: 'Silence', clearPath: false, guide: false },
      fallback: { rest: 'long', prepare: 'Silence', clearPath: false, upQuiet: true },
      onFoot: { policy: 'basic', revisit: true, upQuiet: true },
      delayedQuiet: { rest: 'long', upQuiet: true },
      noStage: { policy: 'basic', bare: true, hearing: 'screened', rest: 'short' },
      treat: { policy: 'basic', bare: true, hearing: 'screened', rest: 'short', treat: true },
      kitBehind: { policy: 'basic', bare: true, hearing: 'screened', medicalOwner: 'cleric' },
      waiting: { policy: 'basic', bare: true, hearing: 'screened', react: false },
      assistFirst: { policy: 'basic', bare: true, hearing: 'screened', assistFirst: true },
      triageFirst: { policy: 'noKit', bare: true, hearing: 'screened', assistFirst: true },
      earlyHeal: { policy: 'basic', bare: true, hearing: 'screened', earlyCleric: true, assistFirst: true },
      advance: { policy: 'basic', bare: true, hearing: 'screened', earlyCleric: true },
      conservative: { policy: 'basic', bare: true, hearing: 'screened', medicinesOnly: true, earlyCleric: true },
      shortage: { policy: 'thin', revisit: true },
      quick: { policy: 'basic', bare: true, hearing: 'screened', dash: true },
      advanceShort: { policy: 'basic', bare: true, hearing: 'screened', earlyCleric: true, rest: 'short' },
      distant: { policy: 'basic', bare: true, hearing: 'screened', distance: 80 },
      advanceFar: { policy: 'basic', bare: true, hearing: 'screened', earlyCleric: true, distance: 80 },
      thwart: { intervene: true },
      thwartNear: { distance: 20, intervene: true },
      thwartRemote: { distance: 80, intervene: true },
      mid: { distance: 60 },
      far: { distance: 100 },
      beyond: { distance: 125 },
      quietNear: { upQuiet: true, distance: 20 },
      quietRemote: { upQuiet: true, distance: 80 },
      quietMid: { upQuiet: true, distance: 60 },
      quietFar: { upQuiet: true, distance: 100 },
      quietBeyond: { upQuiet: true, distance: 125 },
      outfitted: {},
      basic: { policy: 'basic' },
      shortLine: { feet: 40 },
      late: { policy: 'basic', revisit: true },
      lateUnavailable: { policy: 'basic', revisit: true, soldOut: true },
      unfunded: { policy: 'thin' },
      bare: { policy: 'basic', bare: true },
      braced: { policy: 'basic', bare: true, rest: 'short' },
      blind: { policy: 'basic', bare: true, sight: false },
      unguided: { guide: false },
      hook: { anchor: 'ledge' },
      noAnchor: { anchor: 'none' },
      silentReturn: { upQuiet: true },
      overnight: { rest: 'long' },
      remote: { distance: 80 },
      near: { distance: 20 },
      inView: { hearing: 'visible' },
      protected: { hearing: 'screened' },
      lateProtected: { policy: 'basic', revisit: true, hearing: 'screened' },
      noKit: { policy: 'noKit', guide: false, hearing: 'screened' },
      withKit: { guide: false, hearing: 'screened' },
      holdKit: { guide: false, hearing: 'screened', medicalOwner: 'cleric' },
      firstAid: { policy: 'basic', bare: true, hearing: 'screened' },
      medicine: { policy: 'noKit', bare: true, hearing: 'screened' },
    }).map(([key, options]) => [key, Object.freeze({ ...base, ...options })]),
  ),
);

export function equipAtRim({ io, s, field, report, opts, draw }) {
  const lines = field.ropes;
  assert.ok(lines.every((id) => s.position(id).holder === 'rogue' && s.position(id).at === 'lip'));
  // First observe an actual route. A 10-foot allowance for the joins
  // and attachment is an explicit project condition, not a rule of rope.
  const reach = lines.length * opts.feet - 10;
  report.rig = { lines: [...lines], reach, anchor: opts.anchor, used: false };
  if (opts.bare) return { lines: [] };
  if (reach < 80) return { stop: 'insufficient-reach' };
  if (opts.anchor === 'none') return { stop: 'no-anchor' };
  if (opts.anchor === 'ledge') {
    // Tie the line to the hook before it leaves the operator. The hook
    // trial represents a catch ten feet away, recoverable on a miss.
    return { lines, hook: true };
  }
  report.rig.used = true;
  return { lines };
}

export function catchHook({ io, s, report, draw }) {
  assert.equal(s.position('hook').holder, 'rogue');
  const trials = (report.rig.hook = []);
  for (let n = 0; ; n++) {
    if (n === 32) return 'search-budget';
    io.turn('rogue');
    const face = draw('hook/' + n, 20);
    const mod = io.state('rogue').stat[1]; // checked untrained on the bound card
    const success = face + mod >= 13;
    const [e] = io.step(
      ['rogue'],
      'reach-ledge',
      6,
      rule('Grappling Hook'),
      success
        ? () => [{ kind: 'custody', entityId: 'hook', fromHolder: 'rogue', toHolder: null, at: 'lip' }]
        : null,
      null,
      'main',
    );
    trials.push({ at: e.at, event: e.id, face, mod, success });
    if (success) break;
    io.step(['rogue'], 'retrieve-visible-hook', 6, rule('Grappling Hook'));
  }
  report.rig.used = true;
  return null;
}

// A cautious alternative to pushing ahead after a fall. The character
// knows their own condition, never the guard roster or next damage roll.
export function treatOwnInjury({ id, io, opts, draw, report, healAmount }) {
  if (!opts.treat || id !== 'cleric') return;
  const s = io.state(id);
  if (s.hp <= 0 || s.hp * 2 > s.maxHp || s.con === 'Silence' || !s.slots.some((x) => x > 0)) return;
  const a = io.member(id).actor;
  const paid = io.cast('Cure Wounds', id, (ctx, rank) => {
    const points =
      Array.from({ length: 2 * rank }, (_, i) => draw('cure/' + report.falls.length + '/' + i, 8)).reduce(
        (a, b) => a + b,
      ) + a.p.prime;
    const before = a.hp;
    healAmount(a, points);
    (report.treatments ??= []).push({ at: ctx.now, before, after: a.hp, points, rank });
  });
  assert.ok(paid);
  report.casts.push(paid);
}
