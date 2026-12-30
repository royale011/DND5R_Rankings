// First four are controlled seat tests, not a planner. The cooperative
// rule reads only public capability signals, no future initiative.
import assert from 'node:assert/strict';
export function arrange(plan,people,seed,torch) {
  const order=people.map(v=>v.id);
  assert.ok(['second','last','leader','signal'].includes(plan));
  assert.ok(order.length>0&&new Set(order).size===order.length);
  const original=order[0];
  const lead=torch??(plan==='leader'?
    people.slice().sort((a,b)=>b.stealth-a.stealth)[0].id:original);
  assert.ok(order.includes(lead));
  const rest=order.filter(id=>id!==lead);
  if(plan==='leader')return [lead,...rest];
  if(plan!=='signal'){
    if(!rest.includes('wizard'))return [lead,...rest];
    const others=rest.filter(id=>id!=='wizard');
    return plan==='second'?[lead,'wizard',...others]:[lead,...others,'wizard'];
  }
  // Among equally useful followers, draw one tie independently per
  // position. A bonus-action Dash costs less in the back of the line.
  const priority=member=>member.canHeal?3:member.canStrike?2:member.canDash?0:1;
  const out=[lead];
  while(rest.length){
    const pool=people.filter(v=>rest.includes(v.id));
    const top=Math.max(...pool.map(priority));
    const ties=pool.filter(p=>priority(p)===top).map(v=>v.id).sort();
    const pick=ties.length===1?ties[0]:ties[draw(seed,ties.length,out.length)-1];
    rest.splice(rest.indexOf(pick),1);out.push(pick);
  }
  return out;
}
import {face} from './outpost_gate.mjs';
function draw(seed,n,k){return face(seed,n,'shaft-line',k)}
