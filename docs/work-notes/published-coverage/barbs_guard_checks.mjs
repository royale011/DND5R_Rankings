import assert from 'node:assert/strict';
import {sccRollEligible} from './barbs_roll_subject.mjs';
import {workshopTick,workshopTurn} from './barbs_strict_runtime.mjs';
for(const [actor,opt,answer] of [
  [{m:{type:'construct'},hp:1},{},true],[{m:{type:'construct'},hp:0},{},false],
  [{m:{type:'object'},hp:80},{},false],[{hp:0,dead:false},{allowedAtZero:true},true],
  [{hp:0,dead:true},{allowedAtZero:true},false],[{hp:10},{removed:true},false],
  [null,{},false],[null,{abstractCreature:true},true],[null,{abstractCreature:true,removed:true},false],
])assert.equal(sccRollEligible(actor,opt),answer);
let flagged=0;
const first={react:true},second={react:false};
const day={party:[first,second],w:{sccStrictAudit:()=>flagged++}};
const tick=d=>{for(const a of d.party)a.react=true;};
workshopTick(day,tick);
assert.equal(second.react,false);assert.equal(flagged,1);
workshopTurn(day,0);workshopTurn(day,1);assert.equal(second.react,true);
second.react=false;assert.equal(second.react,false);
workshopTick(day,tick);assert.equal(second.react,false);
workshopTurn(day,1);assert.equal(second.react,true);
const a={react:true},b={react:true},next={party:[a,b],w:{sccStrictAudit:()=>flagged++}};
workshopTick(next,tick);workshopTurn(next,0);b.react=false;workshopTurn(next,1);assert.equal(b.react,true);
const original={party:[{react:true},{react:false}],w:{sccStrict:false}};
workshopTick(original,tick);assert.equal(original.party[1].react,true);
console.log('9 living/removed/abstract cases and 4 round-boundary paths passed');
