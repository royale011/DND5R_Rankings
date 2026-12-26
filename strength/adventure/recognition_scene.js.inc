function evidence(id) {
  const sample = specimen.by(id);
  const landmark = identified(id);
  const accessible = there(id) && holder(gem) === null && at(gem) === loot;
  const sight = accessible && visibleStone(coords[spot], coords[loot]);
  const scene = {
    sample,
    description: landmark,
    accessible,
    sight,
    hidden: object === 'buried',
    obvious: situation.appearance === 'obvious' && object === 'loose',
    located: false,
  };
  return { ...scene, decision: identify(scene) };
}
const visible = h.operation('recognize-sapphire', ruleSource, {
  world(ctx) {
    const actor = ctx.attempt.who;
    const proof = evidence(actor);
    assert.ok(proof.decision === 'recognize' && proof.description && proof.sample && !discovery && !alert);
    return { ok: true, apply: true, payload: { actor, proof } };
  },
  apply(ctx, { payload }) {
    discovery = {
      actor: payload.actor,
      at: clock(),
      id: ctx.actionId,
      finding: 'loose',
      feet,
      proof: payload.proof,
    };
  },
});
