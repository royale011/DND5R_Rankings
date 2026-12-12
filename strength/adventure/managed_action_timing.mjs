// Authority-side adapter planner. Never opens turns or changes source IO prices.
import {readFileSync} from 'node:fs';
const evidence=JSON.parse(readFileSync(new URL('./managed-action-timing.json',import.meta.url)));
const sameRef=(a,b)=>a&&b&&['sourceId','path','pointer','sha256'].every(k=>a[k]===b[k]);
const magic={channel:'main',occupancy:0};
// Exclusive elapsed work and its required Magic are two different constraints.
// Debit the original turn authority, not a second per-person quota.
export function withCastingMagic(turns,canConcentrate){
  return Object.freeze({...turns,
    actionAllowed(id,plan){return turns.actionAllowed(id,plan)&&(!plan.castingMagic||
      (canConcentrate(id)&&turns.currentTurn(id)?.kind==='exploration'&&turns.actionAllowed(id,magic)));},
    actionStarted(id,plan){turns.actionStarted(id,plan.castingMagic?magic:plan);}
  });
}
export function bindActionTiming(mode,turns,stationary){
  if(!['turn-point','elapsed-work'].includes(mode))throw Error('unknown action timing binding');
  function point(id,plan,ref){
    const turn=turns.currentTurn(id);
    if(mode!=='turn-point'||turn?.kind!=='exploration'||turn.actorId!==id)return plan;
    if(!stationary(id))throw Error('execution gap: finish the current movement/work segment before an action point');
    return {...plan,duration:0,occupancy:0,actionPoint:{turn:turn.id,sourceRef:ref.sourceId}};
  }
  return {
    cast(id,cost,plan){
      const print=evidence.spells[cost.spell],t=cost.cast.timing;
      if(t.requiresCastingConcentration){
        // The bound long payment here is a slotless, non-consuming ritual.
        // Never start-charge a future slotted long cast (XPHB p.236), or
        // assume an interruption rule for unreviewed consumed components.
        if(cost.channel!=='exclusive'||t.action!=='Magic'||cost.route!=='ritual'||cost.slotRank!==null||
          cost.cast.components.materials.some(m=>m.consumed))throw Error('execution gap: unbound long casting payment');
        return {...plan,castingMagic:evidence.rules.castingTime.ref.sourceId};
      }
      if(!sameRef(cost.printRef,print?.ref)||t.kind!=='spell'||t.action!=='Magic'||
        t.base.number!==1||!['action','bonus'].includes(t.base.unit)||t.extraSeconds!==0||
        t.minimumSeconds!==0||t.requiresCastingConcentration!==false||
        cost.channel!==(t.base.unit==='bonus'?'bonus':'main'))return plan;
      if(cost.route==='intervention'){
        const di=evidence.intervention.ref;
        if(t.base.unit!=='action'||!cost.cast.castingSourceRefs.some(r=>sameRef(r,di)))return plan;
        return point(id,plan,di);
      }
      if(!['slot','arcanum','cantrip','mastery','free'].includes(cost.route)||print.time.length!==1||
        print.time[0].number!==1||print.time[0].unit!==t.base.unit||print.time[0].condition)return plan;
      return point(id,plan,print.ref);
    },
    item(id,adapterId,plan){
      const ref=evidence.items[adapterId];
      return ref&&plan.channel==='bonus'?point(id,plan,ref):plan;
    }
  };
}
