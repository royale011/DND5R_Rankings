// Authority-side binding for the expansion's native, noncasting seats only.
import {Actor} from './native.mjs';
import {check,digest} from './live_actor.mjs';

export function bindExpansion({actor,sel,catalog,inventory}) {
  const {p}=actor,{subclass:s,access:a,expansion:x}=sel;
  check(actor instanceof Actor && s.active && s.acquiredAt===3 && s.activeSubclassLevel===p.level &&
    [3,7,11,17].includes(p.level) && p.level===sel.level && p.cls===a.planner.profile.cls &&
    p.short===x.short && p.short===sel.profile.short && sel.identity.startsWith(`${p.cls}/`) &&
    sel.identity.endsWith('/XPHB') && !p.publication && !p.named && !p.slots.length &&
    !actor.slots.length && !actor.prepared.size && !actor.arcanum.size && !a.planner.grants.length &&
    !a.planner.alwaysPrepared.length && !sel.direct.length && !Object.keys(sel.rules).length &&
    !s.casting.featureRef && s.subjectRef.sourceId===a.subjectRef.sourceId && s.baseRef.sourceId===a.classRef.sourceId,
    'not the selected noncasting expansion Actor');
  for(const ref of [s.subjectRef,s.baseRef,s.acquisitionRef,...sel.classFeatures,...s.features.map(f=>f.ref)])catalog.verifySource(ref);
  function snapshot(){
    const {revision:inventoryRevision,...visibleInventory}=inventory.read();
    check(typeof inventoryRevision==='string'||Number.isSafeInteger(inventoryRevision),'missing inventory revision');
    const state=structuredClone({hp:actor.hp,maxHp:p.hp,dead:actor.dead,
      incapacitated:actor.dead||actor.hp<=0||!!actor.incapacitated||!!actor.special.incapacitated,
      exhaust:actor.exhaust,level:p.level,mod:p.mod,stat:p.stat,advantage:p.adv,checkFloor:p.floor,speed:p.speed,
      slots:actor.slots,prepared:[...actor.prepared],arcanum:[...actor.arcanum],inventory:visibleInventory});
    return {state,inventoryRevision,version:digest([sel.sourceId,p.adventureActorId,inventoryRevision,state])};
  }
  return {snapshot,enumerate:()=>Object.freeze([]),commit:()=>false,
    plan:()=>check(false,'no spell route for expansion selection'),recover:()=>({ok:false})};
}
