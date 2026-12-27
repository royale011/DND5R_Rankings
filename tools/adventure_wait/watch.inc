  idleRead() {
    if (
      frame ||
      !started ||
      stopReason ||
      alarm ||
      mapOpened ||
      mapUnveiled ||
      gaps.size ||
      round < 151 ||
      clock() >= EPOCH + 5880
    )
      return null;
    if (day.parityActive || day.canBarb || day.warlordActive || day.canDunamancy || day.publicParty)
      return null;
    const stops = [EPOCH + 5880];
    if (clock() < EPOCH + 1800) stops.push(EPOCH + 1800);
    for (const deadline of recovery.values()) stops.push(deadline);
    for (const effect of effects.all()) {
      if (effect.spell !== 'Light') return null;
      stops.push(effect.until);
    }
    for (const n of rows) {
      if (
        n.attackedAt !== undefined ||
        n.alerted ||
        n.alarmAt !== undefined ||
        n.slow ||
        n.poisonThrough !== undefined ||
        n.forwardWatch ||
        n.vex ||
        n.e?.sorrowBy ||
        n.e?.blindOwner
      )
        return null;
      const left =
        n.departed === true &&
        n.force === 1 &&
        n.passedLast != null &&
        n.passedLast <= clock() &&
        n.e.sceneDeparted === true;
      if (
        (n.departed && !left) ||
        (n.force === 1 && !n.actor.dead && !left) ||
        (n.force === 2 && (n.assembly || n.released))
      )
        return null;
      if (n.force === 2 && n.lastKnown?.size) return null;
      for (const item of n.items) if (item.litAt != null && item.until > clock()) stops.push(item.until);
    }
    for (const m of pcs) {
      const a = m.actor,
        order = orders[m.id];
      if (
        m.area !== 'outside' ||
        m.xy[2] !== 0 ||
        m.node !== (order.watchPoint ?? 'junction') ||
        order.goal !== 'intercept' ||
        order.challenge ||
        order.releaseConcentration ||
        order.mapHandling ||
        m.segment ||
        m.slow ||
        m.vex ||
        m.poisonThrough !== undefined ||
        m.delegate
      )
        return null;
      if (
        (!a.hp && !a.dead && !a.stable) ||
        a.special.atoned?.size ||
        a.twilight ||
        a.prayer ||
        a.bodies.length ||
        a.summon ||
        a.cannon ||
        a.con ||
        a.incapacitated ||
        a.special.incapacitated ||
        a.special.onTurn
      )
        return null;
    }
    const recent = (stamp) => (clock() - stamp <= 12 ? ['live', clock() - stamp] : ['old', stamp]);
    const memories = [...knowledge].map(([id, k]) => [
      id,
      {
        ...k,
        actions: [...k.actions].map(([n, v]) => [n, { ...v, at: recent(v.at) }]),
        healing: [...k.healing].map(([n, v]) => [n, { ...v, at: recent(v.at) }]),
      },
    ]);
    const shape = structuredClone({
      inventory: stock.inventory.history().length,
      gift,
      doors,
      ground,
      orders,
      memories,
      actors: roster.map((m) => m.io.snapshot()),
      rng: [day.r, ...day.rd].map((q) => q.x),
      effects: effects.all().map((e) => [e.id, e.spell, e.caster.id, e.itemId, e.until]),
      recovery,
      bodies: [...pcs, ...rows].map((r) => [
        r.id,
        r.node,
        r.xy,
        r.area,
        r.departed,
        r.passedLast,
        r.e?.sceneDeparted,
        r.held,
        r.items,
        r.react,
        r.lastAction,
        r.lastKnown,
        r.path,
        r.segment,
        r.turn % 2,
        life(r.actor),
        r.actor.prone,
        r.dodge,
        r.sleep,
      ]),
      exposure: visit.read(),
      firstSeenHalt,
    });
    return { shape, epoch: round, stops, moves: history.length };
  },
  idleShift(now, dt) {
    const rounds = dt / 6;
    round += rounds;
    for (const p of [...pcs, ...activeRows]) p.turn += rounds;
    for (const p of activeRows) if (/^u22-dire-wolf-\d\d$/.test(p.id)) p.steps += 4 * rounds;
    for (const p of pcs) if (p.actor.hp > 0 && !p.actor.dead) p.actor.special.ownerTurns += rounds;
    for (const k of knowledge.values())
      for (const table of [k.healing, k.actions])
        for (const v of table.values()) {
          if (now - v.at < 12) v.at += dt;
        }
    visit.tick(now + dt, [], () => {
      throw Error('indoor timer inside outdoor wait');
    });
  },
  idleDetails() {
    return [
      round,
      pcs.map((p) => [p.turn, p.actor.special.ownerTurns, p.actor.special.onTurn]),
      activeRows.map((n) => [n.turn, n.steps]),
      [...knowledge].map(([id, k]) => [id, [...k.healing], [...k.actions]]),
      visit.read(),
      [...recovery],
      history.length,
    ];
  },
  idleLog() {
    return history;
  },
