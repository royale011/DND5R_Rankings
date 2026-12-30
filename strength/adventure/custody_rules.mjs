// H2/H3 sensitivity only. Shared command training is never inferred from
// allegiance, having a prisoner elsewhere, or being able to unchain a wolf.
import assert from 'node:assert/strict';

const choices = {
  quiet:   {snap:false},
  loose:   {snap:true},
  attempt: {snap:true, cost:true, dice:1},
  trust:   {snap:true, cost:true, dice:2},
  willing: {snap:true, cost:true, dice:0},
  signal:  {snap:true, cue:true},
  delayed: {snap:true, cue:true, wait:true},
};
export function policy(name){
  assert.ok(Object.hasOwn(choices,name));
  return {...choices[name]};
}

// These decisions intentionally cannot inspect the patient's HP, stabilization,
// death saves, initiative, current turn index, team, or future opponent choices.
export function observable(from, threats, distance, sight, range=30){
  const seen=p=>distance(from,p)<=60 && sight(from,p);
  return threats.filter(w=>distance(from,w.point)<=range && seen(w.point)
    && w.near.some(t=>seen(t.point)));
}

export function influence(rule,faces){
  assert.ok(rule.cost && rule.dice===faces.length);
  assert.ok(faces.every(d=>Number.isInteger(d)&&d>=1&&d<=20));
  // 2014 Goblin / Goblin Boss, Wisdom 8, no handling proficiency.
  return !faces.length || Math.max(...faces)-1>=15;
}

export function bite(faces,armor,rolls){
  assert.ok(faces.length===2 && faces.every(d=>Number.isInteger(d)&&d>=1&&d<=20));
  const d=Math.max(...faces);
  const hit=d===20 || d!==1 && d+4>=armor;
  assert.ok(rolls.length===4&&rolls.every(d=>Number.isInteger(d)&&d>=1&&d<=4));
  // Unconscious within 5 feet. Critical on a hit, not an automatic hit.
  return {hit,amount:hit?rolls.reduce((n,v)=>n+v,2):0};
}
