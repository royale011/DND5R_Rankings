// Independent observer. Read actual ownership through each link, including
// a village hand-off and incomplete or interrupted journeys.
import assert from 'node:assert/strict';
import { gems, atVillage } from './harbor.mjs';

export function delivery({ r, events, party, installed, policy, hash }) {
  const { nightAt, at, cardAssessment } = r;
  const cutoff = events.filter((e) => e.type === 'deadline');
  assert.equal(cutoff.length, 1);
  assert.ok(at >= nightAt && cutoff[0].at >= nightAt && at >= cutoff[0].at);
  const starts = events.filter((e) => e.type === 'start');
  const end = events.filter((e) => e.type === 'completion');
  const startHash = hash(starts.filter((e) => e.at < nightAt).map((e) => [e.at, e.actorId, e.declaration]));
  const changeHash = hash(
    end.filter((e) => e.at < nightAt).map((e) => [e.at, e.actorId, e.declaration, e.changes]),
  );
  const items = gems.map((id, i) => {
    let hold = null,
      place = i ? 'B13-hoard' : 'B6-room',
      taken = null,
      departure = null,
      completed = null,
      mounted = null,
      journey = null;
    const custody = [];
    for (const [step, e] of events.entries()) {
      if (
        e.type === 'start' &&
        e.adapterId === 'journey' &&
        e.actorId === hold &&
        place === 'cove' &&
        e.declaration.to === 'square'
      ) {
        assert.ok(taken !== null && party.includes(hold) && e.at < nightAt);
        assert.equal(journey, null);
        journey = { action: e.actionId, by: hold, at: e.at };
      }
      if (journey && journey.action === e.actionId && ['failure', 'interruption'].includes(e.type))
        journey = null;
      if (!['completion', 'world'].includes(e.type)) continue;
      for (const c of e.changes.filter((c) => c.id === id)) {
        assert.equal(c.oldHolder, hold);
        assert.equal(c.from, place);
        if (e.adapterId === 'take') {
          assert.equal(taken, null);
          assert.equal(e.actorId, c.holder);
          taken = e.at;
        } else if (e.adapterId === 'give') assert.equal(e.actorId, hold);
        else if (e.adapterId === 'journey' && c.at === 'square') {
          assert.ok(
            journey && journey.by === hold && journey.action === e.actionId && journey.at === e.startedAt,
          );
          assert.equal(c.holder, hold);
          assert.equal(e.at - journey.at, 7200);
          assert.ok(
            e.effects.some(
              (x) =>
                x.kind === 'observed' &&
                x.subject === id &&
                x.field === 'cove-return' &&
                x.value === 'on-time',
            ),
          );
          departure = journey.at;
          completed = e.at;
        } else if (e.adapterId === 'install') {
          assert.ok(
            completed !== null &&
              completed <= e.at &&
              mounted === null &&
              e.actorId === hold &&
              c.at === 'vane' &&
              c.holder === null,
          );
          mounted = e.at;
        }
        place = c.at;
        hold = c.holder;
        assert.ok(mounted !== null || party.includes(hold));
        custody.push([step, e.at, e.adapterId, place, hold]);
      }
    }
    assert.equal(mounted, installed[i]);
    return { taken, departure, completed, mounted, by: journey?.by ?? null, custody };
  });
  const completed = items.every((x) => x.mounted !== null && x.departure !== null && x.departure < nightAt);
  const strict = items.every((x) => x.mounted !== null && x.mounted < nightAt);
  const [, vane] = cardAssessment.parts;
  if (vane.value !== null) {
    assert.equal(vane.value, completed);
    assert.equal(r.pressure.parts[1].value, strict);
  } else assert.equal(r.pressure.parts[1].value, null);
  for (const e of starts.filter((e) => e.at >= nightAt)) {
    assert.ok(atVillage(e.adapterId === 'install' ? 'vane' : 'square', e.declaration));
  }
  assert.ok(
    end.filter((e) => e.at >= nightAt).every((e) => e.adapterId === 'journey' || e.startedAt >= nightAt),
  );
  return { nightAt, closed: cutoff[0].at, items, strict: r.pressure.parts[1].value, startHash, changeHash };
}
