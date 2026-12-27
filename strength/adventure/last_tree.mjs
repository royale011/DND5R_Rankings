// Single-entry cache for pure projections on plain value trees. No shared
// mutable keys, no trust in Object.isFrozen, no JSON rounding or hash match.
function plain(x) {
  if (x === null || typeof x !== 'object') return x === null || ['string','number','boolean','undefined'].includes(typeof x);
  if (Object.getPrototypeOf(x) !== (Array.isArray(x) ? Array.prototype : Object.prototype)) return false;
  const keys = Object.keys(x);
  if (Array.isArray(x) && keys.length !== x.length) return false;
  return keys.every(k => plain(x[k]));
}
function same(x, y) {
  if (Object.is(x, y)) return true;
  if (!x || !y || typeof x !== 'object' || typeof y !== 'object' ||
      Object.getPrototypeOf(x) !== Object.getPrototypeOf(y) ||
      (Array.isArray(x) && x.length !== y.length)) return false;
  const before = Object.keys(y), after = Object.keys(x);
  if (after.length !== before.length) return false;
  for (let i = 0; i < before.length; ++i) {
    const k = before[i];
    if (after[i] !== k || !same(x[k], y[k])) return false;
  }
  return true;
}
function lock(x) {
  if (x && typeof x === 'object') {
    for (const v of Object.values(x)) lock(v);
    Object.freeze(x);
  }
  return x;
}
export function lastTree(make) {
  let saved;
  return input => {
    if (saved && same(input, saved.key)) return saved.value;
    saved = undefined;
    const value = make(input);
    if (plain(input) && plain(value)) {
      saved = {key:structuredClone(input), value:lock(value)};
    }
    return value;
  };
}
