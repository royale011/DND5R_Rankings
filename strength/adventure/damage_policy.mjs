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
const allowedInput=['actorId','at','own','targets','candidates','unmodeled','facts','prior','urgent','fallback'];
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
export function selectDamage(input){
  const d=frozenData(input);
  need(Object.keys(d).every(k=>allowedInput.includes(k))&&allowedInput.every(k=>own(d,k)),'unknown or missing damage-policy input');
  need(Object.keys(d.prior).length===Object.keys(DAMAGE_PRIOR).length&&Object.entries(DAMAGE_PRIOR).every(([k,v])=>d.prior[k]===v),'unreviewed private defense prior');
  need(typeof d.actorId==='string'&&finite(d.at)&&typeof d.urgent==='boolean'&&finite(d.fallback)&&d.fallback>=0,'invalid own policy state');
  need(Object.keys(d.own).every(k=>['level','slots','prepared','sourceRef','spellAttack','saveDC'].includes(k))&&Number.isInteger(d.own.level)&&
    Array.isArray(d.own.slots)&&d.own.slots.every(n=>Number.isInteger(n)&&n>=0)&&Array.isArray(d.own.prepared)&&
    typeof d.own.sourceRef==='string'&&finite(d.own.spellAttack)&&finite(d.own.saveDC),'private or incomplete own policy state');
  for(const t of d.targets)need(Object.keys(t).every(k=>['handle','distanceFt','observer','sourceRef','observedAt'].includes(k))&&
    typeof t.handle==='string'&&finite(t.distanceFt)&&t.distanceFt>=0&&t.observer===d.actorId&&typeof t.sourceRef==='string','unbound public target');
  need(Array.isArray(d.unmodeled)&&d.unmodeled.every(c=>Object.keys(c).every(k=>['spell','grantId','route','rank','sourceRef','status'].includes(k))&&c.status==='effect-unbound'), 'invalid unmodeled owned candidate');
  let best=null,value=d.fallback*1.04;const forecasts=[];
  for(const c of d.candidates){
    need(Object.keys(c).every(k=>['id','spell','grantId','route','rank','sourceRef','rangeFt','dice','faces','flat','test','saveAbility','damageType','half','cap'].includes(k)), 'private candidate field');
    need(c.id&&c.sourceRef&&c.grantId&&Number.isInteger(c.rank)&&c.rank>=0&&finite(c.rangeFt)&&c.rangeFt>=0&&
      finite(c.dice)&&c.dice>=0&&finite(c.faces)&&c.faces>0&&finite(c.flat)&&Number.isInteger(c.cap)&&c.cap>0&&
      ['auto','attack','save'].includes(c.test)&&(c.test==='save'?abilities.has(c.saveAbility):c.saveAbility===null)&&types.has(c.damageType),'unreviewed owned damage candidate');
    const targets=d.targets.filter(t=>t.distanceFt<=c.rangeFt).slice(0,c.cap);
    if(!targets.length)continue;
    const raw=c.test==='auto'?c.dice*((c.faces+1)/2+c.flat):c.dice*(c.faces+1)/2+c.flat;
    const expected=targets.reduce((sum,t)=>{
      const ac=statistic(t,'armorClass',d.facts),save=statistic(t,'save:'+c.saveAbility,d.facts),hp=statistic(t,'hitPoints',d.facts);
      const hit=ac===null?d.prior.attackHitProbability:clip((21+d.own.spellAttack-ac)/20,.05,.95);
      const failed=save===null?d.prior.saveFailureProbability:clip((d.own.saveDC-1-save)/20,0,1);
      const chance=c.test==='auto'?1:c.test==='attack'?hit:failed+(c.half?.5:0)*(1-failed);
      const value=raw*chance*multiplier(t,c.damageType,d.facts,d.prior);
      return sum+(hp===null?value:Math.min(hp,value));
    },0);
    const price=['cantrip','mastery','free'].includes(c.route)?0:c.rank*d.prior.slotPrice*(d.urgent?d.prior.urgentPriceFactor:1),utility=expected-price;
    const row={candidateId:c.id,targetHandles:targets.map(t=>t.handle),expectedDamage:expected,resourcePrice:price,utility};
    forecasts.push(row);
    if(utility>value){best=row;value=utility;}
  }
  return frozenData({kind:'forecast-only',policyId:DAMAGE_PRIOR.id,selected:best,forecasts,
    fallbackForecast:d.fallback,unmodeledCandidates:d.unmodeled,actualDamage:null,measurement:false});
}
