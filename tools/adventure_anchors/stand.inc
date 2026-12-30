// A briefed party can make a standing departure together. Use only
// one's own status, pay through the real host, and preserve the next tick.
// The actor may not move before standing has completed.
function standTogether(h, light) {
  const waiting = team.filter((id) => h.publicView(id).prone);
  if (!waiting.length) return;
  const moves = waiting.map((id) => h.start(id, { adapterId: 'plague:stand' }));
  h.session.advanceTo(Math.max(...moves.map((r) => r.due)));
  for (const id of waiting) {
    need(!h.publicView(id).prone, 'standing did not complete');
    if (!light) h.settle(id);
  }
}
