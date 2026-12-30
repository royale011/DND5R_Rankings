import assert from 'node:assert/strict';

export async function observe(q, { load, digest, state, start }) {
  const { openWorkshopExit } = await load('workshop_exit');
  const positions = { wizard: '13', cleric: q.layout === 'near' ? '13' : '11c', warlock: '13', rogue: '11c' };
  const dagger = {
    id: 'knife',
    holder: 'rogue',
    held: true,
    kind: 'plain',
    uid: 'Dagger|XPHB',
    sourceRef: '5etools-src/data/items-base.json#/baseitem/49',
  };
  const h = openWorkshopExit({
    entry: 'outer-and-secret-door-reached',
    interrupts: 'no-pending-hostile-reaction',
    seed: q.seed,
    positions,
    items: [dagger],
  });
  const begin = start(h);
  h.enter();
  const orders = [];
  function pc(t) {
    const id = t.id;
    h.begin(id);
    const options = () => h.player.view(id).attempts;
    const find = (key, ok = () => true) => options().find((d) => d.adapterId === key && ok(d));
    const spend = (d) => {
      if (!d) return false;
      const [ticket] = h.quotes(id, d);
      assert.ok(ticket);
      const key = h.commit(ticket);
      orders.push([t.round, id, key, d.adapterId, d.target ?? null, d.rank ?? 0]);
      const next = h.result().next;
      if (next.kind === 'reaction') h.gm.resolveCounterspell(key, Math.min(...next.decision.ranks));
      return true;
    };
    const chosen = ['restore', 'rescue', 'mass'].includes(q.plan)
      ? ['help-main', 'help-bonus']
      : ['help-bonus', 'help-main'];
    if (q.plan === 'mass')
      spend(find('help-mass') ?? find(chosen[0]) ?? find(chosen[1]) ?? find('aid-lift') ?? find('aid-check'));
    else if (q.plan === 'rescue')
      spend(find(chosen[0]) ?? find(chosen[1]) ?? find('aid-lift') ?? find('aid-check'));
    else if (q.plan === 'carry') spend(find('aid-lift') ?? find('aid-check'));
    else spend(find(chosen[0]) ?? find(chosen[1]) ?? find('aid-check') ?? find('aid-lift'));
    const here = h.player.view(id).observation.visible;
    const active = here.pillars?.find((p) => p.humming);
    const carry = h.result().activeLoad;
    if (carry) {
      spend(find('withdraw-dash'));
      for (let i = 0; i < 4; i++) if (!spend(find('withdraw-walk'))) break;
    } else if (t.round < 3 && here.room === '13' && active) {
      spend(find('dispel-pillar', (d) => d.target === active.id));
    } else if (t.round < 3 && here.room === '11c' && id === 'rogue') {
      spend(find('dagger-body'));
    } else {
      if (t.round >= 4) spend(find('withdraw-dash'));
      else spend(find('withdraw-disengage'));
      for (let i = 0; i < 4; i++) if (!spend(find('withdraw-walk'))) break;
    }
    // People on the safe side still have their own real action windows.
    if (here.room !== 'retreat-safe' && h.player.view(id).observation.visible.room === 'retreat-safe') {
      spend(find('help-mass') ?? find(chosen[0]) ?? find(chosen[1]) ?? find('aid-check'));
    }
    h.end();
  }
  for (let i = 0; i < 80; i++) {
    const t = h.result().next;
    if (t.kind === 'ended') break;
    if (t.kind === 'pc-window') pc(t);
    else {
      assert.ok(['pc-skipped', 'enemy-turn'].includes(t.kind));
      h.gm.advance();
    }
  }
  const r = h.result();
  assert.deepEqual(r.faults, []);
  assert.equal(r.next.kind, 'ended');
  const fees = r.payments.map((e) => [
    e.id,
    e.actor,
    e.at,
    e.cost?.slotRank ?? e.cost?.rank,
    e.cost?.spell ?? null,
  ]);
  return {
    begin,
    end: state(h),
    loc: r.positions,
    now: r.at,
    round: r.round,
    stop: r.next.reason,
    objective: r.objective,
    withdrawal: r.withdrawal,
    freedom: r.mageThreat,
    checks: r.checks,
    orders,
    paid: fees,
    reactions: r.reactions.map((v) => [v.actionId, v.spell, v.status, v.caster, v.at]),
    events: r.turnLog,
    tape: digest(h.audit()),
    gap: [],
  };
}
