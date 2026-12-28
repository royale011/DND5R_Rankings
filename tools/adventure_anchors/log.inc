const records = new WeakMap();
const digestRef = 'ef03e5005366c0612abee87d3f34014ee3a2c648a26b9e706ddae9148f9e898d';
const actual = basename(resolve(dir));
const hash = (values) => {
  if (!Array.isArray(values) || values.some((v) => !v || typeof v !== 'object' || !Object.isFrozen(v)))
    return original(values);
  const digest = createHash('sha256').update('[');
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (!records.has(v)) records.set(v, Buffer.from(JSON.stringify(v).replaceAll(actual, digestRef)));
    if (i) digest.update(',');
    digest.update(records.get(v));
  }
  return digest.update(']').digest('hex');
};
