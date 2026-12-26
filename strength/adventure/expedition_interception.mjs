// One bounded first-contact comparison. This starts ONLY after the named
// investigator has arrived. It does not close a mission or assume a whole
// garrison walks up one by one. No later round is inferred.
import assert from 'node:assert/strict';
import { binding } from './mountain_turns.mjs';
import { rule } from './expedition_pack.mjs';

export function intercept({ s, io, alarm, opts, report, draw, incident }) {
  const guard = alarm.guard;
  assert.equal(s.position(guard).at, 'kitchen7');
  // Do not skip another dying creature's turn or invent an evacuation.
  // The medical clock runs to the observed handoff, including simultaneous
  // completion; unconscious patients require a full combat continuation.
  const side = alarm.atBottom;
  if (side.some((x) => io.state(x).hp === 0)) return 'patient-at-contact';
  const first = (report.interception = { at: s.now });
  const stats = binding.monsters.Orc;
  assert.ok(stats.init === 1 && stats.save[0] === 3 && stats.save[4] === 0);
  const eligible = [...side, guard].map((id, i) => {
    const dex = id === guard ? stats.init : io.state(id).stat[1];
    const face = draw('initiative/' + id, 20);
    return { id, dex, face, total: face + dex, order: i };
  });
  // Project tie break announced before the roll. One explicitly assigned
  // observer, everyone downstairs can see the observer and vice versa.
  eligible.sort((a, b) => b.total - a.total || a.order - b.order);
  first.initiative = eligible;
  const prior = eligible
    .slice(
      0,
      eligible.findIndex((x) => x.id === guard),
    )
    .map((x) => x.id);
  const cleric = prior.includes('cleric');
  const spell = 'Command';
  first.canTry =
    cleric && io.state('cleric').prepared.includes(spell) && io.state('cleric').slots.some((x) => x > 0);
  if (opts.intervene && first.canTry) {
    const paid = io.cast(spell, guard, (ctx, rank) => {
      const face = draw('halt', 20);
      const dc = io.member('cleric').actor.p.dc;
      first.command = { at: ctx.now, dc, face, modifier: stats.save[4], rank, halt: face + stats.save[4] < dc };
    });
    assert.ok(paid);
    report.casts.push(paid);
  }
  // Others hold their positions in this particular comparison. Capturing
  // intruders is possible in the chapter; it is not a scripted guard tactic.
  // The investigator reaches the first entrant still present with a free hand.
  const target = report.passages.find((x) => x.to === 'kitchen7' && side.includes(x.id)).id;
  const mark = s.now;
  assert.ok(mark <= first.at + 6 && target && io.at(target) === 'kitchen7');
  incident.schedule(mark, rule('Unarmed Strike'), 'first-interception', (ctx) => {
    first.opportunity = ctx.now;
    if (first.command?.halt) return;
    const dc = 8 + stats.save[0] + 2;
    const save = io.member(target).actor.p.save;
    const mod = Math.max(save[0], save[1]),
      face = draw('grab/' + target, 20);
    first.attempt = { target, dc, mod, face, held: face + mod < dc };
  });
  s.advanceTo(mark);
  assert.ok(first.opportunity === mark);
  if (first.attempt?.held) return 'first-grab-held';
  return first.command?.halt ? 'first-turn-halted' : 'first-grab-escaped';
}
