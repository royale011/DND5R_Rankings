// Explicit project contrasts only. The encounter is not active here.
// The same real party, ledgers and recovery authority are used on both sides.
import assert from 'node:assert/strict';
import { scoped, windowOf } from './draw_scopes.mjs';
import { forethought } from './rescue_choice.mjs';

export function camp(options) {
  const slot = (who, n) => who.slots[n - 1];
  const facts = {
    grave: options.grave,
    verified: options.verified,
    consent: options.accept,
    rest: options.night,
    seconds: options.night ? 28806 : 0,
    threat: options.intel,
  };
  const element = forethought(facts);
  const state = { element, stress: null, recovery: [], casts: [], ward: null };
  let handle;
  const actor = (id) => handle.party.actors.find((m) => m.id === id);
  const price = (id, spell, rank) => {
    const m = actor(id),
      s = m.io.snapshot();
    for (const g of m.sourceInventory.filter((o) => o.resource === spell && o.families.includes('slot'))) {
      const claim = { grantId: g.grantId, spell, route: 'slot', rank };
      if (
        m.io
          .enumerate({ actorId: id, claim }, s)
          .some((q) => q.cost.slotRank === rank && q.cost.duration === 6 && q.cost.channel === 'main')
      )
        return claim;
    }
    return null;
  };
  let active = null;
  const adapter = {
    id: 'pre-contact',
    edition: 'f2-camp-v1',
    sourceRef: '5etools-src/data/spells/spells-xphb.json#/spell/384',
    testRefs: ['tests/test_adventure_rescue.py'],
    propose: () => [],
    precheck(obs, attempt) {
      const { id, spell, rank } = active;
      assert.ok(obs.actorId === id && attempt.spell === spell && !handle.session.nativeActive);
      assert.ok(actor(id).actor.prepared.has(spell));
      if (spell === 'Death Ward') assert.equal(handle.frost.space.distance(id, 'Wizard'), 5);
      const claim = price(id, spell, rank);
      assert.ok(claim);
      return { channel: 'main', duration: 6, payment: { timing: 'start', claim } };
    },
    begin: () => ({ ok: true }),
    resolve: (ctx) => ({ ok: !!ctx.paid, apply: true }),
    apply(ctx) {
      const { id, spell, rank, start, before } = active;
      assert.ok(ctx.paid && ctx.now === start + 6 && slot(actor(id).actor, rank) === before - 1);
      const recipients = spell === 'Wish' ? handle.party.actors.map((m) => m.id) : ['Wizard'];
      for (const t of recipients) assert.ok(t === id || handle.frost.visible(id, t, 60));
      state.casts.push({ id, spell, rank, start, end: ctx.now, before, after: before - 1, recipients });
      if (spell === 'Wish') {
        assert.ok(element !== 'none' && !state.stress);
        const day = handle.day;
        windowOf(day, 'encounter', 0, 'camp');
        const d = scoped(day, day.rd[0], 'other', 'permanent-resistance', id);
        const days = [d.die(4), d.die(4)],
          roll = d.die(100);
        state.stress = { roll, days, lost: roll <= 33, strength: 3, at: ctx.now };
        windowOf(day, 'entry', 0, 'entry');
      } else {
        assert.equal(spell, 'Death Ward');
        state.ward = { applied: ctx.now, expires: ctx.now + 28800, used: null };
      }
    },
  };
  function perform(id, spell, rank) {
    if (!price(id, spell, rank)) return false;
    active = { id, spell, rank, start: handle.session.now, before: slot(actor(id).actor, rank) };
    const n = state.casts.length;
    const [quote] = handle.session.quotes(id, { adapterId: 'pre-contact', spell });
    assert.ok(quote);
    const receipt = handle.session.start(quote);
    handle.session.advanceTo(active.start + 6);
    assert.ok(
      handle.session.audit().some((e) => e.actionId === receipt && e.type === 'completion') &&
        state.casts.length === n + 1,
    );
    active = null;
    return true;
  }
  function prepare(h) {
    handle = h;
    const { party, session } = h;
    state.opening = party.actors.map((m) => [m.id, [...m.actor.slots]]);
    if (options.night) {
      if (element === 'none') session.advanceTo(6);
      else assert.ok(perform('Wizard', 'Wish', 9));
      for (const m of party.actors) party.rests.begin(m.id, 'long');
      session.advanceTo(28806);
      for (const m of party.actors) {
        const result = party.rests.apply(party.rests.finish(m.id).recovery);
        assert.equal(result.status, 'applied');
        state.recovery.push([m.id, result.event.at, result.event.kind, result.event.completed]);
      }
      assert.equal(actor('Wizard').actor.slots[8], 1);
    }
    if (options.ward && options.verified && options.grave) {
      const end = session.now + 6;
      if (!perform('Cleric', 'Death Ward', 4)) session.advanceTo(end);
    }
    state.entry = session.now;
    if (state.ward) actor('Wizard').actor.special.f2Ward = state.ward;
  }
  return { state, prepare, adapter };
}
