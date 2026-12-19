// An open-roll table. Only an actor’s own failure (either the first or
// the highest possible roll), without the DC or an ally's result. In this fixed party the unmodified check cannot
// improve. Other sources and approaches remain outside this experiment.
import {chooseMountainReturn as previous} from './before_feedback.mjs';
export function chooseMountainReturn(v){
  if(!v.exhaustedPush||v.phase!=='entry'||v.point>=90||v.order.main!=='auto')return previous(v);
  // Keep withdrawing when the door goes out of sight. A visible reopened
  // door removes the stale conclusion. No generalisation to a different lock.
  const changed=v.point>=75&&!v.door.blocked;
  if(changed)return previous(v);
  // Pre-agreed time for a companion to respond, regardless of the unseen
  // state behind the door. Holding position still permits other actions.
  return previous({...v,order:{...v.order,goal:v.waitAtDoor?'hold':'withdraw'}});
}
