// One declared living courier. The same session owns both gems and the four actors.
import assert from 'node:assert/strict';
import { nodes, cells } from './perch_move.mjs';
import { faces } from './reach_contact.mjs';
import { contest } from './contest_rounds.mjs';
import { footprint } from './contest_space.mjs';
import { clear, solid } from './dens_board.mjs';
const stone = 'B13-gem',
  sample = 'B6-gem',
  guide = 'rogue';
const ref = 'project:2D-physical-courier';
const eq = (a, b) => a.every((n, i) => n === b[i]);
const find = (view, id) => view.attempts.find((q) => q.adapterId === id);
export function chamber(h, world, id, form, exit) {
  const { at, able, holder, rule, clock, channelFree, leaseFor, seed } = h;
  const actor = h.member(id).actor;
  const policy = h.situation.haul;
  let room = null,
    pc = null,
    identified = false,
    direction = 1,
    depth = 0,
    landed = false,
    completed = false;
  let example = null,
    arrived = null,
    stop = null,
    carry = null;
  const events = [];
  const now = (op, details = {}) => events.push({ op, at: clock(), ...details });
  const lease = () => leaseFor(id);
  const free = () => h.availableObject(id);
  const same = () => room && !completed && at(id) === nodes[depth];
  const high = () => !!form?.active();
  const point = () => [...cells[depth].slice(0, 2), high() && !landed ? 5 : 0];
  const legible = () =>
    !room.dark(pc.point) && !room.dark(cells[6]) && clear(pc.point, cells[6]) && room.breathing(pc);
  const ableTo = (o) => o.actorId === id && able(id) && lease() && same();
  const ok = () => ({ ok: true, apply: true });
  const sampleAction = h.action(
    'haul-sample',
    ref,
    (o) =>
      o.actorId === id &&
      able(id) &&
      !example &&
      at(id) === 'cove' &&
      at(guide) === 'cove' &&
      holder(sample) === guide &&
      lease() &&
      channelFree(id, 'main')
        ? [{}]
        : [],
    ok,
    (ctx) => {
      example = ctx.actionId;
      now('sample', { token: example, owner: guide });
    },
  );
  function examine(token) {
    assert.ok(example && legible() && holder(stone) === null && at(stone) === nodes[6]);
    identified = h.situation.object === 'loose';
    if (!identified) stop = 'unidentified';
    now('identify', {
      token,
      identified,
      depth,
      feet: rule.distance(pc.point, cells[6]),
      point: pc.point.slice(),
    });
  }
  const survey = h.action(
    'haul-check',
    ref,
    (o) => (ableTo(o) && !identified && example && channelFree(id, 'main') && legible() ? [{}] : []),
    ok,
    (ctx) => examine(ctx.actionId),
  );
  function step() {
    const a = point(),
      n = depth + direction;
    if (n < 0 || n >= nodes.length) return;
    const b = [...cells[n].slice(0, 2), a[2]];
    const cost = rule.cost(a, b, lease().diagonal ?? 0);
    if (!rule.walk([a, b], { blocked: solid })) return;
    if (room.foes.some((f) => f.hp && !f.on && footprint(f).some((v) => eq(b, v)))) return;
    return { from: a, to: b, n, ...cost };
  }
  const fly = h.action(
    'haul-step',
    ref,
    (o) => {
      if (!ableTo(o) || !identified || landed || room.attached(pc).length) return [];
      const q = step();
      return q && lease().moved + q.feet <= lease().movement ? [{ channel: 'movement', to: nodes[q.n] }] : [];
    },
    (ctx) => ({ ...ok(), effects: [h.moveEffect([id], at(id), ctx.attempt.to)], payload: step() }),
    (ctx, { payload: q }) => {
      const t = lease();
      t.moved += q.feet;
      t.diagonal = q.carry;
      depth = q.n;
      pc.point = q.to;
      pc.sheltered = depth === 0;
      now('stride', { ...q, paid: t.moved, budget: t.movement, token: ctx.actionId });
      if (!depth && direction === -1) {
        completed = true;
        exit();
        now('threshold', { cargo: holder(stone), paid: t.moved, budget: t.movement });
      }
    },
  );
  const sink = h.action(
    'haul-altitude',
    ref,
    (o) =>
      ableTo(o) &&
      high() &&
      depth === 6 &&
      ((direction === 1 && !landed) || (direction === -1 && landed)) &&
      lease().moved + 5 <= lease().movement
        ? [{ channel: 'movement' }]
        : [],
    ok,
    (ctx) => {
      landed = !landed;
      lease().moved += 5;
      pc.point = point();
      now(landed ? 'land' : 'rise', { token: ctx.actionId, paid: lease().moved, budget: lease().movement });
    },
  );
  const take = h.action(
    'haul-pick',
    ref,
    (o) =>
      ableTo(o) &&
      identified &&
      depth === 6 &&
      (!high() || landed) &&
      legible() &&
      holder(stone) === null &&
      at(stone) === nodes[6] &&
      h.freeHand(id) &&
      h.load(id) + 1 <= (high() ? 22.5 : 15 * h.strength(id)) &&
      (free() || channelFree(id, 'main'))
        ? [{ item: stone, channel: free() ? 'free' : 'main' }]
        : [],
    () => ({
      ...ok(),
      effects: [{ kind: 'custody', entityId: stone, at: nodes[6], fromHolder: null, toHolder: id }],
    }),
    (ctx) => {
      h.held.get(id).push(stone);
      h.refresh();
      direction = -1;
      carry = ctx.actionId;
      now('pick', { token: carry, high: high(), paid: lease().moved, burden: h.load(id) });
    },
  );
  const drop = h.operation('haul-drop', ref, {
    world() {
      assert.ok(!actor.hp && holder(stone) === id);
      return {
        ...ok(),
        effects: [{ kind: 'custody', entityId: stone, at: at(id), fromHolder: id, toHolder: null }],
      };
    },
    apply() {
      h.held.set(
        id,
        h.held.get(id).filter((k) => k !== stone),
      );
      h.refresh();
      now('drop', { site: at(id) });
    },
  });
  function loss() {
    if (actor.hp || holder(stone) !== id) return;
    const s = h.get();
    s.schedule({ at: clock(), adapterId: drop.id, sourceRef: ref });
    s.advanceTo(clock());
  }
  function enter(join) {
    assert.ok(!room && example && at(id) === nodes[0]);
    arrived = {
      t: clock(),
      spent: lease().moved,
      budget: lease().movement,
      main: channelFree(id, 'main'),
      wild: actor.wild,
      hp: actor.hp,
      temp: actor.temp,
      point: point(),
    };
    const rolls = ['Sablewing', 'Darkmantles', 'courier'].map((role, index) => {
      const mod = index === 0 ? 12 : index === 1 ? 3 : high() ? 1 : actor.p.stat[1];
      const face = index < 2 ? faces(seed, role) : join.hero - mod;
      return { index, face, mod, total: face + mod, role };
    });
    const crew = {
      courier: {
        id,
        actor,
        point: point(),
        invisible: () => false,
        sheltered: true,
        flying: high,
        moon: !!form?.moon,
      },
    };
    room = contest({
      seed,
      rule,
      crew,
      entry: { rolls, ledge: h.situation.ledge },
      focus: 'nearest',
      offTurn: () => false,
      heal: h.heal,
    });
    pc = room.by(id);
    room.next(1);
    room.start(pc);
    now('arrival', { ...arrived });
    if (['match', 'hold'].includes(policy) && legible()) examine(null);
  }
  function choose(v, join) {
    if (!room) enter(join);
    if (stop || completed || !able(id)) return;
    if (room.attached(pc).length) {
      stop = 'attached';
      return;
    }
    if (!identified) {
      const q = find(v, survey.id);
      if (q) return q;
      if (room.dark(pc.point) || room.dark(cells[6]) || !legible()) stop = 'obscured';
      return;
    }
    if (depth === 6 && high() && ((direction === 1 && !landed) || (direction === -1 && landed)))
      return find(v, sink.id) ?? find(v, 'dash');
    if (depth === 6 && direction === 1) {
      if (!legible()) {
        stop = 'obscured';
        return;
      }
      return find(v, take.id);
    }
    if (!step()) {
      stop = 'occupied';
      return;
    }
    return find(v, fly.id) ?? find(v, 'dash');
  }
  function opposition(s, join, index, location, spores) {
    // Finish the current turn and interleave both groups with the existing
    // initiative. Crossing into a different room gives no extra move.
    const later = () => s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(id)));
    if (room && !pc.escaped && completed) {
      pc.point = location;
      pc.sheltered = true;
      pc.inTunnel = index > 2;
      const limit = policy === 'hold' ? 4 : 17;
      if (index > limit) {
        room.leave([id]);
        now('left', { index });
      }
    }
    const active = room && !pc.escaped;
    const roster = active ? [...room.order] : [{ role: 'courier', total: join.hero, index: 2 }];
    roster.push({ role: 'B12', total: join.foe, index: -1 });
    roster.sort((a, b) => b.total - a.total || a.index - b.index);
    const turn = roster.findIndex((x) => x.role === 'courier');
    if (active) {
      now('opposition', {
        index,
        point: pc.point.slice(),
        hp: actor.hp,
        temp: actor.temp,
        seen: room.eyes(room.boss, pc),
      });
      world(() => room.end(pc));
      loss();
    }
    for (const row of [...roster.slice(turn + 1), ...roster.slice(0, turn)]) {
      if (!actor.hp) break;
      if (row.total >= join.hero) later();
      if (row.role === 'B12') {
        spores();
        loss();
        continue;
      }
      for (const u of row.role === 'Sablewing' ? [room.boss] : room.foes.slice(1)) {
        if (!actor.hp) break;
        world(() => {
          room.start(u);
          room.enemy(u);
          room.end(u);
        });
        loss();
      }
    }
    if (!active) return;
    if (!actor.hp) {
      stop = 'fallen';
      return;
    }
    if (room.attached(pc).length) {
      stop = 'attached';
      return;
    }
    world(() => {
      room.next(room.round + 1);
      room.start(pc);
    });
  }
  function snapshot() {
    return structuredClone({
      id,
      policy,
      arrived,
      events,
      carry,
      completed,
      stop,
      room: room?.reveal() ?? null,
    });
  }
  return {
    enter,
    adapters: [sampleAction, survey, fly, sink, take, drop],
    choose,
    opposition,
    loss,
    started: () => !!room,
    inside: () => room && !completed,
    point,
    snapshot,
    stopped: () => stop,
  };
}
