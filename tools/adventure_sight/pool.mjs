// Each module lives in exactly one immutable edition in a worker.
// No party knowledge, character, action record or active world leaves a call.
const groups = new Set();
const observed = process.env.SIGHT_STATS === 'yes';
const counts = Object.create(null);
export const check = process.env.SIGHT_CHECK === 'yes';
let start = null;
export function begin(seed) {
  if (!Number.isSafeInteger(seed)) throw Error('unidentified opening');
  if (process.env.SIGHT_LOCAL === 'yes' && seed !== start)
    for (const cache of groups) cache.clear();
  start = seed;
}
export function count(name, n=1) {
  if (observed) counts[name] = (counts[name] ?? 0) + n;
}
export function finish() {
  if (observed) console.log('sight ' + JSON.stringify(counts));
}
export function pool(kind, capacity) {
  const items = new Map();
  groups.add(items);
  const cold=kind+'Cold', cross=kind+'Cross', local=kind+'Local';
  return (key, generate) => {
    const prior = items.get(key);
    if (prior) {
      if (observed) count(start !== prior.seed ? cross : local);
      return prior.value;
    }
    if (observed) count(cold);
    if (items.size >= capacity) items.clear();
    const value = generate();
    items.set(key,{seed:start,value});
    return value;
  };
}
