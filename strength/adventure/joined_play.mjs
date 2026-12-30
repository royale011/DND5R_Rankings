import assert from 'node:assert/strict';
export async function observe(q, { load, start, state, digest }) {
  const { openFrostwing } = await load('adventure/icecrown_finish');
  const { ledger } = await load('adventure/draw_scopes');
  const { evidence, legs } = await load('adventure/receipt_hall');
  const distance = await load('adventure/aftermath_distance');
  distance.reset();
  const h = openFrostwing({
    request: q.request,
    seed: q.seed,
    rounds: 8,
    pursuit: true,
    plan: 'mass',
    duty: 'relief',
  });
  const f = h.frost,
    begin = start(h),
    log = f.journal;
  const ids = [...h.party.actors.map((m) => m.id), ...f.monsters.map((m) => m.id), 'Valithria'];
  const places = () => ids.map((x) => [x, f.space.copy(x)]);
  const initial = places(),
    views = [];
  for (let i = 0; i < 4; i++) {
    if (i) f.resume(8);
    while (h.session.nativeActive && !f.paused && h.session.now < 200) h.session.advanceTo(h.session.now + 1);
    const m = h.resolution();
    assert.equal(log.at(-1).kind, 'roster');
    views.push({
      now: log.at(-1).at,
      round: log.at(-1).round,
      team: state(h),
      dragon: m.dragon,
      cleared: m.chamber.allDefeated,
      delivered: m.delivered,
      stamp: digest(log),
      paused: f.paused,
    });
    if (!f.paused) break;
  }
  assert.deepEqual(h.session.assessment().executionFaults, []);
  const r = h.resolution();
  const edges = h.session
    .audit()
    .flatMap((e) =>
      (e.changes ?? []).filter((x) => x.from === 'F1' && x.at === 'F2').map((x) => [e.at, x.id]),
    );
  const paid = log
    .filter((e) => e.kind === 'source-payment')
    .map((e) => [e.at, e.round, e.owner, e.id, e.spell, e.rank, e.channel]);
  const events = log.filter((e) => !['roster', 'ammunition', 'source-payment'].includes(e.kind));
  const result = {
    begin,
    initial,
    end: state(h),
    loc: places(),
    tape: digest(log),
    views,
    round: log.at(-1).round,
    now: log.at(-1).at,
    events,
    edges,
    paid,
    words: ledger(h.day),
    geo: { moves: legs(f.space.walk), ranges: distance.counts() },
    stop: r.status,
    gap: r.gap,
    foes: r.chamber.foes,
    dragon: r.dragon,
    delivered: r.delivered,
    custody: r.custody,
    witnesses: evidence(h.session),
  };
  result.later = null;
  if (
    !r.gap &&
    r.dragon.alive &&
    r.dragon.bonds === 'unbound' &&
    r.chamber.allDefeated &&
    !r.delivered &&
    result.loc.slice(0, 4).every(([, p]) => p.zone === 'F2') &&
    result.end.every((m) => m[2] > 0 || m[3] || m[4])
  ) {
    // Only a separate, interruption-free control. The field result stays
    // at its own timestamp. Seal every mutable value before advancing it.
    const sealed = structuredClone(result);
    sealed.later = h.watch(h, 'relief', true, 'clear');
    return sealed;
  }
  return result;
}
