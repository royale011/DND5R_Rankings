function escape(s, r, first) {
  const begin = s.session.audit().length,
    mark = legs.length,
    trail = [];
  const turn = (f) => s.sceneTurn(W, f);
  alert.open(first, r);
  dc = null;
  direction = 1;
  reason = null;
  function finish(status) {
    const audit = s.session.audit().slice(begin);
    assert.deepEqual(s.session.assessment().executionFaults, []);
    return {
      status,
      location: at(W),
      at: clock(),
      hp: a.hp,
      temp: a.temp,
      dead: a.dead,
      slots: [...a.slots],
      wild: a.wild,
      con: a.con || null,
      actions: audit
        .filter((x) => x.type === 'completion' && x.actorId === W)
        .map((x) => [x.at, x.actionId, x.adapterId, x.channel, x.declaration.to ?? null]),
      costs: audit
        .filter((e) => e.type === 'payment')
        .map((e) => [
          e.actionId,
          e.actorId,
          e.at,
          e.accepted,
          e.before[e.actorId].state.slots,
          e.after[e.actorId].state.slots,
        ]),
      trail,
      legs: legs.slice(mark),
      jump,
      report: form.read(),
      picture,
      course: course.report(s),
      ...alert.report(),
    };
  }
  for (let j = 1; at(W) !== 'cove'; j++) {
    assert.ok(j <= 6 && clock() < first.night);
    s.session.advanceTo(s.session.nextOwnTurnAt(W));
    alert.begin(j);
    if (!a.hp) return finish('down');
    const origin = i;
    if (form.wizard) {
      boarding = true;
      turn((v) => v.attempts.find((x) => x.adapterId === back.id));
      boarding = false;
      assert.ok(jump && at(W) === 'cove');
    } else {
      turn((v) => {
        if (i === cove) return;
        return (
          v.attempts.find((x) => x.adapterId === move.id) ??
          v.attempts.find((x) => x.adapterId === 'dash')
        );
      });
      const rec = s.turns().at(-1);
      assert.ok(i > origin);
      trail.push([rec.at, origin, i, rec.moved, rec.movementBudget]);
      alert.end();
      if (!a.hp) return finish('down');
    }
  }
  if (form.wizard) return finish('ready');
  turn((v) => v.attempts.find((x) => x.adapterId === 'wing-revert'));
  if (!picture) return finish('unmeasured');
  s.session.advanceTo(s.session.nextOwnTurnAt(W));
  s.execute(W, speak.id);
  assert.ok(picture.report.bearing);
  h.day.receiveWalk(picture.report);
  return finish('reported');
}
