import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { payments } from './contest_actions.mjs';
import { stream } from './contest_rounds.mjs';
import { way, hearing } from './treasury_track.mjs';
import { witnessed } from './wing_memory.mjs';
const B = 'warlock',
  G = 'rogue',
  H = 'cleric',
  W = 'wizard';
const word = 'Healing Word',
  dd = 'cast:Dimension Door';
export function reenter(h) {
  const { clock, member, at, able, leaseFor, operation, channelFree, seed, rule } = h;
  const actor = (id) => member(id).actor;
  const heals = [],
    random = stream(seed);
  let open = false;
  const offer = (o) =>
    !open ||
    o.actorId !== B ||
    !leaseFor(B) ||
    at(B) !== 'trail-65' ||
    !channelFree(B, 'bonus') ||
    !able(B) ||
    actor(B).hp >= actor(B).p.hp
      ? []
      : payments(member(B)).filter(
          (x) => x.claim.spell === word && x.claim.rank === 3 && x.channel === 'bonus',
        );
  const mend = operation('wing-word', '5etools-src/data/spells/spells-xphb.json#/spell/180', {
    propose: offer,
    precheck(o, d) {
      assert.ok(offer(o).some((x) => same(x, h.clean(d))));
      return {
        channel: 'bonus',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(B).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && at(B) === 'trail-65');
      return { ok: true, apply: true, payload: Array.from({ length: 6 }, () => random('wing/word', 4)) };
    },
    apply(ctx, { payload: dice }) {
      const a = actor(B),
        before = a.hp,
        mod = a.p.prime;
      h.heal(
        a,
        dice.reduce((s, x) => s + x, mod),
      );
      a.bonus = false;
      heals.push({
        at: clock(),
        before,
        after: a.hp,
        mod,
        dice,
        id: ctx.actionId,
        voice: hearing(seed, at(B), 'word/' + heals.length),
      });
    },
  });
  function run(s, first, probe, retreat, plan) {
    const position = (id) => s.session.position(id);
    const start = s.session.audit().length,
      when = clock();
    const image = witnessed(rule, probe, retreat, plan.recall);
    const snapshot = () =>
      [W, H, B, G].map((id) => [
        id,
        at(id),
        actor(id).hp,
        [...actor(id).slots],
        actor(id).con || null,
        actor(id).temp,
      ]);
    const before = snapshot();
    let veil = null;
    const find = (v, op, test = () => true) => v.attempts.find((x) => x.adapterId === op && test(x));
    const turn = (id, op, test) => {
      let used = false;
      s.sceneTurn(id, (v) => {
        if (used) return;
        const d = find(v, op, test);
        if (d) used = true;
        return d;
      });
      return used;
    };
    const done = (stage, departure = null) => {
      const events = s.session.audit().slice(start);
      assert.deepEqual(s.session.assessment().executionFaults, []);
      return {
        halt: plan.halt,
        when,
        before,
        veil,
        after: snapshot(),
        image,
        heals,
        departure,
        stage,
        at: clock(),
        gem: position('B6-gem'),
        actions: events
          .filter((e) => e.type === 'completion' && [B, G].includes(e.actorId))
          .map((e) => [
            e.actionId,
            e.actorId,
            e.adapterId,
            e.channel,
            e.startedAt,
            e.at,
            e.declaration.to ?? null,
            e.declaration.target ?? null,
            e.declaration.companion ?? null,
          ]),
        spells: events
          .filter((e) => e.type === 'payment')
          .map((e) => [
            e.actionId,
            e.actorId,
            e.at,
            e.accepted,
            e.before[e.actorId].state.slots,
            e.after[e.actorId].state.slots,
          ]),
        doors: events
          .filter((e) => e.type === 'completion' && e.adapterId === dd)
          .map((e) => e.information[0]),
      };
    };
    assert.ok(!h.day.memory.known(B) && at(B) === 'cove' && !actor(B).con && actor(B).hp === retreat.hp);
    if (!image) return done(probe.outcome === 'view' ? 'insufficient' : 'no-sight');
    h.day.memory.keep(image);
    assert.ok([G, H, W].every((id) => !h.day.memory.known(id)));
    assert.ok(turn(G, 'give', (v) => v.item === 'B6-gem' && v.target === H && v.channel === 'free'));
    assert.ok(position('B6-gem').holder === H);
    assert.ok(turn(B, 'compare-sapphire'));
    // Even when the caster is poisoned through the start of the next
    // fungus turn, several complete turns elapse before the first heal.
    const travel = (path) => {
      for (const target of path)
        for (const id of [B, G]) assert.ok(turn(id, 'move', (d) => d.to === target));
    };
    travel(way.slice(1));
    if (plan.veil) {
      assert.ok(turn(B, 'west-veil', (d) => d.target === G));
      veil = s.west.report().veil;
      assert.ok(veil.second && !hearing(seed, at(B), 'recast').heard);
    } else s.sceneTurn(B, () => null);
    for (let i = 0; i < plan.wait; i++) {
      const t = actor(B);
      const ask = i < plan.casts && t.hp * 2 <= t.p.hp;
      open = ask;
      if (ask) assert.ok(turn(B, mend.id));
      else s.sceneTurn(B, () => null);
      open = false;
    }
    const site = plan.site;
    assert.ok(way.includes(site));
    travel(way.slice(way.indexOf(site)).reverse().slice(1));
    if (heals.some((v) => v.voice.heard)) return done('sound');
    if (
      ![G, B].every((id) => able(id) && at(id) === site) ||
      actor(B)
        .slots.slice(3)
        .reduce((a, v) => a + v, 0) < 2
    )
      return done('no-return');
    s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(G)));
    const permit = find(s.view(G), 'offer-passage', (d) => d.to === B);
    if (!permit) return done('no-agreement');
    s.execute(G, permit);
    if (!turn(B, dd, (d) => d.rank === 4 && d.to === 'B13-entry' && d.companion === G))
      return done('no-jump');
    const voice = hearing(seed, site, 'door');
    assert.ok(first.night > clock());
    return done(at(B) === 'B13-entry' && at(G) === at(B) ? 'arrived' : 'collision', voice);
  }
  return { adapters: [mend], run };
}
