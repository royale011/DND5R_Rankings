// The gate is the last declared observation before a search. Never pass
// a missing character's true position to the speaking or route policy.
import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { profiles } from './dens_guards.mjs';
import { lane } from './bearing_lane.mjs';
import { track, clear, zones, cove } from './dens_board.mjs';
import { S, H, G, P, M, ref, hail } from './signal_hail.mjs';
import { responders } from './signal_party.mjs';
export function relief(h, world, form, warning, pos) {
  const cfg = h.situation.signal,
    R = cfg.responder;
  const mail = hail(h),
    aid = responders(h, world, form, mail);
  const { at, able, clock, leaseFor, seed, rule, member } = h;
  const random = stream(seed);
  const actor = (id) => member(id).actor;
  let saying = false,
    start = 0;
  let order = null;
  const fire = [],
    rounds = [];
  const call = h.action(
    'signal-call',
    ref,
    (o) =>
      o.actorId === S && saying && able(S) && form.active() && leaseFor(S) && !mail.cue() && !!warning()
        ? [{ channel: 'free' }]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      mail.send(pos(), warning(), ctx.actionId);
      leaseFor(S).uttered = true;
    },
  );
  function offer(v, when) {
    if (cfg.when !== when || mail.cue()) return;
    return v.attempts.find((d) => d.adapterId === call.id);
  }
  const here = (id) => aid.loc(id);
  function begin(s) {
    start = s.session.audit().length;
    saying = true;
  }
  function mark(s) {
    saying = false;
    if (!cfg.stay && mail.cue() && mail.understood(R) && clock() >= mail.cue().at + 6) aid.act(s);
  }
  function within(v, id) {
    const i = here(id);
    if (i < 51 || i >= M || !able(id)) return false;
    if (v.post === 'vault') return i <= 74 && clear(v.point, track[i]);
    return lane(v.point, track[i], i);
  }
  function shot(v, id, k, tick) {
    const i = here(id),
      a = actor(id),
      bird = id === S && form.active();
    const base = bird ? (form.moon ? 13 + a.p.stat[4] : 11) : 10 + a.p.stat[1];
    const feet = rule.distance(v.point, track[i]);
    const token = ['signal', tick, v.id, id, k].join('/');
    const prone = aid.prone(id);
    const low =
      (feet > v.normal || feet <= 5 || (prone && feet > 5) || (id === R && aid.concealed())) &&
      !(prone && feet <= 5);
    const ds = Array.from({ length: low ? 2 : 1 }, () => random(token + '/check', 20));
    const n = Math.min(...ds),
      hit = n === 20 || (n !== 1 && n + v.bonus >= base);
    const d = (tag, count, sides) =>
      Array.from({ length: count * (n === 20 ? 2 : 1) }, () => random(token + tag, sides));
    const normal = hit ? d('/base', v.n, v.sides) : [],
      extra = hit && v.type === 'poison' ? d('/extra', 6, 6) : [];
    const amount = hit ? [...normal, ...extra].reduce((n, x) => n + x, v.add) : 0;
    const before = [a.hp, a.temp];
    const dim = id === R && aid.concealed(),
      checks = [];
    if (hit)
      world(() =>
        a.hit(amount, {
          die: (n) => random(token + '/other', n),
          test: (dc) => {
            const die = random(token + '/focus', 20);
            checks.push([die, dc, a.p.save[2]]);
            return die + a.p.save[2] >= dc;
          },
        }),
      );
    fire.push({
      at: clock(),
      tick,
      id,
      i,
      from: v.point,
      who: v.id,
      k,
      feet,
      base,
      prone,
      dim,
      checks,
      ds,
      normal,
      extra,
      amount,
      before,
      after: [a.hp, a.temp],
    });
    aid.fall();
  }
  // Original posts retain their positions. Only the actual vocal alarm
  // and a personally understood signal can establish the B2 warning.
  function postTurn(g, tick) {
    for (const man of g.people) {
      const warned =
        man.post === 'vault' ||
        warning().call.listeners.some((x) => x[0] === man.id && x[3]) ||
        mail.understood(man.id);
      const v = man.post === 'vault' ? { ...man, point: warning().positions[man.id] } : man;
      const target = [S, R].find((id) => {
        if (!(warned || id === R || !form.active()) || !within(v, id)) return false;
        const feet = rule.distance(v.point, track[here(id)]);
        // For an invisible responder a present sound, not a remembered
        // square, is needed before the post can act.
        return feet <= v.range && (id !== R || !aid.concealed() || aid.audible(clock(), feet));
      });
      if (!target) continue;
      for (let k = 0; k < v.attacks && able(target); k++) shot(v, target, k, tick);
    }
  }
  const home = (id) => at(id) === 'cove';
  function report(s, status) {
    const log = s.session.audit().slice(start);
    assert.deepEqual(s.session.assessment().executionFaults, []);
    return {
      status,
      order,
      mail: mail.report(),
      aid: aid.read(),
      fire,
      rounds,
      at: clock(),
      rankEligible: false,
      people: [S, R].map((id) => {
        const a = actor(id);
        return {
          id,
          role: member(id).identity,
          hp: a.hp,
          temp: a.temp,
          wild: a.wild,
          slots: [...a.slots],
          dead: a.dead,
          stable: a.stable,
          success: a.successes,
          fail: a.failures,
          site: at(id),
          con: a.con || null,
        };
      }),
      moves: log
        .filter((x) => x.type === 'completion' && x.adapterId.startsWith('signal-'))
        .map((x) => [
          x.at,
          x.actorId,
          x.actionId,
          x.adapterId,
          x.channel,
          x.declaration.to ?? null,
          x.changes.filter((t) => [R, S].includes(t.id)).map((t) => [t.id, t.from, t.at]),
        ]),
      costs: log
        .filter((x) => x.type === 'payment' && x.actorId === R)
        .map((x) => [x.at, x.actionId, x.accepted, x.before[R].state.slots, x.after[R].state.slots]),
    };
  }
  function cover(s) {
    // Once the returning scout has crossed the appointed post the
    // responder can return along the already travelled approach.
    if (!home(S) || !aid.joined() || home(R)) return;
    for (let j = 0; j < 6 && !home(R); j++) {
      s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(R)));
      aid.act(s);
    }
    assert.ok(home(R));
  }
  function settle(s, escape) {
    if (!escape) return null;
    saying = false;
    if (home(S)) {
      cover(s);
      return report(s, 'returned');
    }
    assert.ok(!actor(S).hp && !form.wizard);
    aid.fall();
    const due = s.session.nextOwnTurnAt(S);
    const notice = mail.understood(R) ? mail.cue().at + 6 : mail.order().limit;
    const init = (who) => random('dens/join/' + who.role, 20) + who.mod;
    const hero = 1 + random('bearing/alarm/hero', 20);
    const sentries = profiles.map((g) => ({ g, total: init(g) })).sort((a, b) => b.total - a.total);
    // Add the responder once. A table control alters only adjacent
    // positions in the order, never the scout's turn or an enemy roll.
    const die = random('signal/responder/' + R, 20);
    const help = die + actor(R).p.stat[1];
    const slot = cfg.order === 'first' ? hero + 0.25 : cfg.order === 'last' ? hero - 0.25 : help;
    const schedule = [...sentries, { id: S, total: hero }, { id: R, total: slot }].sort(
      (a, b) => b.total - a.total,
    );
    order = { die, help, hero, slots: schedule.map((q) => [q.id ?? q.g.role, q.total]) };
    const scoutSlot = schedule.findIndex((q) => q.id === S);
    const active = (id) => !actor(id).hp && !actor(id).dead && !actor(id).stable;
    let next = due;
    for (let j = 1; j <= 48; j++) {
      if (next >= h.nightAt) return report(s, 'dusk');
      s.session.advanceTo(next);
      for (const [i, slot] of schedule.entries()) {
        if (slot.g) {
          if (j !== 1 || i > scoutSlot) postTurn(slot.g, j);
          continue;
        }
        const id = slot.id;
        if (s.session.nextOwnTurnAt(id) > clock()) continue;
        if (active(id)) aid.save(id, j);
        if (id === S && able(S) && !home(S)) aid.flee(s);
        if (id === R && able(R) && !cfg.stay) aid.act(s);
      }
      if (cfg.stay && !active(S) && !able(S)) return report(s, actor(S).dead ? 'lost' : 'unreached');
      rounds.push([j, clock(), here(S), actor(S).hp, here(R), actor(R).hp]);
      if (home(S) && home(R) && !active(S) && !active(R)) {
        if (actor(S).stable && R === P && able(P) && !actor(S).hp && !actor(S).dead) {
          s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(P)));
          aid.act(s);
        }
        return report(s, actor(S).dead ? 'dead-ashore' : 'safe');
      }
      if (home(R) && aid.joined() && !active(S) && !able(S) && !aid.dragging())
        return report(s, actor(S).dead ? 'dead-after' : 'stable-left');
      if (aid.scoutSeen() && actor(S).dead && home(R)) return report(s, 'dead-found');

      if (!active(S) && !active(R) && !able(R) && !able(S)) return report(s, 'no-responder');
      if (!active(R) && !able(R) && home(S)) return report(s, 'rescuer-left');
      next = clock() + 6;
      // Time can pass off screen only if no one can take a relevant
      // action or make another death save before the agreed check-in.
      if (!aid.joined() && !active(S) && !able(S) && next < notice) next = notice;
    }
    return report(s, 'bounded');
  }
  return {
    adapters: [call, mail.choose, mail.agree, ...aid.adapters],
    prepare: mail.record,
    begin,
    mark,
    offer,
    settle,
    cover,
    passing: aid.sight,
    open: (id) => mail.understood(id),
    mail: mail.report,
    ordered: () => !!mail.order(),
  };
}
