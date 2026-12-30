// Only field evidence already received by this actor. No referee position or
// landing callback is available here. A proposal is not a cast receipt.
import { grid } from './grid_geometry.mjs';
const id = (v) => typeof v === 'string' && v.length > 0;
const time = (v) => Number.isSafeInteger(v) && v >= 0;
const xy = (v) => Array.isArray(v) && v.length === 2 && v.every(Number.isSafeInteger);
const difference = (a, b) => b.map((x, i) => x - a[i]);
const det = (a, b) => a[0] * b[1] - a[1] * b[0];
const equal = (a, b) => a.every((v, i) => v === b[i]);
const received = (entry, who, now) =>
  entry && entry.by === who && time(entry.at) && entry.at <= now && id(entry.event);
const known = (entry, who, now) => received(entry, who, now) && id(entry.source);

// This adapter covers the book's cooperative branch. A different way of
// getting a map must have its own evidence. The map has no hazard layer.
export function pierreMap({ who, now, free, asked, drawing, receivedBy }) {
  if (!id(who) || !time(now) || !free || !asked || !drawing || !receivedBy) return null;
  const series = [free, asked, drawing, receivedBy];
  if (
    !series.every(
      (e, i) => time(e.at) && id(e.event) && e.at <= now && (!i || e.at >= series[i - 1].at),
    ) ||
    new Set(series.map((e) => e.event)).size !== 4 ||
    free.id !== 'Pierre' ||
    !free.canTalk ||
    asked.to !== 'Pierre' ||
    asked.goal !== 'recover-gems' ||
    !id(asked.by) ||
    drawing.by !== 'Pierre' ||
    drawing.request !== asked.event ||
    !id(drawing.sheet) ||
    receivedBy.sheet !== drawing.sheet ||
    receivedBy.by !== who ||
    !receivedBy.readable
  )
    return null;
  return {
    by: who,
    at: receivedBy.at,
    event: receivedBy.event,
    sheet: drawing.sheet,
    source: 'DrDe-BtS:2cf',
    kind: 'layout',
  };
}

function measured(walk, who, now, sheet) {
  if (
    !known(walk, who, now) ||
    walk.sheet !== sheet ||
    !xy(walk.from) ||
    !xy(walk.to) ||
    !walk.steps?.length
  )
    return null;
  const paper = difference(walk.from, walk.to);
  const field = [0, 0];
  const receipts = new Set();
  let last = -1;
  let point = walk.start;
  if (!id(point) || !id(walk.end) || equal(paper, [0, 0])) return null;
  for (const leg of walk.steps) {
    if (
      !received(leg, who, walk.at) ||
      leg.at < last ||
      receipts.has(leg.event) ||
      leg.from !== point ||
      !id(leg.to) ||
      !leg.completed ||
      !Array.isArray(leg.feet) ||
      leg.feet.length !== 3 ||
      !leg.feet.every((v) => Number.isSafeInteger(v) && v % 5 === 0)
    )
      return null;
    receipts.add(leg.event);
    last = leg.at;
    point = leg.to;
    for (let i = 0; i < 2; i++) field[i] += leg.feet[i];
  }
  return point === walk.end && !equal(field, [0, 0]) ? { paper, field } : null;
}

// Calibrate the actual displacement, not action costs or distance walked.
// A single measured direction only supports estimates along that direction.
// Independent directions can have different scales. Extra samples must agree.
function estimate(samples, target) {
  const first = samples[0];
  if (!first) return null;
  const other = samples.find((v) => det(first.paper, v.paper) !== 0);
  if (other && !det(first.field, other.field)) return null;
  const component = first.paper[0] === 0 ? 1 : 0;
  const divisor = other ? det(first.paper, other.paper) : first.paper[component];
  const numerator = (p) =>
    first.field.map((x, i) =>
      other ? x * det(p, other.paper) + other.field[i] * det(first.paper, p) : x * p[component],
    );
  const measurable = (p) => !!other || !det(first.paper, p);
  if (
    !measurable(target) ||
    !Number.isSafeInteger(divisor) ||
    samples.some(
      ({ paper, field }) =>
        !measurable(paper) ||
        !equal(
          numerator(paper),
          field.map((x) => x * divisor),
        ),
    )
  )
    return null;
  const n = numerator(target);
  if (!n.every(Number.isSafeInteger)) return null;
  // The player needs to choose a grid square explicitly. Never round a
  // fractional result toward the intended room using a hidden position.
  const result = n.map((v) => v / divisor || 0);
  return result.every((v) => Number.isSafeInteger(v) && v % 5 === 0) ? result : null;
}

export function proposal({
  who,
  now,
  mode,
  origin,
  chart,
  mark,
  height,
  walks = [],
  comparison = false,
}) {
  const ruler = grid(mode);
  const gap = (reason) => ({ status: 'layout', reason, target: null });
  if (
    !id(who) ||
    !time(now) ||
    !id(origin) ||
    !known(chart, who, now) ||
    chart.source !== 'DrDe-BtS:2cf' ||
    chart.kind !== 'layout' ||
    !id(chart.sheet)
  )
    return { status: 'unavailable', target: null };
  if (
    !known(mark, who, now) ||
    mark.at < chart.at ||
    mark.sheet !== chart.sheet ||
    mark.origin !== origin ||
    !xy(mark.from) ||
    !xy(mark.to)
  )
    return gap('anchor');
  if (
    !known(height, who, now) ||
    height.origin !== origin ||
    height.forMark !== mark.event ||
    !Number.isSafeInteger(height.feet) ||
    height.feet % 5
  )
    return gap('elevation');
  const delta = difference(mark.from, mark.to);
  let horizontal;
  if (comparison === true) {
    horizontal = delta.map((x) => x * 5);
  } else {
    if (!Array.isArray(walks)) return gap('scale');
    const pairs = walks.map((v) => measured(v, who, now, chart.sheet));
    if (pairs.some((v) => !v)) return gap('walk');
    horizontal = estimate(pairs, delta);
  }
  if (!horizontal) return gap('scale');
  const feet = [...horizontal, height.feet];
  const range = ruler.span(feet);
  if (range > 500) return { status: 'range', range, target: null };
  return {
    status: 'proposal',
    basis: comparison === true ? 'exact-comparison' : 'measured',
    origin,
    by: who,
    at: now,
    sheet: chart.sheet,
    range,
    target: { mode: 'offset', feet },
  };
}
