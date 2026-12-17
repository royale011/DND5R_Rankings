// What a bystander can decide at the interruption window. No spell, target,
// initiative index, remaining PC slots, private DC, draw or forecast in this API.
import assert from 'node:assert/strict';

export const styles = ['guard', 'first', 'triage', 'name', 'target'];
export const announcements = ['quiet', 'name', 'target'];
const exact = (object,keys) => assert.deepEqual(Object.keys(object).sort(),keys.slice().sort());
const bool = (...bits) => bits.forEach(b=>assert.equal(typeof b,'boolean'));

// The casting authority supplies actual components *after* all removals.
// Range/cover and an actual trigger are adjudicated separately from knowledge.
export function canInterrupt(input) {
  const {casting,seen,path,feet,v,s,m,able,hand,reaction,slot}=input;
  bool(casting,seen,path,v,s,m,able,hand,reaction,slot);
  assert.ok(Number.isFinite(feet)&&feet>=0);
  return casting && seen && path && feet<=60 && (v||s||m) && able && hand && reaction && slot;
}

// Two distinct checks, both limited to the name. The referee supplies
// already rolled legal dice. Intelligence modifiers may include proficiency.
export function identify({mode,stage,observed,ongoing,instantaneous,hasAction,hasReaction,rank,sameClass,modifier,faces}) {
  assert.ok(['core','xge'].includes(mode) && ['casting','effect'].includes(stage));
  bool(observed,ongoing,instantaneous,hasAction,hasReaction,sameClass);
  assert.ok(Number.isInteger(modifier)&&Number.isInteger(rank)&&rank>=0&&rank<=9);
  const mid=stage==='casting', core=mode==='core';
  const allowed=observed && (mid?hasReaction:hasAction) && (!core || (!mid&&ongoing&&!instantaneous));
  const dice=allowed?(sameClass&&!core?2:1):0;
  assert.ok(Array.isArray(faces)&&faces.length===dice&&faces.every(x=>Number.isInteger(x)&&x>=1&&x<=20));
  return Object.freeze({paid:allowed?(mid?'reaction':'action'):null,remainingReaction:hasReaction&&!(mid&&allowed),
    nameKnown:allowed&&Math.max(...faces)+modifier>=(core?15:15+rank),targetKnown:false});
}

// Only two controls receive an explicit table announcement. The named
// observer is not also entitled to target information, or vice versa.
export function impression({guarding,afterStrike,witnessedCasualty,anotherThreat}, disclosure='quiet', stated=null) {
  bool(guarding,afterStrike,witnessedCasualty,anotherThreat);
  assert.ok(announcements.includes(disclosure));
  if(disclosure==='quiet')assert.equal(stated,null);
  if(disclosure==='name')assert.ok(typeof stated==='string'&&stated.length);
  if(disclosure==='target')bool(stated);
  return Object.freeze({guarding,afterStrike,witnessedCasualty,anotherThreat,disclosure,stated});
}

export function decide(style,view) {
  assert.ok(styles.includes(style)&&Object.isFrozen(view));
  exact(view,['guarding','afterStrike','witnessedCasualty','anotherThreat','disclosure','stated']);
  const {guarding,afterStrike,witnessedCasualty,anotherThreat,disclosure,stated}=view;
  bool(guarding,afterStrike,witnessedCasualty,anotherThreat);
  assert.equal(disclosure,['name','target'].includes(style)?style:'quiet');
  if(disclosure==='quiet')assert.equal(stated,null);
  else if(disclosure==='name')assert.equal(typeof stated,'string');
  else bool(stated);
  if(!guarding||style==='first')return 'counter';
  if(afterStrike)return 'keep';
  if(style==='triage'&&witnessedCasualty&&anotherThreat)return 'keep';
  if(disclosure==='name'&&stated!=='Dispel Magic')return 'keep';
  if(disclosure==='target'&&!stated)return 'keep';
  return 'counter';
}
