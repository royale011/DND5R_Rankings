// An actual visible casualty at the bend. Losing sight or seeing an empty
// square is not contact. This plan buys no actions; the normal adapters
// still have to step, cast and bring the party back.
let reviewed = null;
function assistance(view) {
  if (
    withdrawn ||
    drag ||
    healed ||
    known === null ||
    loc(R) >= M ||
    loc(R) < 80 ||
    known < 80 ||
    loc(S) !== known ||
    !visible(loc(R), known) ||
    known >= loc(R) ||
    reviewed !== null ||
    patient.hp ||
    patient.dead
  )
    return;
  reviewed = clock();
  const start = loc(R),
    turn = t(R);
  const has = (spell, rank) =>
    pilot.sourceInventory.some((x) => x.resource === spell && x.families?.includes('slot')) &&
    actor.prepared.has(spell) &&
    actor.slots[rank - 1] > 0 &&
    spent !== turn.token;
  const path = [];
  let carry = turn.diagonal ?? 0,
    effort = 0;
  const action = channelFree(R, 'main');
  const dash = view.attempts.some((x) => x.adapterId === 'dash' && x.channel === 'main');
  const pace = turn.movement - turn.moved;
  const max = pace + (dash ? actor.p.speed : 0);
  const voice = pilot.identity === 'Bard' && channelFree(R, 'bonus') && has(word, cfg.heal ?? 1);
  const direct =
    pilot.identity === 'Bard' &&
    action &&
    cfg.jump &&
    cfg.extract &&
    message.order().consent &&
    has(door, 4) &&
    rule.distance(track[known + 1], track[cove]) <= 500;
  let plan = null;
  for (let i = start; i > known; i--) {
    if (!visible(start, i)) break;
    if (i < start) {
      const step = rule.cost(track[i + 1], track[i], carry);
      effort += step.feet;
      carry = step.carry;
    }
    const gap = rule.distance(track[i], track[known]);
    const touch = i === known + 1 && gap <= 5;
    const clear = visible(i, known);
    const back = rule.walk(track.slice(i, M + 1), { carry }).feet;
    path.push({ i, effort, gap, clear, back });
    if (!clear || effort > max) continue;
    if (touch && effort <= pace && direct) plan = { mode: 'door', i };
    else if (
      voice &&
      gap <= 60 &&
      (!cfg.extract || !message.order().consent || !cfg.jump || gap > 30) &&
      (use !== 'reserve' || back + effort <= max)
    )
      plan = { mode: 'word', i };
    else if (touch && action && effort <= pace && !patient.stable) plan = { mode: 'medicine', i };
    else if (touch && action && effort <= pace && patient.stable && h.freeHand(R))
      plan = { mode: 'carry', i };
    if (plan) break;
  }
  const protectedSearch = !plan && concealed() && turn.movement === actor.p.speed && action && voice;
  const mode = plan?.mode ?? (protectedSearch ? 'screened' : 'withdraw');
  bark.push({
    op: 'plan',
    at: clock(),
    from: start,
    target: known,
    mode,
    goal: plan?.i ?? null,
    voice,
    direct,
    action,
    dash,
    pace,
    max,
    stable: patient.stable,
    available: actor.slots.slice(),
    path,
  });
  if (mode === 'withdraw') withdrawn = true;
}
