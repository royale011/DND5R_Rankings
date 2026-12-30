// Active 3D only. Other native editions still pin the original twenty-card
// file byte for byte. Do not re-issue those unrelated editions on a 3D change.
import {cardContract as original} from './card_contracts.mjs';

const prior=original('3D');
if(prior.criteriaRevision.id!=='3D-member-danger-entry-v1'||prior.parts[0].id!=='opener')
  throw Error('unreviewed 3D base');
const freeze=value=>{
  if(value && typeof value==='object' && !Object.isFrozen(value)){
    for(const v of Object.values(value))freeze(v);
    Object.freeze(value);
  }
  return value;
};
// Simulation time uses integer seconds. A round started in the last legal
// slot can finish exactly at +36. The exclusive end of that second is +37.
export const windowSeconds=36;
const current=freeze({...prior,
  counterconditions:'Only a real opening to the requested destination in the window counts. Protection alone never opens it.',
  parts:[{...prior.parts[0],test:['ever',['all',['read','rift','passage','opened'],
    ['from','ritual-origin'],['before','opening-cutoff']]]},...prior.parts.slice(1)],
  criteriaRevision:{...prior.criteriaRevision,id:'3D-open-in-window-v2',confirmedOn:'2026-12-13',
    supersedes:prior.criteriaRevision.id,
    opener:'Complete the opening within the active window. Record protection, interruptions, injury and time separately.',
    preservedTiming:'A three-round rite in this setup. Final closure in a later real round than the last return.',
    source:'strength/adventure/breach.md'}
});
export function cardContract(id,level){
  return id==='3D'?current:original(id,level);
}
