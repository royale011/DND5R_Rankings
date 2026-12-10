// This module accepts plain observations, owned candidates and declared model
// assumptions only. No Actor, Day, monster, execution callback or RNG enters it.
const finite=Number.isFinite, own=(o,k)=>Object.hasOwn(o,k);
const need=(ok,m)=>{if(!ok)throw Error(m);};
export function frozenData(value){
  if(value===null||typeof value==='string'||typeof value==='boolean'||finite(value))return value;
  if(Array.isArray(value))return Object.freeze(value.map(frozenData));
  need(value&&Object.getPrototypeOf(value)===Object.prototype,'damage policy requires plain JSON data');
  return Object.freeze(Object.fromEntries(Object.entries(value).map(([k,v])=>[k,frozenData(v)])));
}
export const DAMAGE_PRIOR=frozenData({id:'neutral-damage-v1',sourceRef:'project:neutral-damage-v1',
  kind:'declared-forecast-assumption',attackHitProbability:.65,saveFailureProbability:.65,
  unknownDamageMultiplier:1,unknownHitPointCap:null,slotPrice:.45,urgentPriceFactor:.25,
  meaning:'Unknown HP is not capped or imputed. Unknown defense uses symmetric 0.65 success/failure forecasts; unknown damage interactions use 1. These are public model assumptions, not monster knowledge or measured scores.'});
export const POWER_WORD_POLICY=frozenData({id:'urgent-single-power-word-v1',sourceRef:'project:urgent-single-power-word-v1',
  unknownHitPoints:null,unknownDeathProbability:null,damageBranchMean:78,
  meaning:'A finite strategy, not an eligibility rule or an optimal policy: only when explicitly urgent with one observed in-range target, prefer an owned Power Word Kill if HP is unknown or known at most 100. No HP or death probability is imputed. Known HP above 100 uses the 78 psychic damage-branch forecast; known active instant-death protection conservatively defers this spell. Psychic immunity does not defeat its non-damage death branch.'});
const allowedInput=['actorId','at','own','targets','candidates','unmodeled','facts','prior','powerWordPolicy','urgent','fallback'];
const types=new Set(['acid','bludgeoning','cold','fire','force','lightning','necrotic','piercing','poison','psychic','radiant','slashing','thunder','mundane','weapon','meteor']);
const abilities=new Set(['str','dex','con','int','wis','cha']),clip=(v,low,high)=>Math.min(high,Math.max(low,v));
const witnessed=(f,target)=>f.subject===target.handle&&typeof f.id==='string'&&f.provenance?.sourceId&&
  f.observedBy?.includes(target.observer)&&typeof f.value?.sourceRef==='string'&&f.value.sourceRef;
function statistic(target,field,facts){
  const rows=facts.filter(f=>witnessed(f,target)&&f.predicate==='damage-statistic'&&f.value.field===field&&finite(f.value.value)&&
    (field!=='hitPoints'||f.value.value>=0));
  return rows.length?rows.at(-1).value.value:null;
}
function multiplier(target,type,facts,prior){
  if(type==='meteor')return (multiplier(target,'fire',facts,prior)+multiplier(target,'bludgeoning',facts,prior))/2;
  const known=facts.filter(f=>witnessed(f,target)&&f.predicate==='damage-multiplier'&&
    f.value?.type===type&&[0,.5,1,2].includes(f.value.factor)&&typeof f.value.sourceRef==='string'&&f.value.sourceRef&&
    typeof f.id==='string'&&f.provenance?.sourceId&&f.observedBy?.includes(target.observer));
  return known.length?known.at(-1).value.factor:prior.unknownDamageMultiplier;
}
function deathProtection(target,facts){
  const known=facts.filter(f=>witnessed(f,target)&&f.predicate==='death-protection'&&
    f.value.kind==='instant-death'&&typeof f.value.active==='boolean');
  return known.length?known.at(-1).value.active:null;
}
export function selectDamage(input){
  const d=frozenData(input);
  need(Object.keys(d).every(k=>allowedInput.includes(k))&&allowedInput.every(k=>own(d,k)),'unknown or missing damage-policy input');
  need(Object.keys(d.prior).length===Object.keys(DAMAGE_PRIOR).length&&Object.entries(DAMAGE_PRIOR).every(([k,v])=>d.prior[k]===v),'unreviewed private defense prior');
  need(d.powerWordPolicy&&Object.keys(d.powerWordPolicy).length===Object.keys(POWER_WORD_POLICY).length&&
    Object.entries(POWER_WORD_POLICY).every(([k,v])=>d.powerWordPolicy[k]===v),'unreviewed Power Word Kill strategy');
  need(typeof d.actorId==='string'&&finite(d.at)&&typeof d.urgent==='boolean'&&finite(d.fallback)&&d.fallback>=0,'invalid own policy state');
  need(Object.keys(d.own).every(k=>['level','slots','prepared','sourceRef','spellAttack','saveDC'].includes(k))&&Number.isInteger(d.own.level)&&
    Array.isArray(d.own.slots)&&d.own.slots.every(n=>Number.isInteger(n)&&n>=0)&&Array.isArray(d.own.prepared)&&
    typeof d.own.sourceRef==='string'&&finite(d.own.spellAttack)&&finite(d.own.saveDC),'private or incomplete own policy state');
  for(const t of d.targets)need(Object.keys(t).every(k=>['handle','distanceFt','observer','sourceRef','observedAt'].includes(k))&&
    typeof t.handle==='string'&&finite(t.distanceFt)&&t.distanceFt>=0&&t.observer===d.actorId&&typeof t.sourceRef==='string','unbound public target');
  need(Array.isArray(d.unmodeled)&&d.unmodeled.every(c=>Object.keys(c).every(k=>['spell','grantId','route','rank','sourceRef','status'].includes(k))&&c.status==='effect-unbound'), 'invalid unmodeled owned candidate');
  let best=null,value=d.fallback*1.04,priority=0;const forecasts=[];
  for(const c of d.candidates){
    need(Object.keys(c).every(k=>['id','spell','grantId','route','rank','sourceRef','rangeFt','dice','faces','flat','test','saveAbility','damageType','half','cap','effect'].includes(k)), 'private candidate field');
    need(c.id&&c.sourceRef&&c.grantId&&Number.isInteger(c.rank)&&c.rank>=0&&finite(c.rangeFt)&&c.rangeFt>=0&&
      finite(c.dice)&&c.dice>=0&&finite(c.faces)&&c.faces>0&&finite(c.flat)&&Number.isInteger(c.cap)&&c.cap>0&&
      ['auto','attack','save'].includes(c.test)&&(c.test==='save'?abilities.has(c.saveAbility):c.saveAbility===null)&&types.has(c.damageType),'unreviewed owned damage candidate');
    const targets=d.targets.filter(t=>t.distanceFt<=c.rangeFt).slice(0,c.cap);
    if(!targets.length)continue;
    const price=['cantrip','mastery','free'].includes(c.route)?0:c.rank*d.prior.slotPrice*(d.urgent?d.prior.urgentPriceFactor:1);
    if(c.effect==='power-word-kill'){
      need(c.spell==='Power Word Kill'&&c.rank===9&&c.rangeFt===60&&c.dice===12&&c.faces===12&&c.flat===0&&c.cap===1&&
        c.test==='auto'&&c.damageType==='psychic'&&!c.half,'unreviewed Power Word Kill candidate');
      const t=targets[0],hp=statistic(t,'hitPoints',d.facts),protection=deathProtection(t,d.facts);
      const eligible=d.urgent&&d.targets.length===1&&hp!==0&&protection!==true;
      const knownDeath=hp!==null&&hp<=100,preference=eligible&&(hp===null||knownDeath)?1:0;
      // A death forecast is never converted into a damage measurement. The
      // unknown case reports ONLY the damage branch, without claiming which
      // branch will actually happen or importing a monster-specific prior.
      const expected=knownDeath?0:POWER_WORD_POLICY.damageBranchMean*multiplier(t,'psychic',d.facts,d.prior);
      const row={candidateId:c.id,targetHandles:[t.handle],expectedDamage:expected,resourcePrice:price,utility:expected-price,
        outcome:knownDeath?'instant-death-if-current-and-unprotected':hp===null?'unknown-threshold; damage-branch-only':'psychic-damage-if-current',
        strategy:POWER_WORD_POLICY.id,strategyPreference:preference,policyEligible:eligible,knownHitPoints:hp,knownDeathProtection:protection};
      forecasts.push(row);
      if(eligible&&(preference>priority||preference===priority&&row.utility>value)){best=row;value=row.utility;priority=preference;}
      continue;
    }
    need(c.effect==='typed-damage','unreviewed damage effect kind');
    const raw=c.test==='auto'?c.dice*((c.faces+1)/2+c.flat):c.dice*(c.faces+1)/2+c.flat;
    const expected=targets.reduce((sum,t)=>{
      const ac=statistic(t,'armorClass',d.facts),save=statistic(t,'save:'+c.saveAbility,d.facts),hp=statistic(t,'hitPoints',d.facts);
      const hit=ac===null?d.prior.attackHitProbability:clip((21+d.own.spellAttack-ac)/20,.05,.95);
      const failed=save===null?d.prior.saveFailureProbability:clip((d.own.saveDC-1-save)/20,0,1);
      const chance=c.test==='auto'?1:c.test==='attack'?hit:failed+(c.half?.5:0)*(1-failed);
      const value=raw*chance*multiplier(t,c.damageType,d.facts,d.prior);
      return sum+(hp===null?value:Math.min(hp,value));
    },0);
    const utility=expected-price;
    const row={candidateId:c.id,targetHandles:targets.map(t=>t.handle),expectedDamage:expected,resourcePrice:price,utility};
    forecasts.push(row);
    if(priority===0&&utility>value){best=row;value=utility;}
  }
  return frozenData({kind:'forecast-only',policyId:DAMAGE_PRIOR.id,selected:best,forecasts,
    fallbackForecast:d.fallback,unmodeledCandidates:d.unmodeled,actualDamage:null,measurement:false});
}
