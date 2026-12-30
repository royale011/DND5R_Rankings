import assert from 'node:assert/strict';
import { W, B, stone } from './vigil_knowledge.mjs';

// Synchronize the two locations. Shore care does not consume or grant a
// defender's turn. The old withdrawal is a prefix of this actual session.
export function second(s, first) {
  const v = s.league.vigil,
    d = v.defender,
    b = s.league.encounter();
  const cut = s.session.audit().length;
  const prior = first.after;
  const start = s.session.now,
    exposed = b.reveal().tape.length;
  const marks = s.league.report().shields.length;
  assert.ok(s.session.position(stone).holder === null && prior.end.at === start && b.round >= 1);
  d.start(prior);
  d.advance();
  const aid = s.league.coast.resolve(s, () => d.advance());
  const ready = v.state();
  const turn = d.report().epoch;
  function out(stage) {
    const log = s.session.audit().slice(cut),
      report = s.league.report(),
      battle = b.reveal();
    const post = log.filter(
      (e) => e.type === 'completion' || (e.type === 'world' && e.adapterId === 'vigil-hold'),
    );
    assert.deepEqual(s.session.assessment().executionFaults, []);
    return {
      first,
      after: {
        stage,
        rankEligible: false,
        aid,
        shore: ready,
        exitRound: turn.round,
        defender: d.report(),
        ...v.report(),
        end: v.state(),
        shields: report.shields.slice(marks),
        state: battle.final,
        defeated: battle.defeated,
        round: battle.round,
        tape: battle.tape.slice(exposed),
        entries: post.map((e) => [
          e.actorId,
          e.actionId,
          e.adapterId,
          e.channel ?? null,
          e.startedAt,
          e.at,
          e.declaration?.item ?? e.declaration?.to ?? null,
          e.changes
            .filter((t) => [stone, 'B6-gem', W, B, 'cleric', 'rogue'].includes(t.id))
            .map((t) => [t.id, t.from, t.at, t.oldHolder, t.holder]),
        ]),
        debits: log
          .filter((e) => e.type === 'payment')
          .map((e) => [
            e.actorId,
            e.actionId,
            e.at,
            e.accepted,
            e.before[e.actorId].state.slots,
            e.after[e.actorId].state.slots,
          ]),
      },
    };
  }
  function tick() {
    s.session.advanceTo(s.session.now + 6);
    d.advance();
  }
  if (!d.location()) {
    if (!d.report().turns.length) tick();
    return out('no-location');
  }
  while (s.session.now < Math.max(...[W, B].map((id) => s.session.nextOwnTurnAt(id)))) tick();
  const agree = s.view(W).attempts.find((x) => x.adapterId === 'vigil-agree');
  if (!agree) return out('not-funded');
  s.execute(W, agree);
  d.advance('before-pilot');
  const round = turn.round + (s.session.now - start) / 6;
  assert.ok(round > turn.round);
  b.addWizard(s.party.actors.find((u) => u.id === W).actor);
  const result = v.visit(s, round);
  if (result === 'returned' || result === 'collision') v.treat(s);
  if (result !== 'returned') return out(result);
  return out(v.conclude(s) ? 'installed' : 'empty');
}
