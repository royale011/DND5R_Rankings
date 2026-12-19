// Pure discovery. Input is the actor's observation, never a scene, task key,
// source packet, or payment service. `study` is NOT a casting path.
export function compatible(effect, b) {
  switch (effect) {
    case 'release': return b.seen && b.feet <= 60 && b.form !== 'section' && !b.open &&
      (b.restraints == null || b.restraints.some(l => l.active && l.kind !== 'other'));
    case 'bore': return b.seen && b.feet <= 30 && !b.opening &&
      (b.material == null || ['wood','plaster','stone'].includes(b.material));
    case 'reshape': return b.touch && !b.opening && (b.material == null || b.material === 'stone');
    default: return false;
  }
}

export function proposals(observation, spell) {
  const {own:{state}, visible} = observation;
  return state.paths.filter(p => p.spell === spell).flatMap(path => visible.barriers
    .filter(b => compatible(path.effect, b)).flatMap(b => {
      const cast = {spell, target:b.id, grantId:path.grantId, route:path.route, rank:path.rank};
      if (path.effect === 'release') return [cast];
      if (path.effect === 'bore') return [{...cast, design:{kind:'passage', width:5, height:8, depth:20}}];
      const choices = [{...cast, design:{kind:'passage', width:5, height:5, depth:5}}];
      if (b.form !== 'section' && (b.size == null || ['Tiny','Small','Medium'].includes(b.size)))
        choices.push({...cast, design:{kind:'coffer', hinges:2, latch:true}});
      return choices;
    }));
}

// An owned, changeable occupation plus an actual study opportunity, not
// elective-list membership. Changes still require the actor's real receipt.
export function studyOptions(o) {
  return o.own.state.study.filter(p => o.visible.barriers.some(b => compatible(p.effect, b)));
}
