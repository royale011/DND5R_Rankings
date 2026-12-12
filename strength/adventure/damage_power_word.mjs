// Effect authority only. Private HP, source creature identity and psychic
// defenses are read here AFTER the source IO payment, never by the selector.
import {isDeepStrictEqual as equal} from 'node:util';
const named=x=>typeof x==='string'&&x.length>0;
const gap=(reason,sourceRefs=[])=>({status:'coverage-gap',reason,sourceRefs,actualDamage:null,dead:null});

export function resolvePowerWordKill({rules,target,handle,at,arena,roll,damage}){
  if(!target)return {status:'no-valid-target',actualDamage:0,dead:null,sourceRefs:[rules.spell.sourceId]};
  const printed=rules.targets[target.m?.name];
  if(!printed||!equal(target.m,printed.nativeTemplate))
    return gap('Power Word Kill target source/death mechanics are not reviewed for this exact body',[rules.spell.sourceId]);
  if(printed.status!=='plain-source-target')
    return gap('Power Word Kill has unresolved target mechanics: '+printed.unresolved.join('; '),[rules.spell.sourceId,printed.ref.sourceId]);
  if(typeof arena.powerWordKillState!=='function')
    return gap('Power Word Kill requires actual current effect/interruption state; absence is not no protection',[rules.spell.sourceId,printed.ref.sourceId]);
  let state;
  try{state=arena.powerWordKillState({target,targetHandle:handle,at,sourceRef:printed.ref.sourceId});}
  catch{return gap('Power Word Kill current effect/interruption authority failed after payment',[rules.spell.sourceId,printed.ref.sourceId]);}
  if(!state||state.target!==target||state.targetHandle!==handle||state.at!==at||state.sourceRef!==arena.sourceRef||!named(state.sourceRef)||
    state.creatureSource!==printed.ref.sourceId||state.kind!=='tracked-current-effects'||!Number.isSafeInteger(state.revision)||state.revision<0||
    !Array.isArray(state.activeEffects)||!Array.isArray(state.castingInterruptions)||state.activeEffects.length||state.castingInterruptions.length)
    return gap('Power Word Kill current death protection or casting interruption is unbound',[rules.spell.sourceId,printed.ref.sourceId,rules.refs.deathWard.sourceId]);
  // This certificate is an explicit referee scope, not inferred from absent
  // fields. Contradictory exposed lifecycle/protection state still fails closed.
  if(['deathWard','deathProtection','regeneration','rejuvenation','undying'].some(k=>target[k]||target.m[k]))
    return gap('Power Word Kill effect scope contradicts an outstanding death/protection state',[rules.spell.sourceId,state.sourceRef]);
  const before=target.hp;
  if(target.dead===true||!Number.isFinite(before)||before<=0||before>target.m.hp)
    return gap('Power Word Kill requires a valid non-dead source creature HP state',[printed.ref.sourceId]);
  const refs=[rules.spell.sourceId,rules.refs.dead.sourceId,printed.ref.sourceId,state.sourceRef];
  if(before<=rules.threshold){
    target.hp=0;target.dead=true;
    // The existing ledger measures removed HP. This is not a damage event:
    // no resistance, damage reaction, concentration roll or fake 12d12 occurs.
    if(target.lossLedger)target.lossLedger.self+=before;
    return {status:'instant-death',targetHandle:handle,beforeHP:before,afterHP:0,actualDamage:0,hitPointsRemoved:before,
      dead:true,rolls:[],psychicImmunityUsed:false,permanentDefeat:false,sourceRefs:refs};
  }
  const rolls=roll();
  if(!Array.isArray(rolls)||rolls.length!==12||rolls.some(n=>!Number.isInteger(n)||n<1||n>12))
    throw Error('unbound actual Power Word Kill damage roll');
  const rolled=rolls.reduce((n,v)=>n+v,0),applied=damage(target,rolled);
  if(target.hp===0)target.dead=true;
  return {status:'psychic-damage',targetHandle:handle,beforeHP:before,afterHP:target.hp,rolls,rolled,
    actualDamage:applied,hitPointsRemoved:before-target.hp,dead:target.hp===0,permanentDefeat:false,sourceRefs:refs};
}
