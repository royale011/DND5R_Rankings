import assert from 'node:assert/strict';
const B = 'warlock',
  G = 'rogue',
  H = 'cleric',
  W = 'wizard',
  ids = [W, H, B, G];
const first = 'B6-gem',
  second = 'B13-gem';
export function complete(s, prior, settings) {
  const { last } = prior;
  const pos = (id) => s.session.position(id);
  const at = (id) => pos(id).at;
  const member = (id) => s.party.actors.find((m) => m.id === id).actor;
  const before = s.session.audit().length;
  function state() {
    return {
      at: s.session.now,
      people: ids.map((id) => {
        const a = member(id);
        return [
          id,
          at(id),
          a.hp,
          !!a.dead,
          !!a.stable,
          a.successes,
          a.failures,
          a.con || null,
          [...a.slots],
          a.temp,
        ];
      }),
      gems: [first, second].map((k) => [k, at(k), pos(k).holder]),
    };
  }
  const initial = state();
  const reserve = ids.map((id) => [
    id,
    ...['Dimension Door', 'Healing Word', 'Arcane Eye', 'Sending', 'Invisibility', 'Polymorph'].filter(
      (k) => member(id).prepared.has(k),
    ),
  ]);
  let aid = [];
  const output = (stage) => {
    const log = s.session.audit().slice(before);
    assert.deepEqual(s.session.assessment().executionFaults, []);
    const r = s.result();
    return {
      prior,
      after: {
        rankEligible: false,
        stage,
        initial,
        reserve,
        aid,
        end: state(),
        falls: s.league.floor.events,
        record: s.league.report(),
        boundaries: s.league.checkpoints().boundaries,
        reach: r.coveDay.reach,
        fire: r.victims.map((v) => [v.id, v.hp, v.dead, v.at]),
        actions: log
          .filter((t) => t.type === 'completion' && ids.includes(t.actorId))
          .map((t) => [
            t.actorId,
            t.actionId,
            t.adapterId,
            t.channel,
            t.startedAt,
            t.at,
            t.declaration.item ?? t.declaration.to ?? null,
            t.declaration.companion ?? null,
            t.changes
              .filter((x) => ids.includes(x.id) || x.id === first || x.id === second)
              .map((x) => [x.id, x.from, x.at, x.oldHolder, x.holder]),
          ]),
        debits: log
          .filter((t) => t.type === 'payment')
          .map((t) => [
            t.actorId,
            t.actionId,
            t.at,
            t.accepted,
            t.before[t.actorId].state.slots,
            t.after[t.actorId].state.slots,
          ]),
        jumps: log
          .filter((t) => t.type === 'completion' && t.adapterId === 'cast:Dimension Door')
          .map((t) => t.information[0]),
      },
    };
  };
  assert.ok(['guide-contact', 'hand-contact', 'entry-contact'].includes(last.stage));
  settings.expiry = prior.log.veil.until;
  if (last.stage === 'entry-contact') s.entryFight(B);
  s.league.proceed(s);
  const result = s.league.report();
  if (result.status === 'pending' || result.status === 'lost') return output('lair');
  if (!ids.every((id) => at(id) === 'cove')) return output('split');
  aid = s.league.coast.resolve(s);
  const courier = pos(second).holder;
  if (![B, G, W].includes(courier)) return output('withdrawn');
  assert.ok(member(courier).hp > 0);
  assert.equal(pos(first).holder, H);
  s.session.advanceTo(Math.max(s.session.now, ...ids.map((id) => s.session.nextOwnTurnAt(id))));
  if (s.session.now >= prior.night) return output('night');
  s.journey(member(G).hp ? ids : [H, courier], 'square');
  const call = (v, op, ok = () => true) => v.attempts.find((d) => d.adapterId === op && ok(d));
  for (const [id, item] of [
    [H, first],
    [courier, second],
  ]) {
    s.sceneTurn(id, (v) =>
      at(id) === 'vane' ? null : (call(v, 'move', (d) => d.to === 'vane') ?? call(v, 'dash')),
    );
    assert.equal(at(id), 'vane');
    s.sceneTurn(id, (v) => call(v, 'install', (d) => d.item === item && d.channel === 'free'));
    assert.equal(at(item), 'vane');
    assert.equal(pos(item).holder, null);
  }
  return output('installed');
}
