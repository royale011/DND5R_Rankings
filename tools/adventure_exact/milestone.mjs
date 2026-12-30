// One reviewed synchronous scene per process. Never export a resumption to a player.
import assert from 'node:assert/strict';
const components = [];
export function remember(state, load) {
  components.push({ state, load });
}
export function checkpoint(initiative) {
  const roots = components.map((c) => c.state());
  const seen = new Set(),
    undo = [];
  const visit = (o) => {
    if (o === null || typeof o !== 'object' || seen.has(o)) return;
    seen.add(o);
    if (o instanceof Map || o instanceof Set) {
      const entries = [...o];
      const map = o instanceof Map;
      undo.push(() => {
        o.clear();
        for (const x of entries)
          if (map) o.set(x[0], x[1]);
          else o.add(x);
      });
      for (const item of entries)
        if (map) {
          visit(item[0]);
          visit(item[1]);
        } else visit(item);
      return;
    }
    assert.ok(!(o instanceof WeakSet || o instanceof WeakMap || ArrayBuffer.isView(o)));
    if (Array.isArray(o)) {
      const values = o.slice();
      if (!Object.isFrozen(o))
        undo.push(() => {
          o.length = 0;
          for (const value of values) o.push(value);
        });
      for (const value of values) visit(value);
      return;
    }
    const props = Object.getOwnPropertyDescriptors(o);
    if (!Object.isFrozen(o))
      undo.push(() => {
        for (const k of Reflect.ownKeys(o)) if (!Object.hasOwn(props, k)) delete o[k];
        for (const k of Reflect.ownKeys(props)) {
          const entry = props[k];
          if (!Object.hasOwn(o, k) || !('value' in entry) || !Object.is(entry.value, o[k]))
            Object.defineProperty(o, k, entry);
        }
      });
    for (const k of Reflect.ownKeys(props)) visit(props[k].value);
  };
  visit(initiative);
  for (const x of roots) visit(x);
  let available = true;
  return (variant) => {
    assert.ok(available && components.length === roots.length && ['split', 'default'].includes(variant));
    available = false;
    for (const fn of undo) fn();
    components.forEach(({ load }, i) => load(roots[i], variant));
    undo.length = 0;
  };
}
