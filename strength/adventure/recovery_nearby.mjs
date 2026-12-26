// A separate policy. Keep the ordinary medic's look back. Nearby allies
// assist only if the original action was genuinely idle, the same person
// remained within reach and nobody has already lifted them.
export function nearby(medic) {
  const last = new Map();
  return (v, plan, log) => {
    if (!v.own.able) return plan;
    if (v.rescue.passenger && v.phase === 'entry' && !v.door.blocked)
      return { ...plan, goal: 20, main: 'Dash', bonus: null, target: null };
    const primary = medic(v, plan, log);
    const previous = last.get(v.id);
    last.delete(v.id);
    if (
      primary.main !== 'wait' ||
      primary.bonus ||
      primary.goal !== v.point ||
      v.phase !== 'entry' ||
      v.point < 92.5 ||
      v.rescue.passenger ||
      v.rescue.carriedBy ||
      v.foes.length ||
      v.door.blocked
    )
      return primary;
    const patient = v.allies.find(
      (x) =>
        x.visible && x.down && !x.dead && !x.carriedBy && x.reachable && x.sameZone && x.loadMode && x.id !== v.id,
    );
    if (!patient) return primary;
    last.set(v.id, { patient: patient.id, point: v.point, at: v.at });
    if (previous?.patient !== patient.id || previous.point !== v.point || v.at - previous.at > 6) return primary;
    log({ action: 'aid-before-meeting', id: v.id, target: patient.id });
    return { ...primary, main: 'lift', goal: 20, patient: patient.id, bonus: null, target: null };
  };
}
