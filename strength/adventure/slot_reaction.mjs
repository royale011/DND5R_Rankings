// Shared controller for the signed Wizard seat only. The actual inventory,
// reaction and spell-slot debit remain in the original payment authority.
import {atTrigger} from './controlled-trigger.mjs';
import {response,plans} from './slot_policy.mjs';
import assert from 'node:assert/strict';
export function resourceDecisions(){
  const plan=process.env.ADVENTURE_RESERVE;
  assert.ok(plans.includes(plan));
  const payments=[],choices=[];
  let untilOwnTurn=false;
  function before(b){
    if(b.kind==='turn'&&b.index===0)untilOwnTurn=false;
  }
  function attempt(a,t,cantrip,target,people,carrier=false){
    const answer=response(plan,a.slots,cantrip,target,people,carrier);
    choices.push({...t,...answer,slots:a.slots.slice()});
    return answer.spell;
  }
  function adjust(actor,id,attacker,roll,bonus,ac,boundary,now){
    if(actor.p.cls!=='Wizard')return ac;
    if(untilOwnTurn)return ac+5;
    if(plan==='bare'||roll===20||roll===1||roll+bonus<ac||roll+bonus>=ac+5)return ac;
    if(actor.dead||!actor.hp||!actor.react||actor.incapacitated||actor.special?.incapacitated||
        !actor.prepared.has('Shield')||!actor.slots.some(Boolean))return ac;
    const self=!!actor.special.onTurn,prior=!!actor.slotTurn;
    const old=actor.slots.slice();
    const charge=atTrigger(actor,{spell:'Shield'},()=>{
      const cost=actor.can('Shield',1,{adventureFamily:'slot',offTurn:!self,material:true});
      if(!cost)return false;
      assert.ok(cost[0]==='slot'&&actor.pay('Shield',cost)&&!actor.react);
      assert.equal(!!actor.slotTurn,self||prior);
      assert.deepEqual(actor.slots,old.map((x,j)=>x-Number(j===cost[1]-1)));
      payments.push({id,attacker,roll,bonus,ac,turn:boundary.index,round:boundary.round,
          at:now,rank:cost[1],before:old,after:actor.slots.slice(),self,prior});
      return true;
    });
    if(charge)untilOwnTurn=true;
    return charge?ac+5:ac;
  }
  return {before,attempt,adjust,ledger:()=>structuredClone({choices,payments})};
}
