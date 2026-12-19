// Reference crew: send one actual person along the same lower passage.
// Failure to reach a later step does not establish the outcome of a general fight.
import assert from 'node:assert/strict';
import { chamber } from './courier_room.mjs';
import { track, zones, acid, cove, clear, door, near } from './dens_board.mjs';
import { profiles } from './dens_guards.mjs';
import { approach } from './treasury_approach.mjs';
import { watchmen } from './dens_foes.mjs';
import { stream } from './contest_rounds.mjs';
import { hail } from './signal_hail.mjs';
const guide = 'rogue',
  gem = 'B13-gem',
  first = 'B6-gem',
  lamp = 'west-light';
const source = 'project:2D-physical-approach';
const torches = 51;
export function overland(h, world) {
  const { rule, clock, able, at, holder, leaseFor, seed } = h;
  const id = h.situation.walker,
    a = h.member(id).actor;
  assert.ok(['rogue', 'cleric'].includes(id));
  const mail = hail(h);
  const roll = stream(seed);
  const outside = approach(rule, seed, track.slice(door - 1).reverse(), cove - door);
  const log = [],
    turns = [],
    hideLog = [];
  const stamp = (op, info) => log.push(structuredClone({ op, time: clock(), ...info }));
  const unit = {
    id,
    pc: true,
    actor: a,
    point: track[cove],
    save: a.p.stat,
    get hp() {
      return a.hp;
    },
    get ac() {
      return a.p.ac;
    },
  };
  const board = {
    round: 0,
    foes: [],
    units: [unit],
    by: (who) => (who === id ? unit : null),
    tired: () => 0,
    sum: (x) => x.reduce((n, y) => n + y, 0),
    eyes: (u, v) => hasLight() && rule.distance(u.point, v.point) <= 40 && clear(u.point, v.point),
    harm(u, value, label) {
      assert.equal(u, unit);
      const before = [a.hp, a.temp];
      a.hit(value, { die: (n) => roll('road/extra', n) });
      stamp('harm', { label, value, before, after: [a.hp, a.temp] });
    },
  };
  const sentries = watchmen(h, { current: () => board }, id, stamp);
  let i = cove,
    active = false,
    back = false,
    stopped = null,
    hidden = null,
    signal = null,
    lit = null,
    join = null;
  const me = (o) => active && able(id) && o.actorId === id && !!leaseFor(id);
  const t = () => leaseFor(id);
  const ok = () => ({ ok: true, apply: true });
  const deliver = chamber(h, world, id, null, () => {
    back = true;
  });
  const hasLight = () => holder(lamp) === id && clock() < lit + 3600;
  const hide = h.action(
    'road-hide',
    'XPHB:Hide',
    (o) => (me(o) && i === cove && !hidden && hideLog.length < 2 && h.channelFree(id, 'main') ? [{}] : []),
    () => ({ ...ok(), payload: roll('road/hide', 20) }),
    (ctx, { payload: face }) => {
      const mod = a.p.mod.Stealth;
      const total = face + mod;
      if (total >= 15) hidden = total;
      hideLog.push({ at: clock(), face, mod, total, id: ctx.actionId });
    },
  );
  const torch = h.action(
    'road-torch',
    source,
    (o) =>
      me(o) &&
      i === torches &&
      !lit &&
      at(lamp) === at(id) &&
      holder(lamp) === null &&
      h.freeHand(id) &&
      h.availableObject(id)
        ? [{ channel: 'free', item: lamp }]
        : [],
    () => ({
      ...ok(),
      effects: [{ kind: 'custody', entityId: lamp, at: at(id), fromHolder: null, toHolder: id }],
    }),
    (ctx) => {
      h.held.get(id).push(lamp);
      h.refresh();
      lit = clock();
      stamp('light', { i, token: ctx.actionId });
    },
  );
  const release = h.action(
    'road-release',
    source,
    (o) => (me(o) && sentries.held() && h.channelFree(id, 'main') ? [{}] : []),
    ok,
    () => sentries.release(),
  );
  function step() {
    const n = i + (back ? 1 : -1);
    if (n < 2 || n > cove || sentries.held() || deliver.inside()) return;
    if (n < 51 && !hasLight()) return;
    const part = rule.cost(track[i], track[n], t().diagonal ?? 0);
    if (t().moved + part.feet > t().movement) return;
    if (join && sentries.blocks(track[n])) return;
    return { i, n, ...part };
  }
  const walk = h.action(
    'road-step',
    source,
    (o) => (me(o) && at(id) === zones[i] && step() ? [{ channel: 'movement', to: zones[step().n] }] : []),
    (ctx) => ({ ...ok(), payload: step(), effects: [h.moveEffect([id], at(id), ctx.attempt.to)] }),
    (ctx, { payload: r }) => {
      i = r.n;
      t().moved += r.feet;
      t().diagonal = r.carry;
      unit.point = track[i];
      stamp('walk', { ...r, paid: t().moved, budget: t().movement, token: ctx.actionId });
    },
  );
  function burn(kind) {
    const ds = [roll('road/acid/' + kind, 10), roll('road/acid/' + kind, 10)];
    stamp('acid', { kind, i, ds });
    world(() => board.harm(unit, ds[0] + ds[1], 'acid'));
  }
  function inspect() {
    if (i > door && i < cove && !back) {
      const x = outside.visit(cove - i, clock(), true, hidden, false);
      if (x) stopped = 'contact-' + x;
    }
    if (i <= door && i >= 47) {
      for (const observer of profiles.filter((x) => x.role.startsWith('vault-')).flatMap((x) => x.people)) {
        if ((i < 51 && !hasLight()) || !clear(observer.point, track[i])) continue;
        const focus = back || (hasLight() && h.situation.torch === 'watched');
        if (focus || observer.passive >= hidden) {
          signal = { from: observer.id, i, dc: hidden, focus, at: clock() };
          stopped = 'vault-contact';
          break;
        }
      }
    }
    if (!join && i === 30) {
      const face = roll('inbound/hero', 20);
      sentries.enter(i);
      assert.ok(sentries.joined());
      join = { hero: face + a.p.stat[1], foe: sentries.joined().total, face, at: clock(), i };
      join.first = join.hero > join.foe;
      stamp('join-fight', join);
    }
    if (join) sentries.enter(i);
    if (i === 2 && !back && !deliver.started()) deliver.enter(join);
  }
  function fight() {
    for (const v of sentries.units) {
      if (!a.hp) break;
      world(() => sentries.act(v));
      deliver.loss();
    }
  }
  function run(s) {
    active = true;
    const use = (who, name, pick = () => true) => {
      let used = null;
      s.sceneTurn(who, (v) => {
        if (used) return;
        const x = v.attempts.find((x) => x.adapterId === name && pick(x));
        if (x) used = x;
        return x;
      });
      assert.ok(used, name);
    };
    assert.equal(holder(first), guide);
    use(id, 'haul-sample');
    use(guide, 'give', (x) => x.item === first && x.target === 'warlock' && x.channel === 'free');
    use(id, 'stow', (x) => x.item === id + '-crowbar');
    while (!hidden && hideLog.length < 2) use(id, hide.id);
    if (!hidden) stopped = 'not-hidden';
    let contactTurn = null;
    for (let n = 1; !stopped && a.hp && (!back || i !== cove); n++) {
      assert.ok(n <= 60 && clock() < h.nightAt);
      board.round = n;
      const origin = i;
      let last = i,
        acidCharged = false;
      const moved = () => {
        if (last === i) return;
        if (!acidCharged && acid(track[i]) && !acid(track[last])) {
          burn('enter');
          acidCharged = true;
        }
        last = i;
        if (a.hp) inspect();
      };
      s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(id)));
      if (acid(track[i])) burn('start');
      deliver.loss();
      if (!a.hp) break;
      s.sceneTurn(id, (v) => {
        moved();
        if (stopped || !able(id) || (back && i === cove)) return;
        if (sentries.held()) return v.attempts.find((x) => x.adapterId === release.id);
        if (!back && join && join.at === clock()) {
          contactTurn = clock();
          return;
        }
        if (deliver.inside()) return deliver.choose(v, join);
        if (!back && i === torches && !lit) return v.attempts.find((x) => x.adapterId === torch.id);
        const next = v.attempts.find((x) => x.adapterId === walk.id);
        if (next) {
          if (join && sentries.danger(unit.point).length)
            world(() => sentries.opportunity(track[i + (back ? 1 : -1)]));
          if (!a.hp) return;
          return next;
        }
        if (join && sentries.blocks(track[i + (back ? 1 : -1)])) {
          stopped = 'blocked';
          return;
        }
        return v.attempts.find((x) => x.adapterId === 'dash');
      });
      moved();
      const rec = s.turns().at(-1);
      turns.push([rec.at, origin, i, rec.moved, rec.movementBudget]);
      if (!a.hp || stopped) break;
      if (deliver.stopped()) {
        stopped = deliver.stopped();
        break;
      }
      if (join && contactTurn === rec.at) {
        if (!join.first) {
          s.session.advanceTo(s.session.nextOwnTurnAt(id));
          fight();
        }
      } else if (join) {
        deliver.opposition(s, join, i, track[i], fight);
      }
      if (deliver.stopped()) stopped = deliver.stopped();
    }
    deliver.loss();
    active = false;
    return {
      id,
      at: clock(),
      i,
      hp: a.hp,
      status: stopped ?? (a.hp ? 'shore' : 'down'),
      light: lit,
      hideLog,
      log,
      turns,
      signal,
      join,
      post: sentries.report(),
    };
  }
  return {
    run,
    deliver,
    adapters: [mail.choose, mail.agree, walk, release, hide, torch, ...deliver.adapters],
    marker: {
      enter() {
        if (active && join && i === 2 && !back && !deliver.started() && at(id) === 'B13-entry')
          deliver.enter(join);
      },
      active: () => false,
      observedMove: () => {},
      adapters: [],
      relief: { prepare: mail.record },
    },
  };
}
