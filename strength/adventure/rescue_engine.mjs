import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { choice } from './rescue_choice.mjs';
import { scoped, ledger } from './draw_scopes.mjs';

const seal = (data) => createHash('sha256').update(JSON.stringify(data)).digest('hex');
export function watch(api, D, L, ids) {
  const {
    day,
    space,
    dragon,
    members,
    able,
    visible,
    unit,
    log,
    ticket,
    stopped,
    npcMayCast,
    hurtDragon,
    arrangement,
    initiative,
    chronicle,
  } = api;
  const { options, history } = arrangement;
  const w = 'Wizard',
    c = 'Cleric';
  const healer = members.get(c).actor;
  const promise = healer.prepared.has('Mass Heal') && healer.slots[8] > 0;
  const observed = (id) => able(w) && visible(w, id, 60);
  const threatened = new Set(),
    spent = new Set();
  let tried = false,
    seen = false,
    hits = 0,
    protectedSlot = false,
    forced = false;
  function attacked() {
    if (observed(D) && !dragon.dead) hits++;
    for (const id of L) if (able(id) && visible(id, D, 60)) threatened.add(id);
  }
  function message(id, spell) {
    if (id === c && spell === 'Mass Heal' && promise && observed(c)) {
      seen = true;
      log('pledge-seen', { id: w, from: c, feet: space.distance(w, c) });
    }
  }
  function decision(id, ctx) {
    if (id !== w || !ctx.main() || dragon.dead || dragon.bonds !== 'bound' || !observed(D)) return false;
    if (!ticket(w, 'Wish', 9)) return false;
    const ring = initiative(),
      turn = ring.indexOf(w);
    const next = (name) => (ring.indexOf(name) - turn + ring.length) % ring.length;
    const foes = L.filter((f) => observed(f) && able(f));
    const active = promise && observed(c) && able(c) && visible(c, D, 60);
    const window = !foes.length
      ? 'clear'
      : !active
        ? 'absent'
        : !options.publicOrder
          ? 'unknown'
          : foes.every((t) => next(c) < next(t))
            ? 'first'
            : 'later';
    const signs = {
      strikes: Math.min(3, hits),
      distress: true,
      warning: options.alarm,
      injured: dragon.hp * 2 <= dragon.p.hp,
      fallen: ids.filter((t) => observed(t) && !able(t)).length,
      promise,
      window,
      failed: seen,
    };
    const normal = choice(options.style, signs);
    let act = normal;
    if (options.rule === 'keep') act = 'reserve';
    if (options.rule === 'ordinary') act = 'ordinary';
    if (options.rule === 'immediate') act = 'commit';
    if (options.rule === 'once') act = active && !tried && !seen ? 'volunteer' : 'commit';
    // A deliberately forced fork is recorded separately from the table
    // decision. It changes just one call. Re-enter the same policy thereafter.
    let fork = false;
    if (
      !forced &&
      ((options.rule === 'later' && normal === 'commit') ||
        (options.rule === 'earlier' && normal !== 'commit'))
    ) {
      forced = fork = true;
      act = normal === 'commit' ? 'reserve' : 'commit';
    }
    const players = ids.map((t) => {
      const a = unit(t);
      return [
        t,
        a.hp,
        a.dead,
        a.stable,
        a.bonus,
        a.react,
        a.slotTurn,
        a.failures,
        a.successes,
        a.slots,
        space.copy(t),
      ];
    });
    const enemies = L.map((t) => {
      const a = unit(t);
      return [t, a.hp, a.chain, a.react, a.lr, a.shield, a.legend, space.copy(t)];
    });
    const before = seal([
      chronicle(),
      ledger(day),
      players,
      enemies,
      dragon.hp,
      dragon.bonds,
      dragon.lr,
      history,
    ]);
    log('rescue-decision', {
      id: w,
      signs,
      normal,
      act,
      fork,
      before,
      helper: active,
      visibleFoes: foes,
      feet: space.distance(w, D),
    });
    protectedSlot = act !== 'ordinary';
    tried = true;
    return act === 'commit';
  }
  // Alternative enemy instruction. Only a visible second chance after
  // actual injury, never a test on the hidden 100 HP effect threshold.
  function order(e) {
    const id = e.id;
    if (
      !options.execution ||
      !threatened.has(id) ||
      spent.has(id) ||
      dragon.dead ||
      dragon.bonds !== 'bound' ||
      !visible(id, D, 60) ||
      !npcMayCast(e, 'Power Word Kill')
    )
      return false;
    spent.add(id);
    const distance = space.distance(id, D);
    if (stopped(id)) {
      log('sentence', { id, distance, interrupted: true });
      return true;
    }
    const before = dragon.hp;
    if (before <= 100) dragon.hp = 0;
    else hurtDragon(scoped(day, day.r, 'action', id, D, 'Power Word Kill').sum(12, 12), 'psychic');
    log('sentence', { id, distance, interrupted: false, before, after: dragon.hp });
    return true;
  }
  function resist(target, type, amount) {
    if (history.element !== type || !ids.includes(target) || !amount) return amount;
    assert.ok(history.stress && history.recovery.length === 4);
    const actual = Math.floor(amount / 2);
    log('resistance', { target, type, amount, actual });
    return actual;
  }
  return {
    decision,
    attacked,
    message,
    order,
    resist,
    lost: () => !!history.stress?.lost,
    hold: () => protectedSlot && !dragon.dead && dragon.bonds === 'bound',
  };
}
