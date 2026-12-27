// A dictionary per invocation, after all decisions. Exact strings are the keys;
// shared indices are local to this response and cannot be reused as action IDs.
const values = [],
  indices = new Map();
function unit(value) {
  const text = JSON.stringify(value);
  if (!indices.has(text)) {
    indices.set(text, values.length);
    values.push(value);
  }
  return indices.get(text);
}
function frame(value) {
  if (!value || Array.isArray(value) || typeof value !== 'object' || 'version' in value)
    return [unit(value)];
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, unit(v)]));
}
function pack(row) {
  const audit = row.audit.map((event) => {
    const entry = { ...event };
    for (const key of ['before', 'after']) if (Object.hasOwn(entry, key)) entry[key] = frame(entry[key]);
    return entry;
  });
  return { ...row, audit };
}
function expand(row) {
  return {
    ...row,
    audit: row.audit.map((event) => {
      const entry = { ...event };
      for (const key of ['before', 'after'])
        if (Object.hasOwn(entry, key)) {
          const field = entry[key];
          entry[key] = Array.isArray(field)
            ? values[field[0]]
            : Object.fromEntries(Object.entries(field).map(([k, i]) => [k, values[i]]));
        }
      return entry;
    }),
  };
}
const packed = plan.cases.map((c) => {
  const original = { case: c, ...play(c) },
    row = pack(original);
  if (process.env.EXACT_WRITE_TEST === '1')
    assert.equal(JSON.stringify(expand(row)), JSON.stringify(original));
  return row;
});
console.log(JSON.stringify([values, packed, contract]));
