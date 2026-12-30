// The caller supplies the living figures in clear view, with what can
// actually be seen in their hands. No player sheets or referee HP.
import assert from 'node:assert/strict';
import {chooseTarget} from './target_draw.mjs';

export const modes=['order','draw','near','observe','names','rod','chime','both'];

export function visibleThreats(seed,mode,note) {
  assert.ok(modes.includes(mode));
  const seen=new Map();
  const priorRod=mode==='rod'||mode==='both', priorChime=mode==='chime'||mode==='both';
  const names=mode==='names'||mode==='both';
  function witness(id,cue){
    assert.ok(['cast','swing','impact','harm'].includes(cue));
    if(!seen.has(id))seen.set(id,new Set());
    seen.get(id).add(cue);
    note('witness',{id,cue});
  }
  function decide(round,part,figures,travel,last){
    const melee=part!=='fate';
    // The local policy stays in melee when moving would expose it to
    // opportunity attacks. A ranged effect never spends movement.
    const engaged=figures.some(p=>p.feet<=5);
    const limit=melee?(engaged?5:5+travel):120;
    const choices=figures.filter(p=>p.feet<=limit).map(({id,feet,rod,chime})=>{
      const prior=seen.get(id);
      const recognized=chime&&(names||priorChime)?'chime':rod&&(names||priorRod)?'rod':null;
      const evidence=chime&&priorChime?'ritual':
        rod&&prior?.has('impact')?'rod-hit':rod&&priorRod?'warned-rod':
        prior?.has('harm')?'harm':prior?.size?'action':'none';
      const danger=({ritual:0,'rod-hit':1,'warned-rod':1,harm:2,action:3,none:3})[evidence];
      const rank=['near','draw','order'].includes(mode)?[feet]:
        [danger,feet,Number(evidence==='none'),Number(id!==last)];
      return {id,feet,rod,chime,recognized,evidence,rank};
    });
    const address=['4E',20,'R3','Vecna',round,part];
    let result;
    if(mode==='order'){
      const min=Math.min(...choices.map(x=>x.feet));
      const candidates=choices.filter(x=>x.feet===min).map(x=>x.id);
      result={candidates,die:null,target:candidates[0]??null};
    }else result=chooseTarget(seed,address,choices);
    note('aim',{round,part,travel,last,limit,figures,choices,...result});
    return result.target;
  }
  return {witness,decide};
}
