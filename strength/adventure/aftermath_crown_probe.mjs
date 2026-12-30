import assert from 'node:assert/strict';
export async function observe(q, { load, digest, state, start }) {
  const { openFrostwing } = await load('adventure/icecrown_finish');
  const ranges = await load('adventure/aftermath_distance');
  ranges.reset();
  const h = openFrostwing({ seed: q.seed, plan: q.opening, rounds: 6, pursuit: false });
  const begin = start(h);
  const views = [];
  for (let i = 0; i < 4; i++) {
    if (i) h.frost.resume(6);
    h.session.advanceTo(180);
    const m = h.resolution(),
      tape = h.frost.journal;
    const last = tape.at(-1);
    assert.equal(last.kind, 'roster');
    views.push({
      now: last.at,
      round: last.round,
      status: m.status,
      team: state(h),
      paused: h.frost.paused,
      dragon: m.dragon,
      chamber: m.chamber.allDefeated,
      delivered: m.delivered,
      phase: tape.length,
      stamp: digest(tape),
    });
    if (!h.frost.paused) break;
  }
  const end = h.resolution(),
    log = h.frost.journal;
  const paid = log
    .filter((e) => e.kind === 'source-payment')
    .map((e) => [e.at, e.round, e.owner, e.id, e.spell, e.rank, e.channel]);
  const events = log.filter((e) =>
    [
      'pc-heal',
      'mass-heal-portion',
      'after-check',
      'after-heal',
      'mortality',
      'heal',
      'crystal-gift',
      'crystal-handoff',
      'unbound',
      'Rend',
      'enemy-defeated',
      'cast-interrupted',
    ].includes(e.kind),
  );
  const frames = log
    .filter((e) => e.kind === 'roster')
    .map((e) => [e.at, e.round, e.owner, e.crew, e.liberated, e.dragonHP, e.hostile]);
  const loc = h.party.actors.map((a) => [a.id, h.frost.space.copy(a.id)]);
  assert.deepEqual(h.session.assessment().executionFaults, []);
  return {
    begin,
    end: state(h),
    views,
    now: log.at(-1).at,
    round: log.at(-1).round,
    stop: end.status,
    paused: h.frost.paused,
    gap: end.gap ? [String(end.gap)] : [],
    custody: end.custody,
    frames,
    loc,
    events,
    paid,
    tape: digest(log),
    geo: { moves: h.frost.space.walk.records, ranges: ranges.counts() },
  };
}
