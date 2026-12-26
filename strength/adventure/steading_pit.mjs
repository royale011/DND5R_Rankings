import {distance, EPS, intersects} from './steading_geometry.mjs';

// Only the known D33 near bank is bound, not arbitrary Dimension Door targets.
export function makePitEscape({geometry, knowledge, interrupted, cast, own, effects,
                               bodies, day, damage, silenceAt}, sources) {
  const trapped = new Map();
  const spell = sources['Dimension Door'];
  const name = spell.raw.name;
  const bank = 'secretDoorEast';
  function trap(r) {
    const knownBank = knowledge.get(r.id).places.has(bank);
    trapped.set(r, {destination:knownBank ? [...geometry.points[bank]] : null, failed:false});
  }
  function recover(r, order) {
    const pit = trapped.get(r);
    if (!pit || r.node !== 'd33-pit-floor') return false;
    if (!['explore','return'].includes(order.goal) || interrupted(r) || pit.failed) return true;
    const destination = pit.destination;
    if (!destination || distance(r.xy,destination) > spell.raw.range.distance.amount+EPS) {
      pit.reason = 'no remembered near-bank landing within Dimension Door range';
      return true;
    }
    if (silenceAt(r.xy)) {
      pit.reason = 'the verbal component is blocked by Silence';
      return true;
    }
    const invisibilities = effects.current('Invisibility').filter(e=>e.targets.has(r.id));
    const rank = cast(r,name,spell.raw.level);
    if (rank === null) {
      pit.reason = 'no payable prepared Dimension Door';
      return true;
    }

    // Check the actual landing after payment. The waypoint is supported floor
    // in this local layout; the spell's own blocked-landing rule beats the
    // general teleportation fallback. No path through or opening of the lid.
    const from = [...r.xy];
    const occupied = bodies().some(b=>b!==r&&!b.actor.dead&&intersects({...r,xy:destination},b));
    own(r,name,spell.ref.sourceId,()=>{
      if (!occupied) {
        r.xy=[...destination]; r.node=bank; r.area='treasure'; r.segment=null;
        delete r.returnPath;
        trapped.delete(r);
        order.goal='return';
      }
      return {purpose:'D33 near-bank retreat',rank,from,destination,to:[...r.xy],arrived:!occupied,
        movement:0,destinationBasis:'previously visited near-bank floor',sourceRef:spell.ref.sourceId,
        teleportationRef:sources.teleportation.ref.sourceId};
    });
    // The normal cast ends Invisibility for this target. Leave any other
    // targets and their remaining duration alone.
    for (const e of invisibilities) if (!e.targets.size) effects.end(e,'last target cast a spell');
    if (occupied) {
      // This retreat policy does not keep buying retries at a failed landing.
      pit.failed = true;
      pit.reason = 'Dimension Door failed at an occupied landing';
      damage(r,day.rd[r.pc].sum(4,6),{type:'force',cause:name});
    }
    return true;
  }
  function gaps() {
    // Do not stop native death saves, recovery or other actors' ongoing turns.
    return Array.from(trapped,([r,pit])=>{
      const reason = [pit.reason,interrupted(r) ? 'unable to self-cast' : null].filter(Boolean).join('; ') || 'escape pending';
      return {reason:`D33: ${r.id} remains in the closed 30-foot pit (${reason}); further rescue is not bound.`,
        sourceRef:sources['pit-and-cask'].ref.sourceId};
    });
  }
  return {trap,recover,gaps};
}
