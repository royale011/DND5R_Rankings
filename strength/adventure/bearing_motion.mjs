import assert from 'node:assert/strict';
import { notebook } from './bearing_journal.mjs';
import { clear, solid, zones, cove } from './dens_board.mjs';
import { pointAt } from './dens_inbound.mjs';
const owner = 'wizard',
  pilot = 'warlock';
const ref = 'project:declared-route-2D';
const name = 'corridor-turn';
export function navigator(h, form, index, arrive) {
  const { at, clock, leaseFor, rule, able } = h,
    cfg = h.situation.bearing;
  const book = notebook(owner, { strict: cfg.strict });
  const active = () => form.active() && able(owner);
  const t = () => leaseFor(owner);
  const regular = ['Druid', 'Druid/Circle of the Moon/XPHB', 'Wizard/Transmuter/AU'].includes(form.role);
  let pushed = null,
    retraced = null,
    finished = false;
  function declaration(signal) {
    assert.ok(
      signal.who === 'rogue' &&
        signal.to === owner &&
        signal.at === clock() &&
        at(owner) === zones[cove] &&
        able(owner),
    );
    book.begin({
      owner,
      at: signal.at,
      id: signal.id,
      from: 'cove',
      declared: cfg.intent,
      retained: regular,
    });
  }
  function observe(id, a, b, kind, knows, range) {
    const v = b.map((n, j) => n - a[j]);
    assert.ok(active() && Math.max(...v.map(Math.abs)) === 5);
    const valid = knows && range;
    book.step({
      owner,
      at: clock(),
      id,
      kind,
      direction: knows ? v.map(Math.sign) : null,
      distance: range ? 5 : null,
      evidence: valid ? (kind === 'forced' ? 'confirmed' : 'tracked') : 'incomplete',
    });
  }
  function leg(id, i) {
    if (finished || !cfg.intent || !regular) return;
    const known = !(i === 28 && h.situation.wing.skip);
    observe(id, pointAt(i + 1, true), pointAt(i, true), 'self', known, known);
    if (i === 28 && regular && cfg.intent && known) book.remember(name);
  }
  function land(move) {
    if (finished || !cfg.intent || !regular) return;
    observe(move.id, move.from, move.to, 'self', true, true);
    if (move.to[0] === 160) {
      finished = true;
      book.finish({ owner, id: move.id, at: clock(), place: 'B13-entry' });
    }
  }
  // Hypothetical pressure only: the same one-cell current acts during an
  // actual flying turn. It is a world event, not a Dash or a free PC action.
  const shift = h.operation('bearing-current', ref, {
    world(ctx) {
      assert.ok(
        t() && !pushed && index() === 28 && at(owner) === zones[28] && active() && cfg.drift !== 'off',
      );
      const from = pointAt(28, true),
        to = pointAt(27, true);
      assert.ok(rule.walk([from, to], { blocked: solid }).feet === 5);
      return { ok: true, apply: true, effects: [h.moveEffect([owner], zones[28], zones[27])] };
    },
    apply(ctx) {
      const p = pointAt(28, true),
        q = pointAt(27, true);
      const see = clear(p, q);
      observe(
        ctx.actionId,
        p,
        q,
        'forced',
        see && cfg.drift !== 'no-heading',
        see && cfg.drift !== 'no-length' && cfg.drift !== 'return',
      );
      pushed = {
        id: ctx.actionId,
        at: clock(),
        spent: t().moved,
        carry: t().diagonal ?? 0,
        from: 28,
        to: 27,
      };
      arrive(27);
    },
  });
  const anchor = h.action(
    'bearing-revisit',
    ref,
    (o) => {
      if (
        o.actorId !== owner ||
        !t() ||
        !active() ||
        !pushed ||
        retraced ||
        cfg.drift !== 'return' ||
        at(owner) !== zones[27] ||
        index() !== 27 ||
        t().moved + 5 > t().movement
      )
        return [];
      return [{ channel: 'movement', to: zones[28] }];
    },
    () => ({ ok: true, apply: true, effects: [h.moveEffect([owner], zones[27], zones[28])] }),
    (ctx) => {
      const cost = rule.cost(pointAt(27, true), pointAt(28, true), t().diagonal ?? 0);
      assert.equal(cost.feet, 5);
      t().diagonal = cost.carry;
      t().moved += 5;
      retraced = { id: ctx.actionId, at: clock(), paid: t().moved, carry: t().diagonal };
      book.returnTo({
        owner,
        name,
        at: clock(),
        id: ctx.actionId,
        confirmed: clear(pointAt(27, true), pointAt(28, true)),
      });
      arrive(28);
    },
  );
  function moved(s, id, op) {
    if (id !== owner || op !== 'wing-fly' || finished || index() !== 28 || pushed || cfg.drift === 'off')
      return;
    const token = s.schedule({ adapterId: shift.id, sourceRef: ref, at: clock() });
    s.advanceTo(clock());
    assert.ok(
      pushed?.id === token && index() === 27 && at(owner) === zones[27] && pushed.spent === t().moved,
    );
  }
  function send(ctx) {
    return book.deliver({
      owner,
      to: pilot,
      at: clock(),
      id: ctx.actionId,
      together: at(owner) === 'cove' && at(pilot) === 'cove',
      awake: able(owner) && able(pilot),
    });
  }
  function report(s) {
    const changes = pushed
      ? s.session.audit().find((e) => e.type === 'world' && e.actionId === pushed.id)?.changes
      : null;
    assert.ok(
      !pushed || changes?.some((x) => x.id === owner && x.from === zones[28] && x.at === zones[27]),
    );
    return { book: book.read(), pushed, retraced, changes };
  }
  return {
    declaration,
    leg,
    land,
    adapters: [shift, anchor],
    moved,
    report,
    send,
    choose: (v) => v.attempts.find((d) => d.adapterId === anchor.id),
  };
}
