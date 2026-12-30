// An actual short signal at the entrance triggers an already-paid spell.
// The guard does not know the state of anyone in B13.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { dd } from './contest_actions.mjs';
import { PAD } from './contest_space.mjs';

const wizard = 'wizard',
  guard = 'cleric',
  marker = 'shuttle:held-door';
export function windowOpen({ at, held, earlier, round, actor, guardPresent, react, focused }) {
  if (actor !== guard || !guardPresent || !focused || !react || at < held || at > held + 6) return false;
  return earlier ? at === held + 6 && round === 1 : at === held && round === 0;
}

export function prepare(h, { access, prices, b, jump, source, mission }) {
  const { clock, at, able, channelFree, member, leaseFor, operation } = h;
  const a = () => member(wizard).actor;
  const plan = h.situation.cue;
  let paying = false,
    receipt = null,
    open = null,
    active = false;
  const offers = (o) => {
    if (
      !paying ||
      receipt ||
      o.actorId !== wizard ||
      at(wizard) !== 'cove' ||
      !able(wizard) ||
      a().con ||
      !a().react ||
      !channelFree(wizard, 'main')
    )
      return [];
    const q = prices(wizard)[0];
    if (!q || q.spell !== dd || q.rank !== 5 || a().slots[4] !== 2) return [];
    return [{ claim: q, to: 'B13-entry', offset: [-215, -380, 0] }];
  };
  const arm = operation('shuttle-ready', 'XPHB:Ready', {
    propose: offers,
    precheck(o, d) {
      assert.ok(offers(o).some((v) => same(v, h.clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(wizard).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && ctx.actorId === wizard && a().slots[4] === 1);
      return { ok: true, apply: true };
    },
    apply(ctx) {
      assert.ok(!a().con && !receipt);
      a().con = marker;
      receipt = {
        at: clock(),
        round: b().reveal().round,
        source: ctx.actionId,
        claim: ctx.attempt.claim,
        focus: marker,
        point: [...PAD.second],
        plan,
        heldSlots: [...a().slots],
      };
      active = true;
    },
  });
  function releaseOptions(o) {
    if (
      !active ||
      !open ||
      o.actorId !== wizard ||
      at(wizard) !== 'cove' ||
      !able(wizard) ||
      !a().react ||
      a().con !== marker ||
      !b().by(wizard).escaped
    )
      return [];
    return [{ claim: receipt.claim, to: 'B13-entry', friend: null, opportunityId: open }];
  }
  const release = operation('shuttle-release', source, {
    propose: releaseOptions,
    precheck(o, d) {
      assert.ok(releaseOptions(o).some((x) => same(x, h.clean(d))));
      return { channel: 'reaction', release: marker, duration: 0, occupancy: 0, payment: null };
    },
    resolve(ctx) {
      assert.ok(
        active &&
          ctx.opportunity?.id === open &&
          ctx.actorId === wizard &&
          a().react &&
          a().con === marker &&
          same(receipt.claim, ctx.attempt.claim) &&
          a().slots[4] === 1,
      );
      return jump.resolve(ctx);
    },
    apply(ctx, result) {
      assert.ok(active && ctx.opportunity.id === open);
      a().react = false;
      a().con = null;
      active = false;
      receipt.released = {
        at: clock(),
        round: b().reveal().round,
        opportunity: open,
        action: ctx.actionId,
        react: a().react,
        afterSlots: [...a().slots],
      };
      jump.apply(ctx, result);
    },
  });
  function start(s) {
    assert.ok(plan && at(wizard) === 'cove' && !receipt);
    paying = true;
    access.step(s, wizard, (v) => v.attempts.find((t) => t.adapterId === arm.id));
    paying = false;
    assert.ok(receipt);
  }
  function signal(s) {
    if (!active || plan === 'silence') return;
    const earlier = access.shuttle.seat().total > b().order.find((x) => x.role === 'second').total;
    const view = {
      at: clock(),
      held: receipt.at,
      earlier,
      round: b().reveal().round - receipt.round,
      actor: guard,
      guardPresent: at(guard) === 'cove' && able(guard) && !access.shuttle.absent(),
      react: a().react,
      focused: a().con === marker,
    };
    assert.ok(windowOpen(view));
    receipt.signal = { ...view, word: 'covered' };
    open = 'guard-confirmed-' + receipt.source;
    const session = h.get();
    session.declareOpportunity({
      id: open,
      actorId: wizard,
      sourceRef: source,
      at: clock(),
      until: clock() + 1,
    });
    const teacher = b().marker;
    teacher();
    const offer = s.view(wizard).attempts.find((x) => x.adapterId === release.id);
    assert.ok(offer);
    s.execute(wizard, offer);
    open = null;
    assert.ok(!active && receipt.released);
    if (plan === 'hostile') access.window();
  }
  function expire() {
    assert.ok(active && clock() === receipt.at + 6);
    if (a().con === marker) a().con = null;
    receipt.expired = clock();
    active = false;
    mission().state = 'expired';
  }
  return {
    adapters: [arm, release],
    start,
    signal,
    expire,
    active: () => active,
    record: () => structuredClone(receipt),
  };
}
