// Separate what the character has been told from the referee's sealed result.
// Tests use only actual opportunities with the holder present. Do not insert
// harmless rolls before play to find out whether a report was false.
import assert from 'node:assert/strict';
import { face } from './outpost_gate.mjs';

export function message(trueValue, d4, policy, spare) {
  assert.ok(Number.isInteger(trueValue) && trueValue >= 1 && trueValue <= 20);
  assert.ok(Number.isInteger(d4) && d4 >= 1 && d4 <= 4);
  assert.ok(['neutral', 'high', 'low', 'mirror'].includes(policy));
  if (d4 !== 4) return trueValue;
  if (policy === 'mirror') return 21 - trueValue;
  if (policy === 'high') return trueValue === 20 ? 19 : 20;
  if (policy === 'low') return trueValue === 1 ? 2 : 1;
  assert.ok(Number.isInteger(spare) && spare >= 1 && spare <= 19);
  return spare + (spare >= trueValue ? 1 : 0);
}
export const measures = [
  'records',
  'lies',
  'spent',
  'replaced',
  'firstUse',
  'exposed',
  'again',
  'byHolder',
  'prior',
  'after',
  'short',
  'conversation',
  'tower',
  'paint',
  'advantage',
  'claw',
  'attackEdge',
  'passive',
  'rejected',
];
export const variants = {
  none: { off: true },
  normal: {},
  once: { once: true },
  alone: { alone: true },
  whole: { whole: true },
  high: { lie: 'high' },
  low: { lie: 'low' },
  mirror: { lie: 'mirror' },
  wholeOnce: { once: true, whole: true },
  priorOnly: { priorOnly: true },
  laterOnly: { laterOnly: true },
  eager: { target: 12 },
  careful: { target: 18 },
  guard: { defend: true },
  guardOnly: { defend: true, guardOnly: true },
  guardWhole: { defend: true, whole: true },
  guardOne: { defend: true, once: true },
  guardLow: { defend: true, lie: 'low' },
  guardHigh: { defend: true, lie: 'high' },
  guardMirror: { defend: true, lie: 'mirror' },
  guardTight: { defend: true, target: 18 },
  guardOpen: { defend: true, target: 12 },
};
export class Foresight {
  #seed;
  #holder;
  #config;
  #pool = [];
  #rest = 0;
  #stats = Object.fromEntries(measures.map((k) => [k, 0]));
  #skip = new Set();
  #last = null;
  #opening = 0;
  #ended = false;
  constructor(seed, holder, profile) {
    assert.ok(
      Number.isSafeInteger(seed) &&
        seed > 0 &&
        ['warlock', 'wizard'].includes(holder) &&
        Object.hasOwn(variants, profile),
    );
    this.#seed = seed;
    this.#holder = holder;
    this.#config = variants[profile];
    this.rest('long', 0);
  }
  get stats() {
    return { ...this.#stats };
  }
  get known() {
    return this.#pool.filter((x) => !x.spent).map((t) => t.shown);
  }
  rest(kind, at) {
    assert.ok(['long', 'short'].includes(kind) && Number.isInteger(at) && at >= 0);
    if (this.#config.off || this.#ended) return;
    if (kind === 'long') {
      if (++this.#opening > 2) {
        this.#ended = true;
        return;
      }
      this.#rest = 0;
    } else {
      if (this.#holder === 'wizard') return;
      this.#rest++;
      this.#stats.short++;
    }
    this.#skip.clear();
    this.#last = null;
    this.#pool = [];
    const token = (d, k) => face(this.#seed, d, 'omen-day', this.#opening, this.#rest, k);
    for (let j = 0; j < (this.#holder === 'wizard' ? 2 : 1); j++) {
      this.#stats.records++;
      const real = token(20, 'number-' + j);
      const d4 = this.#holder === 'warlock' ? token(4, 'report') : 1;
      const shown = message(real, d4, this.#config.lie ?? 'neutral', token(19, 'other'));
      this.#stats.lies += Number(shown !== real);
      this.#pool.push({ real, shown, used: 0, spent: false });
    }
  }
  // The caller has already established presence, observation and an actual
  // impending ability check. No future die, difficulty or score is passed.
  declare({ at, tag, id, canSee, ready }) {
    assert.ok(
      Number.isSafeInteger(at) &&
        typeof tag === 'string' &&
        typeof id === 'string' &&
        typeof canSee === 'boolean' &&
        typeof ready === 'boolean',
    );
    if (this.#config.off || this.#ended) return null;
    const part =
      tag === 'claw'
        ? 'claw'
        : tag === 'T13'
          ? 'tower'
          : tag.startsWith('portrait-')
            ? 'paint'
            : 'conversation';
    const holder = id === '0';
    if (part === 'claw' ? !this.#config.defend : this.#config.guardOnly) return null;
    const o = this.#config;
    if (
      !ready ||
      (!holder && (!canSee || o.alone)) ||
      (o.priorOnly && part === 'paint') ||
      (o.laterOnly && part !== 'paint')
    )
      return null;
    if (this.#holder === 'wizard' && this.#last?.at === at) return null;
    const label = part + '/' + id;
    if (this.#skip.has(label)) {
      this.#stats.rejected++;
      return null;
    }
    const readyFace = this.#pool
      .filter(
        (t) =>
          !t.spent && (part === 'claw' ? t.shown <= 21 - (o.target ?? 15) : t.shown >= (o.target ?? 15)),
      )
      .sort((a, b) => (part === 'claw' ? a.shown - b.shown : b.shown - a.shown))[0];
    if (!readyFace) {
      this.#stats.passive++;
      return null;
    }
    const wasUsed = readyFace.used++;
    readyFace.spent = this.#holder === 'wizard' || !!o.once;
    this.#stats.spent += Number(readyFace.spent);
    this.#stats.replaced++;
    this.#stats[part]++;
    this.#stats[this.#opening === 1 ? 'prior' : 'after']++;
    this.#stats.byHolder += Number(holder);
    this.#stats.firstUse += Number(!wasUsed);
    this.#stats.again += Number(!!wasUsed);
    this.#last = { at, tag, id, label, face: readyFace.real };
    this.#stats.exposed += Number(readyFace.shown !== readyFace.real);
    readyFace.shown = readyFace.real;
    return readyFace.real;
  }
  secondAttack(value, ordinary) {
    this.#stats.attackEdge++;
    return this.#config.whole ? value : ordinary;
  }
  failed(tag, id, at) {
    const last = this.#last;
    if (
      last &&
      last.tag === tag &&
      last.id === id &&
      last.at === at &&
      !this.#ended &&
      this.#holder === 'warlock'
    ) {
      this.#skip.add(last.label);
    }
  }
  read(session, tag, actor) {
    if (this.#config.off || this.#ended) return null;
    const id = actor.id,
      at = session.now;
    const test =
      {
        'T6-help': 'T6-cupboard',
        'speak-Ilmar-help': 'speak-Ilmar',
        'speak-Ilmar-new-account-help': 'speak-Ilmar-new-account',
        'ilmar-cover-edge': 'ilmar-cover',
        'T13-help': 'T13',
      }[tag] ?? (tag.match(/^portrait-[0-3]-help$/) ? tag.slice(0, -5) : null);
    if (test) {
      const last = this.#last;
      if (last && last.id === id && last.at === at && last.tag === test) {
        this.#stats.advantage++;
        // Conditional whole-test interpretation ignores the second
        // result; no second use is charged.
        if (this.#config.whole) return last.face;
      }
      return null;
    }
    if (
      !['speak-Ilmar', 'T6-cupboard', 'speak-Ilmar-new-account', 'ilmar-cover', 'T13'].includes(tag) &&
      !tag.match(/^portrait-[0-3]$/)
    )
      return null;
    const owner = session.present[0];
    return this.declare({
      id,
      at,
      tag,
      canSee: session.present.includes(actor) && actor.hp > 0,
      ready: !!owner && owner.hp > 0,
    });
  }
}
