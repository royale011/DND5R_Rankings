// The group agrees to leave room at the bend. An ambulatory member who
// already stopped outside spends movement on a later own turn. No knowledge
// of a hidden companion, bypassing a blocker or credit for a second arrival.
import {chooseMountainReturn as previous} from './initial_policy.mjs';
export function chooseMountainReturn(v){
  const plan=previous(v);
  if(v.phase==='retreat'&&v.order.goal==='withdraw'&&v.own.able&&v.point<=20&&
      !v.rescue.carriedBy&&!v.rescue.passenger&&plan.goal===20){
    return {...plan,goal:15};
  }
  return plan;
}
