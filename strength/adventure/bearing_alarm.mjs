// A bounded, local alarm. Do not let alertness in one room grant line
// of sight in another, or let a crew member fire from a former square.
import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { profiles, returnPost } from './dens_guards.mjs';
import { track, clear, door, cove, zones } from './dens_board.mjs';
import { lane } from './bearing_lane.mjs';
const W = 'wizard';
export function alarm(h, form, world, shield, index) {
  const { rule, clock, seed } = h,
    a = form.actor,
    d = stream(seed);
  let hero = null,
    turn = 0,
    defense = false,
    active = false;
  const roster = [],
    log = [],
    stations = [],
    contacts = [];
  const dice = (tag, n, sides) => Array.from({ length: n }, () => d(tag, sides));
  function caller(post) {
    if (contacts.some((x) => x.post === post)) return;
    contacts.push({ post, turn, at: clock(), i: index() });
    for (const team of profiles) {
      if (!team.role.startsWith(post + '-')) continue;
      const face = d('dens/join/' + team.role, 20);
      roster.push({ role: team.role, face, total: face + team.mod });
    }
  }
  function open(first, r) {
    assert.ok(
      r.location === zones[r.i] &&
        h.at(W) === r.location &&
        r.i === index() &&
        form.active() &&
        a.hp > 0 &&
        !active,
    );
    active = true;
    stations.push(...returnPost(rule, { first: { prior: first } }, clock()));
    const face = d('bearing/alarm/hero', 20);
    hero = { face, total: face + 1 };
    caller(r.outcome.endsWith('B2') ? 'cave' : 'vault');
    if (form.wizard) {
      assert.ok(r.outcome.startsWith('seen-in-') && a.temp === 1 && a.con === 'Polymorph');
      // Hearing the shout, drop concentration before the first attack.
      // The initiative check was still made in the bird's form.
      world(() => form.end());
    }
  }
  function cross() {
    if (index() >= 80 && index() < 111) caller('cave');
  }
  function act(v) {
    const i = index(),
      p = track[i];
    if (!a.hp || i === cove) return;
    const visible = v.post === 'vault' ? i >= 51 && i <= door && clear(v.point, p) : lane(v.point, p, i);
    const dist = rule.distance(v.point, p);
    if (!visible || dist > v.range) return;
    assert.ok(dist > 5, 'review nearby attacker');
    for (let j = 0; j < v.attacks && a.hp > 0; j++) {
      const tag = ['bearing/alarm', turn, v.id, j].join('/');
      const ds = dice(tag + '/attack', dist > v.normal ? 2 : 1, 20);
      const face = Math.min(...ds),
        total = face + v.bonus;
      const base = form.wizard ? 10 + a.p.stat[1] : form.moon ? 13 + a.p.stat[4] : 11;
      const ac = base + 5 * Number(defense);
      const threatened = face === 20 || (face !== 1 && total >= ac);
      const v0 = { turn, id: v.id, j, i, at: clock(), dist, ds, total, ac, paid: null, damage: null };
      // Pay on the first hit; don't inspect the hidden attack total.
      if (threatened && form.wizard && !defense && a.react && h.situation.alarm.shield) {
        const before = [...a.slots];
        world(() => {
          defense = shield(W, 'Shield');
        });
        assert.ok(defense);
        v0.paid = [before, [...a.slots]];
      }
      const hit = face === 20 || (face !== 1 && total >= base + 5 * Number(defense));
      if (hit) {
        const times = face === 20 ? 2 : 1;
        const normal = dice(tag + '/damage', v.n * times, v.sides);
        const extra = v.type === 'poison' ? dice(tag + '/poison', 6 * times, 6) : [];
        const value = normal.concat(extra).reduce((n, k) => n + k, v.add);
        const before = [a.hp, a.temp, a.con || null];
        const check = [];
        world(() =>
          a.hit(value, {
            die: (n) => d(tag + '/extra', n),
            test: (dc) => {
              const roll = d(tag + '/focus', 20),
                mod = form.save();
              check.push([dc, roll, mod]);
              return roll + mod >= dc;
            },
          }),
        );
        v0.damage = { normal, extra, value, check, before, after: [a.hp, a.temp, a.con || null] };
      }
      log.push(v0);
    }
  }
  function phase(before) {
    for (const g of roster
      .filter((v) => v.total >= hero.total === before)
      .sort((x, y) => y.total - x.total)) {
      if (!a.hp) break;
      const group = profiles.find((x) => x.role === g.role);
      for (const v of group.people) act(v);
    }
  }
  return {
    open,
    cross,
    active: () => active,
    begin(j) {
      turn = j;
      phase(true);
    },
    end() {
      phase(false);
    },
    report: () => structuredClone({ hero, roster, contacts, log, stations }),
  };
}
