// Same briefing, no knowledge of the enemy schedule. Notice a local threat,
// then react on the next round instead of screening at first sight.
import {runProtectedTrip as previous} from './initial_policy.mjs';
export function runProtectedTrip(h){
  let noticed=null;
  return previous({...h,seat(id){
    const seat=h.seat(id);
    if(id!=='Fighter')return seat;
    return {view:seat.view,act(action){
      if(action.adapterId==='screen'){
        const v=seat.view().visible;
        if(!v.awake||!v.threat)throw Error('no visible threat');
        noticed??=v.round;
        if(noticed===v.round)return null;
      }
      return seat.act(action);
    }};
  }});
}
