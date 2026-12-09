// Explicit day boundaries; optional resource metrics never move another day's score.
export function appendDay(values, metrics, day) {
  if (!Array.isArray(values) || !Array.isArray(metrics) || metrics.length < 6 ||
      !metrics.every(Number.isFinite)) throw new Error('invalid adventure metrics');
  if (!Object.hasOwn(values, 'dayLayout')) Object.defineProperty(values, 'dayLayout', {value: []});
  values.dayLayout.push(Object.freeze({day, offset: values.length, length: metrics.length}));
  values.push(...metrics);
}

export function episodeValue(values, kind, days) {
  if (kind === 'field') {
    if (values.length !== 1 || !Number.isFinite(values[0])) throw new Error('invalid field result');
    return values[0];
  }
  if (kind !== 'day' || !Array.isArray(days) || !days.length ||
      values.dayLayout?.length !== days.length) throw new Error('missing actual day boundaries');
  return values.dayLayout.reduce((sum, row, i) => {
    if (row.day !== days[i] || !Number.isFinite(values[row.offset])) throw new Error('changed day layout');
    return sum + values[row.offset] / days.length;
  }, 0);
}

export function metricLayout(values, kind) {
  return kind === 'field' ? [{offset: 0, length: 1}] : values.dayLayout.map(row => ({...row}));
}
