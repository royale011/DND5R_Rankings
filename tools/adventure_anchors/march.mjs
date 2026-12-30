// An immutable version for a procession with no nested custody.
// Clone just the changed blocks. A transfer to a holder leaves this mode.
const SIZE = 32;
export class March {
  #keys;
  #ranks;
  #pages;
  #edited = new Set();
  #writes = new Set();
  #ready = false;
  constructor(source) {
    if (source instanceof March) {
      if (!source.#ready) throw Error('uncommitted ledger');
      this.#keys = source.#keys;
      this.#ranks = source.#ranks;
      this.#pages = source.#pages.slice();
      return;
    }
    const list = Array.from(source.values());
    if (!list.every((x) => x.holder === null)) throw Error('held load');
    this.#keys = list.map((x) => x.id);
    this.#ranks = new Map(this.#keys.map((id, i) => [id, i]));
    this.#pages = [];
    for (let i = 0; i < list.length; i += SIZE) this.#pages.push(list.slice(i, i + SIZE));
  }
  has(id) {
    return this.#ranks.has(id);
  }
  get(id) {
    const n = this.#ranks.get(id);
    if (n === undefined) return undefined;
    return this.#pages[n >>> 5][n % SIZE];
  }
  set(id, actor) {
    if (this.#ready || !this.has(id) || actor.id !== id || actor.holder !== null)
      throw Error('invalid relocation');
    const i = this.#ranks.get(id),
      page = i >>> 5;
    if (!this.#edited.has(page)) {
      this.#pages[page] = this.#pages[page].slice();
      this.#edited.add(page);
    }
    this.#writes.add(i);
    this.#pages[page][i % SIZE] = Object.freeze(actor);
  }
  changed() {
    return [...this.#writes].sort((a, b) => a - b).map((i) => [this.#keys[i], this.get(this.#keys[i])]);
  }
  lock() {
    this.#ready = true;
    return this;
  }
  keys() {
    return this.#keys.values();
  }
  *values() {
    for (const p of this.#pages) yield* p;
  }
  *[Symbol.iterator]() {
    for (const row of this.values()) yield [row.id, row];
  }
}
export function narrow(ledger) {
  if (ledger.size < 512 || [...ledger.values()].some((v) => v.holder !== null)) return ledger;
  return new March(ledger).lock();
}
export function stage(ledger, effects) {
  return ledger instanceof March && effects.every((e) => e.kind !== 'custody')
    ? new March(ledger)
    : new Map(ledger);
}
