import assert from 'node:assert/strict';
// The controller gets the cleric's current view after the fire turns. No roll,
// crew activation bit, future clock or target score is supplied to the choice.
export function handover(s, { turn, action, closing }) {
  const visible = (id) => s.view(id).observation.visible;
  if (closing && visible('cleric').at === 'fire-safe' && !visible('cleric').fireOut) {
    turn('cleric', (v) => {
      const o = v.observation.visible;
      if (o.fireOut || o.at !== 'fire-safe') return;
      return v.attempts.find(
        (d) =>
          d.adapterId === 'cast:Create or Destroy Water' &&
          d.route === 'slot' &&
          d.rank === 3 &&
          d.target === 'center',
      );
    });
  }
  if (!visible('wizard').fireOut) return false;
  const hear = new Set();
  // Only witnesses actually available to this listener. A missing witness
  // doesn't cancel the request. Only the interviewer gets a reported claim.
  while (hear.size < 3) {
    const d = s.view('wizard').attempts.find((d) => d.adapterId === 'survivor-talk' && !hear.has(d.target));
    if (!d) break;
    if (!action('wizard', 'survivor-talk', (x) => x.target === d.target)) return false;
    hear.add(d.target);
  }
  return true;
}

export function verifyHandover({ events, game, r, first, policy, actions }) {
  const { relief, fireAt, coveDay } = r;
  const dropped = policy.fire.decline;
  const external = events.filter((e) => e.type === 'world' && e.declaration?.event === 'abandon');
  assert.equal(external.length, dropped ? 1 : 0);
  if (dropped) {
    assert.equal(relief.at, fireAt + policy.fire.wait);
    assert.equal(external[0].at, relief.at);
    assert.equal(relief.lost.length, 3);
    assert.equal(actions('rally').length, 0);
    assert.equal(actions('bucket').length, 0);
    assert.ok(r.fireOut && first);
  }
  const interviews = actions('survivor-talk').map((e) => [e.declaration.target, e.startedAt, e.at]);
  const claims = game.dialogues();
  assert.equal(claims.length, interviews.length);
  assert.equal(new Set(interviews.map((x) => x[0])).size, claims.length);
  assert.ok(claims.every((e) => e.status === 'resolved'));
  for (const [id, start, at] of interviews) {
    assert.ok(relief.rescued.includes(id) && start >= relief.at && at - start === 6 && at <= first.startedAt);
  }
  if (first) {
    assert.equal(interviews.length, relief.rescued.length);
    assert.equal(coveDay.briefings.length, 4);
    for (const b of coveDay.briefings) {
      assert.equal(b.facts.includes('friendly'), !dropped);
      assert.equal(b.facts.includes('hostile'), dropped);
      assert.equal(b.facts.includes('blue sapphire eyes'), !dropped);
      assert.equal(b.itinerary, null);
    }
  } else assert.equal(interviews.length, 0);
  const water = actions('cast:Create or Destroy Water');
  if (policy.rain === 'closing' && water.length) assert.ok(water[0].at >= relief.at && actions('quench').length === 0);
  return {
    interviews,
    stance: first ? (dropped ? 'hostile' : 'friendly') : null,
    external: external[0]?.at ?? null,
  };
}
