// Pure geometry and player-knowledge checks shared by the gate replay and tests.
export function occupiesGate(point, width = 5) {
  const [x, y, z] = point;
  return z < 9.5 && Math.abs(x - 90) < width / 2 - 1e-8 && Math.abs(y) < 4 + width / 2 - 1e-8;
}
export function nextLeg(view, goal) {
  return view.door.blocked && view.point >= 90 && goal < 90 && view.door.distance > 5 ? 92.5 : goal;
}
export function reportable(crew, source, receiver) {
  if (!Array.isArray(crew) || crew.length !== 4 || new Set(crew).size !== 4) return false;
  const known = new Set(source.saw);
  return (
    source.able &&
    source.free &&
    receiver.able &&
    receiver.clear &&
    source.id !== receiver.id &&
    crew.includes(source.id) &&
    crew.includes(receiver.id) &&
    receiver.distance <= 30 &&
    receiver.saw.includes(receiver.id) &&
    crew.every((id) => known.has(id)) &&
    crew.some((id) => !receiver.saw.includes(id))
  );
}
