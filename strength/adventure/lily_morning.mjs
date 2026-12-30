// Optional time, explicitly conditioned on the group having somewhere to rest.
// Nobody sees the next number, the remaining HP of the enemy, or a score.
import assert from 'node:assert/strict';
export const settings = {
  guard: { opportunities: 0, style: 'guard' },
  normalBreak: { opportunities: 1, always: true, style: 'guard' },
  middle: { opportunities: 1, style: 'guard' },
  highOnly: { opportunities: 1, high: true, style: 'guard' },
  multiple: { opportunities: 3, style: 'guard' },
  hunt: { opportunities: 3, high: true, style: 'guard' },
  once: { opportunities: 1, style: 'guardOne' },
  singleUse: { opportunities: 0, style: 'guardOne' },
  low: { opportunities: 1, style: 'guardLow' },
  high: { opportunities: 1, style: 'guardHigh' },
  mirror: { opportunities: 1, style: 'guardMirror' },
  reverse: { opportunities: 0, style: 'guardMirror' },
  late: { opportunities: 1, high: true, style: 'guard', close: 60 * 60 - 1 },
};
export function reserve(session, out, policy) {
  const opt = settings[policy];
  assert.ok(
    opt && session.forecast && session.actors.length === 4 && session.actors.every((t) => t.hp > 0),
  );
  const initial = session.now;
  out.waits = 0;
  out.missed = false;
  for (let j = 0; j < opt.opportunities; j++) {
    const [shown] = session.forecast.known;
    assert.ok(shown >= 1 && shown <= 20);
    if (!opt.always && (shown >= 15 || (!opt.high && shown <= 6))) break;
    const before = session.now;
    if (!session.pause('short')) break;
    assert.equal(session.now, before + 3600);
    out.waits++;
  }
  out.added = session.now - initial;
  out.missed = opt.close !== undefined && out.added > opt.close;
  return !out.missed;
}
