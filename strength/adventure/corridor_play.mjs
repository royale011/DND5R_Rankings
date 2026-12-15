// Only observe up to the first PC entering F2 or a genuine missing resolution.
// The party cannot see the next room or a future activation condition.
import assert from 'node:assert/strict';
export async function observe(q, { load, digest, state, start }) {
  const { openFrostwing } = await load('adventure/icecrown_finish');
  const measure = await load('adventure/aftermath_distance');
  const { ledger } = await load('adventure/draw_scopes');
  measure.reset();
  const h = openFrostwing({
    request: q.request,
    seed: q.seed,
    rounds: 8,
    pursuit: true,
    plan: 'mass',
    duty: 'relief',
  });
  const f = h.frost;
  const begin = start(h);
  const people = h.party.actors.map((x) => x.id);
  const ids = [...people, ...f.monsters.map((e) => e.id), 'Valithria'];
  const places = () => ids.map((x) => [x, f.space.copy(x)]);
  const initial = places();
  for (let block = 0; block < 3; block++) {
    if (block) f.resume(8);
    while (h.session.nativeActive && !f.paused && h.session.now < 150) h.session.advanceTo(h.session.now + 1);
    if (!f.paused) break;
  }
  assert.deepEqual(h.session.assessment().executionFaults, []);
  const r = h.resolution(),
    log = f.journal;
  const last = log.at(-1);
  assert.equal(last.kind, 'roster');
  const paid = log
    .filter((e) => e.kind === 'source-payment')
    .map((e) => [e.at, e.round, e.owner, e.id, e.spell, e.rank, e.channel]);
  const edges = h.session
    .audit()
    .flatMap((e) =>
      (e.changes ?? []).filter((x) => x.from === 'F1' && x.at === 'F2').map((x) => [e.at, x.id]),
    );
  const events = log.filter((e) =>
    [
      'initiative',
      'enemy-defeated',
      'retreat-ordered',
      'alarm',
      'pursuit-crossing',
      'unbound-effect',
      'offensive-cast',
      'pc-heal',
      'pc-hit',
      'attack',
      'dragon-damage',
      'chain',
      'Divine Surge',
      'area',
      'move',
      'main',
      'stand',
      'mortality',
      'terminal',
      'door-turn',
      'cunning-dash',
      'enemy-damage',
    ].includes(e.kind),
  );
  return {
    begin,
    initial,
    end: state(h),
    words: ledger(h.day),
    edges,
    paid,
    events,
    loc: places(),
    round: last.round,
    now: last.at,
    paused: f.paused,
    stop: r.status,
    gap: r.gap,
    foes: r.chamber.foes,
    dragon: r.dragon,
    tape: digest(log),
    moves: f.space.walk.records,
    ranges: measure.counts(),
  };
}
