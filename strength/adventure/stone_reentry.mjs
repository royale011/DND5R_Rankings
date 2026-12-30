import assert from 'node:assert/strict';
import { gear, source, transfer } from './stone_party.mjs';

export function checkClimb({ dc, face, second, bonus, skill, saveMod }, save) {
  const margin = Math.max(face, second ?? face) + bonus + skill - dc;
  const savingThrow = margin <= -5 ? save() : null;
  return {
    margin,
    savingThrow,
    result: margin >= 0 ? 'made' : savingThrow !== null && savingThrow + saveMod < 10 ? 'fell' : 'stalled',
  };
}

const order = ['warlock', 'rogue', 'wizard', 'cleric'];
// A declared local geometry. One check per traversal. A failed grip is
// observed ten feet from the departure edge, before the rest of the climb.
export function climb({ s, io, draw, opts, report, ropes, ids, dice }) {
  const kitchen = 'kitchen7';
  assert.ok(
    ids.every(
      (id) =>
        io.at(id) === 'lip' &&
        io.state(id).speed === 30 &&
        io.state(id).inventory.freeHand &&
        io.state(id).con === '' &&
        !io.state(id).prone,
    ),
  );
  const rogue = 'rogue',
    cleric = 'cleric';
  if (ropes.length) {
    assert.ok(ropes.length === 2 && ropes.every((id) => s.position(id).holder === rogue));
    for (const knot of ['join', 'anchor']) {
      for (let i = 0; ; i++) {
        if (i >= 32) return 'search-budget';
        io.turn(rogue);
        const face = draw(knot + '/' + i, 20),
          made = face + gear.dexteritySleight >= 10;
        const [e] = io.step(
          [rogue],
          knot,
          6,
          source('Rope'),
          made && knot === 'anchor'
            ? () =>
                ropes.map((entityId) => ({
                  kind: 'custody',
                  entityId,
                  at: 'lip',
                  fromHolder: rogue,
                  toHolder: null,
                }))
            : null,
          null,
          'main',
        );
        report.cache.knots.push({ at: e.at, event: e.id, knot, face, made });
        if (made) break;
        if (!opts.again) return 'observed-loose-knot';
      }
    }
    report.cache.secured = s.now;
  }
  function receipt(e) {
    const [edge] = e.effects;
    report.passages.push({
      id: e.actorId,
      living: !io.state(e.actorId).dead,
      event: e.id,
      from: edge.from,
      to: edge.to,
      at: e.at,
    });
  }
  function release() {
    // The caster deliberately releases the buff after the passage. No
    // indefinite concentration after movement, transfer or a new attempt.
    const actor = io.member(cleric).actor;
    if (actor.con)
      io.step(
        [cleric],
        'stop-concentrating',
        0,
        source(actor.con),
        null,
        () => {
          actor.con = '';
        },
        'free',
      );
  }
  function fall(id, down) {
    const from = down ? 'lip' : kitchen;
    const distance = down ? 70 : 10;
    const range = io.at('wizard') === from ? 10 : 70;
    const ff = opts.react ? io.slowFall(id, range, opts.sight) : null;
    if (ff) report.casts.push(ff);
    const impact = ff
      ? 0
      : Array.from({ length: distance / 10 }, (_, i) => draw('impact/' + i, 6)).reduce((a, b) => a + b);
    const coals = draw('coals', 6),
      actor = io.member(id).actor;
    const before = actor.hp,
      rd = dice[ids.indexOf(id)];
    assert.ok(before > 0 && io.state(id).inventory.held.length === 0);
    // Stop when the landing alerts area 5. No unbound rescue, further
    // initiative or additional preparation in the now-changed state.
    const [e] = io.step(
      [id],
      'land-in-coals',
      ff ? 6 * Math.ceil(distance / 60) : 0,
      source('kitchen'),
      (ctx) => (down ? [transfer(ctx, id, from, kitchen)] : []),
      () => {
        if (impact) {
          actor.hit(impact, rd);
          actor.prone = true;
        }
        if (actor.hp > 0) actor.hit(coals, rd);
        else if (!actor.dead) {
          actor.failures = (actor.failures ?? 0) + 1;
          if (actor.failures >= 3 || coals >= actor.p.hp) actor.dead = true;
        }
        if (!actor.hp) actor.prone = true;
      },
    );
    if (down) receipt(e);
    report.fall = {
      id,
      at: e.at,
      event: e.id,
      down,
      distance,
      impact,
      coals,
      slow: !!ff,
      before,
      hp: actor.hp,
      dead: !!actor.dead,
      failures: actor.failures ?? 0,
      alert: 'cave5',
    };
    return 'fall-alert';
  }

  for (const down of [true, false]) {
    const from = down ? 'lip' : kitchen,
      to = down ? kitchen : 'lip';
    for (const id of order) {
      let buff = null;
      const spell =
        opts.replace && down && id === order[0]
          ? 'Enhance Ability'
          : opts.guide && (down || !opts.upQuiet)
            ? 'Guidance'
            : null;
      for (let i = 0; ; i++) {
        if (i >= 32) return 'search-budget';
        assert.equal(io.at(id), from);
        if (ropes.length) assert.ok(report.cache.secured && ropes.every((r) => s.position(r).at === 'lip'));
        if (spell && (!buff || s.now + 6 >= buff.until)) {
          release();
          const paid = io.cast(spell, id);
          assert.ok(paid);
          buff = { ...paid, until: paid.at + (spell === 'Guidance' ? 60 : 3600) };
          report.casts.push(buff);
          if (!down && opts.hearing === 'voice') return 'voice-contact-unbound';
        }
        const [e] = io.step([id], 'test-grip', 6, source('kitchen'));
        if (buff) assert.ok(e.at < buff.until && io.state(cleric).con === buff.spell);
        const tag = [from, id, i].join('/') + '/';
        const input = {
          dc: ropes.length ? 5 : 15,
          skill: io.state(id).mod.Athletics,
          face: draw(tag + 'grip', 20),
          second: spell === 'Enhance Ability' ? draw(tag + 'advantage', 20) : null,
          bonus: spell === 'Guidance' ? draw(tag + 'guidance', 4) : 0,
          saveMod: io.member(id).actor.p.save[0],
        };
        const outcome = checkClimb(input, () => draw(tag + 'save', 20));
        report.checks.push({ at: e.at, event: e.id, from, id, spell, attempt: i, ...input, ...outcome });
        if (outcome.result === 'fell') return fall(id, down);
        if (outcome.result === 'made') {
          const [move] = io.move([id], to, 30, source('kitchen'), 'finish-climb');
          receipt(move);
          if (down && opts.hearing === 'arrival') return 'arrival-contact-unbound';
          release();
          break;
        }
        // A protected slip still costs an action to regain the starting
        // ledge. Never retry a completed passage or a fall under alarm.
        io.step([id], 'regain-ledge', 6, source('kitchen'));
        if (!opts.again) return 'observed-no-progress';
      }
    }
    assert.ok(ids.every((id) => io.at(id) === to));
  }
  return null;
}
