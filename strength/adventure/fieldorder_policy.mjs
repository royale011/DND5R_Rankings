// Use only the current offer from the actual scene/player projection. This is
// one fixed demonstration policy, not an optimizer or a hidden-scene planner.
export function chooseSupport({attempts}) {
  return attempts.find(a=>a.kind==='bless') ?? null;
}
