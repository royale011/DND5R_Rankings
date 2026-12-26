// No assumed cure for unknown people. This panel is conditional on a previously
// secured tower, unbroken access and four living beneficiaries. Timings outside
// the chapter are named trial inputs. No hidden enemies read these choices.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { face } from './outpost_gate.mjs';
import { HOUR, SUBJECTS, investigation, initial, watch, Recovery } from './lily_recovery.mjs';
import { ask, resolve } from './lily_visit.mjs';

const all = new Set(SUBJECTS);
export const SCENES = {
  start: ['unassisted', 'complete'],
  short: ['hitDice', 'complete'],
  healing: ['recovery', 'complete'],
  early: ['early', 'complete'],
  untilNight: ['recoverable', 'complete'],
  prepared: ['support', 'complete'],
  available: ['repeat', 'complete'],
  later: ['nextDay', 'complete'],
  testimony: ['repeat', 'testimony'],
  strict: ['repeat', 'no-face'],
  night: ['repeat', 'lodger'],
  inference: ['repeat', 'pattern'],
  contact: ['repeat', 'visit'],
  absent: ['repeat', 'away'],
  identified: ['repeat', 'witness'],
  latePrayer: ['repeat', 'singleFirst'],
};
export function encounter(cards, balances, site, seed, arm, logged = false, draw = null) {
  const safe = watch(site);
  if (!safe.permitted) return { unresolved: true, reason: 'clearance', now: site.now };
  const [mode, path] = SCENES[arm];
  const who = new Recovery(cards, balances, { ...safe, now: site.now }, seed, { audit: logged, draw });
  let seen;
  if (path === 'complete' || path === 'singleFirst') {
    seen = { seen: [true, true, true, true], mayInfer: false, investigated: true };
  } else {
    // At the foot of the stairs, carrying a light. Lodging means a prior T9 account,
    // not a free night or free rest here.
    const gorba = ask(who, 'Gorba', 20);
    if (gorba === null || !who.spend(60)) return { unresolved: true, reason: 'question', now: who.now };
    const founder = gorba || path === 'lodger';
    who.note('T16', 'Falthrax', 'no watcher');
    if (!who.spend(6)) return { unresolved: true, reason: 'inspection', now: who.now };
    // The lead is useful only if followed up. This test specifically assumes
    // an independently obtained positive likeness, not an automatic check.
    seen = investigation({
      study: true,
      metGorba: true,
      metGlitter: path === 'lodger',
      metFalthrax: true,
      guardNeutral: true,
      kindConfession: path === 'lodger',
      gorbaSpoke: gorba,
      sawSylvarie: path !== 'no-face' && founder && site.hasLikeness,
      handedStory: false,
      traceChoice: path === 'pattern' ? 'pattern' : 'identify',
      light: true,
    });
  }
  const follow = ['visit', 'away', 'witness'].includes(path)
    ? (actor) =>
        contact(actor, {
          personPresent: path !== 'away',
          tellsStory: path === 'witness',
          likeness: site.hasLikeness,
          seek: site.searchSeconds,
          confirm: site.followSeconds,
        })
    : null;
  const res = resolve(who, seen, {
    mode,
    inView: site.inView,
    living: all,
    protectedSet: all,
    follow,
    groupFirst: path !== 'singleFirst',
  });
  return { ...res, seen: seen.seen, trace: who.log, snapshot: logged ? who.snapshot() : null };
}

export function contact(session, { personPresent, tellsStory, likeness, seek, confirm }) {
  assert.ok(
    [personPresent, tellsStory, likeness].every((v) => typeof v === 'boolean') &&
      (!tellsStory || personPresent),
  );
  assert.ok(Number.isSafeInteger(seek) && seek > 0 && Number.isSafeInteger(confirm) && confirm > 0);
  const found = [];
  if (!session.spend(seek)) return found;
  session.note('check-shared-quarters', personPresent);
  if (!personPresent || !session.spend(confirm)) return found;
  found.push('Glitter');
  session.note('recognize', 'Glitter');
  if (tellsStory && likeness && session.spend(confirm)) {
    found.push('Sylvarie');
    session.note('recognize', 'Sylvarie');
  }
  return found;
}
export const BASE = {
  searchSeconds: 600,
  followSeconds: 60,
  coven: true,
  staff: true,
  atDoor: true,
  kitchen: true,
  reported: false,
  knownSecure: true,
  provenUntil: null,
  deadline: null,
  now: 4 * HOUR,
  hasLikeness: true,
  inView: true,
};

export function choose(row, seed, seat) {
  const d = face(seed, 100000000, 'lily', 'start', seat) - 1;
  let total = 0;
  for (const [w, c] of row[3]) {
    const [a, b = 1] = w.split('/').map(Number);
    total += a / b;
    if (d < Math.round(total * 100000000)) return c;
  }
  throw Error('missing opening share');
}

function collect(v) {
  assert.ok(!v.unresolved);
  const { final, day, spent } = v;
  return {
    first: final.first,
    all: final.all,
    rescued: final.rescued,
    lost: final.lost,
    equal: final.equal,
    assumed: v.anonymous,
    recognized: final.identified,
    dayAll: day.all,
    dayLost: day.lost,
    dayEqual: day.equal,
    ...spent,
    open: Number(v.reason !== 'all'),
  };
}

function calc(row, teams, byName, batch, arms) {
  const out = Object.fromEntries(arms.map((m) => [m, {}]));
  for (const [t, actors] of teams.entries()) {
    const seed = 30721000 + 1000 * batch + t;
    const group = [row, ...actors.map((name) => byName.get(name))].map((v, j) => choose(v, seed, j));
    const state = group.map(initial);
    // Draws are common only for the same check, actor and subject. A rest or
    // an earlier treatment does not perturb another person's check.
    const stash = new Map();
    const draw = (tag, id, n, i, d) => {
      const key = id + '/' + tag + '|' + n + '|' + i + '|' + d;
      if (!stash.has(key)) stash.set(key, face(seed, d, 'lily', id + '/' + tag, n, i));
      return stash.get(key);
    };
    const cases = {};
    for (const arm of arms) {
      const v = collect(encounter(group, state, BASE, seed, arm, false, draw));
      cases[arm] = v;
      for (const [k, a] of Object.entries(v)) out[arm][k] = (out[arm][k] ?? 0) + a;
    }
    if (cases.later && cases.untilNight) {
      assert.equal(cases.later.dayEqual, cases.untilNight.equal);
      assert.equal(cases.later.dayLost, cases.untilNight.lost);
      assert.ok(cases.later.lost >= cases.untilNight.lost);
    }
  }
  return out;
}

export function panel(packet, index, stride, batch, arms = Object.keys(SCENES)) {
  assert.ok(
    Number.isInteger(index) &&
      Number.isInteger(stride) &&
      index >= 0 &&
      index < stride &&
      [1, 2].includes(batch),
  );
  assert.equal(packet.teams.length, 286);
  const byName = new Map(packet.rows.filter((row) => !row[1]).map((row) => [row[0], row]));
  const results = [];
  const memo = new Map();
  for (let i = index; i < packet.rows.length; i += stride) {
    const row = packet.rows[i];
    // Identical policies, choices and sheets except source signature and AC.
    // AC is not consulted anywhere during this peaceful phase.
    const sig = JSON.stringify(row[3], (key, value) =>
      key === 'proof' || key === 'ac' ? undefined : value,
    );
    if (!memo.has(sig)) memo.set(sig, calc(row, packet.teams, byName, batch, arms));
    results.push([row.slice(0, 3), memo.get(sig)]);
  }
  return results;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [file, out, i, n, b] = process.argv.slice(2);
  const data = JSON.parse(readFileSync(file));
  writeFileSync(out, JSON.stringify(panel(data, +i, +n, +b)), { flag: 'wx' });
}
