// Pure player rules. No imports from the referee, optimizer, random source or scorer.
// Start timing is an external, prior agreement, not derived from an evaluation.
function check(condition) {
  if (!condition) throw Error('unknown briefing or local opportunity');
}
function fields(x, names) {
  check(
    !!x &&
      Object.getPrototypeOf(x) === Object.prototype &&
      Object.keys(x).sort().join(' ') === [...names].sort().join(' '),
  );
}
const flags = (...xs) => xs.every((v) => typeof v === 'boolean');

export function agreement(publicFacts) {
  fields(publicFacts, ['recognized', 'coordination', 'waitRounds', 'hold', 'firstAid']);
  const { recognized, coordination, waitRounds, hold, firstAid } = publicFacts;
  check(flags(recognized, coordination, hold, firstAid) && [0, 1, 2].includes(waitRounds));
  check(!waitRounds || (recognized && coordination));
  return Object.freeze({ recognized, waitRounds, hold, firstAid });
}
export function assist(prior, options) {
  check(Array.isArray(options));
  const down = new Set();
  for (const o of options) {
    fields(o, ['action', 'patient', 'rank', 'drag']);
    check(typeof o.patient === 'string' && Number.isInteger(o.rank) && o.rank >= 0 && flags(o.drag));
    check(['help-bonus', 'help-main', 'help-mass', 'aid-lift', 'aid-check'].includes(o.action));
    down.add(o.patient);
  }
  // Restore an ally's own turn first. Keep the large group spell available
  // for several patients. A volunteer who can carry a companion without
  // slowing down can evacuate now instead of waiting for a second action.
  const take = (code, ok = () => true) => {
    let pick;
    for (const o of options) if (o.action === code && ok(o) && (!pick || o.rank < pick.rank)) pick = o;
    return pick;
  };
  return (
    (down.size > 1 && take('help-mass')) ||
    take('help-bonus') ||
    take('help-main') ||
    take('help-mass') ||
    (!prior.firstAid && take('aid-lift', (o) => !o.drag)) ||
    take('aid-check') ||
    take('aid-lift') ||
    null
  );
}
export function act(prior, view) {
  fields(view, ['round', 'room', 'carrying', 'humming', 'quiet', 'work', 'vessel']);
  const { round, room, carrying, humming, quiet, work, vessel } = view;
  check(Number.isInteger(round) && round >= 0 && flags(carrying, humming, quiet, work, vessel));
  check(['11c', '13', 'passage-13', 'passage-11c', 'retreat-safe'].includes(room));
  if (carrying) return 'carry';
  if (room === '11c') {
    if (!prior.recognized || round >= 3) return 'exit';
    return vessel ? 'body' : 'wait';
  }
  if (room !== '13' || quiet || !humming || round > 3) return 'exit';
  if (round < prior.waitRounds) return 'wait';
  if (!work) return round < 3 ? 'wait' : 'exit';
  return 'work';
}
export function leaveAfter(prior, round, stopped) {
  check(Number.isInteger(round) && round >= 0 && round <= 3 && flags(stopped));
  return !prior.hold && (stopped || round === 3);
}
