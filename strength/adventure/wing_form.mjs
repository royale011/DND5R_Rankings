import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { source } from './dens_board.mjs';
const W = 'wizard',
  path = '5etools-src/data/spells/spells-xphb.json#/spell/';
export const cloak = 'Pass without Trace';
export function forms(h) {
  const { member, at, channelFree, leaseFor, clock, able, operation } = h;
  const m = member(W),
    a = m.actor;
  const role = m.identity,
    wizard = role === 'Wizard/Transmuter/AU',
    moon = role === 'Druid/Circle of the Moon/XPHB';
  assert.ok(wizard || moon || role === 'Druid');
  const grant = h.wing.grants[role],
    names = h.wing.forms.map((x) => x[1]);
  const active = () =>
    !!(
      state &&
      state.on &&
      a.hp > 0 &&
      clock() < state.until &&
      (!wizard || (a.con === 'Polymorph' && a.temp > 0))
    );
  let ready = false,
    state = null,
    cover = null;
  const conscious = () => at(W) === 'trail-65' && able(W) && !!leaseFor(W);
  const own = (id, ch) => id === W && ready && conscious() && channelFree(W, ch);
  function conceal(o) {
    if (!own(o.actorId, 'main') || state || cover || !a.prepared.has(cloak) || a.con || wizard) return [];
    const gift = m.sourceInventory.find(
      (g) =>
        g.resource === cloak &&
        g.families?.includes('slot') &&
        g.printRef?.path + '#' + g.printRef?.pointer === path + 254,
    );
    if (!gift) return [];
    const claim = { spell: cloak, route: 'slot', grantId: gift.grantId };
    return m.io
      .enumerate({ actorId: W, claim }, m.io.snapshot())
      .filter((x) => x.cost.channel === 'main' && x.cost.duration === 6 && x.cost.rank === 2)
      .map(() => ({ claim: { ...claim, rank: 2 } }));
  }
  const pass = operation('wing-quiet', path + 254, {
    propose: conceal,
    precheck(o, d) {
      assert.ok(conceal(o).some((x) => same(x, h.clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(W).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && a.con === cloak);
      return { ok: true, apply: true };
    },
    apply(ctx) {
      cover = { at: clock(), until: clock() + 3600, id: ctx.actionId };
    },
  });
  const ch = wizard ? 'main' : 'bonus';
  const learnable = () => names.includes('Owl') && a.p.level >= 8 && h.situation.wing.known;
  const granted = (name) => m.sourceInventory.some((g) => g.resource === name);
  function can(o) {
    if (!own(o.actorId, ch) || state || a.temp || !h.freeHand(W)) return [];
    if (wizard) {
      if (
        !granted('Shape-Shifter') ||
        a.con ||
        !h.situation.wing.free ||
        !h.situation.wing.modify ||
        h.holder('wizard-pouch') !== W
      )
        return [];
    } else if (!granted('Wild Shape') || !learnable() || a.wild < 1 || (moon && !granted('Circle Forms')))
      return [];
    return [{ channel: ch, form: 'Owl' }];
  }
  const change = operation('wing-shift', grant.sourceId, {
    propose: can,
    precheck(o, d) {
      assert.ok(can(o).some((x) => same(x, h.clean(d))));
      return { channel: ch, duration: 0, occupancy: 0, turn: leaseFor(W).token, payment: null };
    },
    resolve: () => ({ ok: true, apply: true }),
    apply(ctx) {
      const before = a.wild;
      if (wizard) a.con = 'Polymorph';
      else {
        a.wild--;
        a.bonus = false;
      }
      a.temp = wizard ? 1 : (moon ? 3 : 1) * a.p.level;
      state = {
        at: clock(),
        id: ctx.actionId,
        until: clock() + (wizard ? 3600 : 18000),
        temp: a.temp,
        wild: [before, a.wild],
        free: wizard ? [1, 0] : null,
        modify: wizard ? [1, 0] : null,
        form: 'Owl',
        on: true,
        source: grant.sourceId,
        mental: a.p.stat.slice(3),
      };
    },
  });
  const dismiss = h.action(
    'wing-revert',
    source,
    (o) =>
      !wizard && o.actorId === W && at(W) === 'cove' && active() && leaseFor(W) && channelFree(W, 'bonus')
        ? [{ channel: 'bonus' }]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      state.on = false;
      state.dismiss = ctx.actionId;
      a.bonus = false;
    },
  );
  return {
    wizard,
    moon,
    active,
    actor: a,
    role,
    adapters: [pass, change, dismiss],
    enable() {
      assert.equal(ready, false);
      ready = true;
    },
    canHide() {
      return !!(cover && a.con === cloak && clock() < cover.until);
    },
    save: () => (active() ? -1 + (moon ? a.p.stat[4] : 0) : a.p.save[2]),
    read: () => structuredClone({ state, cover, role, active: active() }),
    endFocus() {
      assert.ok(wizard);
      state.on = false;
      a.con = null;
    },
    end() {
      assert.ok(wizard);
      state.on = false;
      a.con = null;
      a.temp = 0;
    },
  };
}
