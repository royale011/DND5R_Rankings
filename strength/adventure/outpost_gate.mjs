// Conditional deployment at a two-leaf doorway. Defenders remain in 11b.
// The only attack target used by the policy is a visible standing guard.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

export function face(seed,size,...address){
  assert.ok(Number.isInteger(seed)&&seed>=0&&Number.isInteger(size)&&size>0);
  const cap=Math.floor(4294967296/size)*size;
  for(let attempt=0;;attempt++){
    const raw=createHash('sha256').update(JSON.stringify(['outpost',seed,...address,attempt])).digest().readUInt32LE(0);
    if(raw<cap)return 1+raw%size;
  }
}
export function stealth(seed,id,attempt,traits) {
  const {modifier,floor,advantage,armor}=traits;
  const faces=[face(seed,20,'cover',id,attempt,0)];
  if(armor!==advantage)faces.push(face(seed,20,'cover',id,attempt,1));
  const total=Math.max(floor,armor?Math.min(...faces):Math.max(...faces))+modifier;
  return {faces,total,hidden:total>=15};
}
export function shoot(seed,n,target,mod,pb,dodge,cover) {
  const roll=(size,tag,i)=>face(seed,size,'guard',n,target,tag,i);
  const faces=[roll(20,'attack',0)];
  if(!dodge)faces.push(roll(20,'attack',1));
  const die=Math.max(...faces),critical=die===20;
  const hit=critical || die!==1 && die+mod+pb>=19+cover;
  const dice=hit?Array.from({length:(1+(dodge?0:9))*(1+Number(critical))},(_,i)=>roll(6,'piercing',i)):[];
  const raw=hit?dice.reduce((u,v)=>u+v,mod):0;
  return {faces,hit,critical,dice,raw,damage:Math.floor(raw/2)};
}

// The E passage is initially unknown. Do not admit the team from a map pin,
// enemy health or a failed check without a new, perceivable observation.
export function command(observation){
  const {guard,ready,canSee,arrows,hasLight,found}=observation;
  assert.deepEqual(Object.keys(observation).sort(),['arrows','canSee','found','guard','hasLight','ready']);
  assert.ok([ready,canSee,hasLight,found].every(v=>typeof v==='boolean'));
  assert.ok([null,'west','east'].includes(guard)&&Number.isSafeInteger(arrows)&&arrows>=0);
  if(!ready||!hasLight)return 'wait';
  if(guard!==null)return !canSee?'unseen':arrows===0?'spent':'aim';
  return found?'open':'search';
}
