// Child edition: keep the public order to hurry unless a foe is actually
// in sight on entry. The existing resolver still controls all legal actions.
import {chooseMountainReturn as previous} from './initial_policy.mjs';
export function chooseMountainReturn(v){
  if(v.phase==='entry'&&v.foes.length){
    return previous({...v,order:{...v.order,pace:'ordinary'}});
  }
  return previous(v);
}
