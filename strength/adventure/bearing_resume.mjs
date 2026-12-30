// Inserted inside fieldTrip. Reuse its exact actions, original direction,
// current guard positions and observed picture. No new spell grants.
function resume(s, r, first) {
  const fall = aftermathRun.settle(s, { ...r, night: first.night });
  const start = watch.log.length,
    origin = legs.length,
    trail = [];
  function done(status) {
    const info = fall.end();
    assert.deepEqual(info.faults, []);
    return {
      ...info,
      status,
      legs: legs.slice(origin),
      trail,
      watch: watch.log.slice(start),
      report: form.read(),
      picture: structuredClone(picture),
      hides: hides.slice(r.hides.length),
      course: typeof course === 'undefined' ? null : course.report(s),
    };
  }
  if (!fall.wake) return done(a.dead ? 'dead' : 'stable');
  assert.ok(direction === 1 && a.hp === 1);
  reason = null;
  for (let n = 0; i !== 45; n++) {
    assert.ok(n < 4);
    const here = i;
    s.sceneTurn(W, (v) => {
      if (!fall.airborne()) return fall.choose(v);
      if (i === 45) return;
      return (
        v.attempts.find((x) => x.adapterId === move.id) ?? v.attempts.find((x) => x.adapterId === 'dash')
      );
    });
    const turn = s.turns().at(-1);
    trail.push([turn.at, here, i, turn.moved, turn.movementBudget]);
    assert.ok(fall.airborne() && i > here);
    if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(W));
    watch.act(i, 100 + n);
    if (!a.hp) {
      const stage = done('down-again');
      const extra = aftermathRun.settle(s, {
        i,
        night: first.night,
        join,
        watch: watch.log,
        outcome: 'down',
      });
      stage.second = extra.end();
      return stage;
    }
  }
  if (watch.visible(i)) return done('pursued');
  assert.ok(!watch.poison());
  for (let n = 0; n < 2 && !dc; n++)
    s.sceneTurn(W, (v) => v.attempts.find((x) => x.adapterId === hide.id));
  if (!dc) return done('outside-cover');
  for (let n = 0; i < cove && !reason; n++) {
    assert.ok(n < 8);
    const here = i;
    s.sceneTurn(W, (v) => {
      if (reason || i === cove) return;
      return (
        v.attempts.find((x) => x.adapterId === move.id) ?? v.attempts.find((x) => x.adapterId === 'dash')
      );
    });
    const turn = s.turns().at(-1);
    trail.push([turn.at, here, i, turn.moved, turn.movementBudget]);
    assert.ok(i > here);
  }
  if (reason) return done('seen-out-' + reason);
  s.sceneTurn(W, (v) => v.attempts.find((x) => x.adapterId === 'wing-revert'));
  s.session.advanceTo(s.session.nextOwnTurnAt(W));
  s.execute(W, speak.id);
  if (picture.report.bearing) h.day.receiveWalk(picture.report);
  return done('reported');
}
