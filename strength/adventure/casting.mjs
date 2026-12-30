// Effective casting requirements. Call only with an authority-side payment
// quote's source-qualified grant, never with fields from a player declaration.
const clone=structuredClone;
const source=(r,name)=>typeof name==='string'&&name.length>0&&r&&r.name===name&&typeof r.path==='string'&&typeof r.pointer==='string'&&
  typeof r.sourceId==='string'&&/^[a-f0-9]{64}$/.test(r.sha256);
function requireThat(ok,message){if(!ok)throw new Error(message);}

export function effectiveCast(descriptor,route,grant=null){
  requireThat(descriptor.rules,'not a spell descriptor');
  const result={timing:clone(descriptor.timing),components:clone(descriptor.components),castingSourceRefs:[],recoveryRule:null};
  if(['slot','ritual','arcanum'].includes(route)&&grant===null)return result;
  requireThat(grant&&grant.route===route&&grant.authorized===true,'casting route lacks a matching authority grant');
  if(['intervention','grand'].includes(route)){
    requireThat(grant.clericLevel>=(route==='grand'?20:10)&&source(grant.intervention,'Divine Intervention'),
      'Divine Intervention requires its actual class level and source');
    result.castingSourceRefs.push(grant.intervention);
  }
  const instantAction=()=>{result.timing={kind:'spell',base:{unit:'action',number:1},extraSeconds:0,
    minimumSeconds:0,requiresCastingConcentration:false,action:'Magic'};};
  if(route==='intervention'){
    requireThat(descriptor.rules.level<=5&&grant.isClericSpell===true&&descriptor.rules.baseTime.unit!=='reaction',
      'not an eligible Divine Intervention spell');
    instantAction();result.components.materials=[];
    result.recoveryRule={resource:'Divine Intervention',unit:'completed-long-rests',count:1};
  }else if(['wish','wishArcanum','grand'].includes(route)){
    requireThat(descriptor.rules.level<=8&&source(grant.wish,'Wish'),'not a source-qualified Wish duplication');
    result.castingSourceRefs.push(grant.wish);
    if(route==='grand'){
      requireThat(source(grant.greater,'Greater Divine Intervention'),'missing Greater Divine Intervention source');
      result.castingSourceRefs.push(grant.greater);
      result.recoveryRule={resource:'Divine Intervention',unit:'completed-long-rests',dice:{number:2,faces:4}};
    }
    instantAction();result.components={verbal:true,somatic:false,materials:[]};
  }else{
    // A feat, item or publication can have different casting requirements.
    // An unimplemented override is a gap, never a blanket material exemption.
    requireThat(grant.requirements==='as-written'&&source(grant.source,grant.source?.name),
      'source-specific casting requirements need an implemented adapter');
    result.castingSourceRefs.push(grant.source);
  }
  return result;
}

/** Source-owned persistent cooldown, updated by real recovery receipts. The
 * caller supplies an already-rolled count AFTER payment; no RNG in quotes.
 * An ordinary Actor reconstruction or a duplicate receipt cannot reset it. */
export class RestCooldowns{
  #remaining=new Map();#seen=new Set();#accept;
  constructor({acceptLongRest}){
    requireThat(typeof acceptLongRest==='function','cooldowns require the real recovery authority');
    this.#accept=acceptLongRest;
  }
  start(actor,resource,count,eventId){
    requireThat(typeof actor==='string'&&typeof resource==='string'&&typeof eventId==='string'&&
      Number.isSafeInteger(count)&&count>0,'invalid paid cooldown');
    const key=JSON.stringify([actor,resource]);
    requireThat(!this.#seen.has('cast:'+eventId)&&!(this.#remaining.get(key)>0),'cooldown already active or paid event replayed');
    this.#seen.add('cast:'+eventId);this.#remaining.set(key,count);
  }
  completeLongRest(event){
    requireThat(event?.completed===true&&event.kind==='long-rest'&&typeof event.actorId==='string'&&
      typeof event.id==='string'&&event.recoveryEvidence!==undefined,'requires a real recovery completion');
    const key=JSON.stringify([event.actorId,event.id]);if(this.#seen.has(key))return false;
    requireThat(this.#accept(event)===true,'foreign or unverified recovery event');
    this.#seen.add(key);
    for(const [id,n] of this.#remaining)if(JSON.parse(id)[0]===event.actorId)this.#remaining.set(id,Math.max(0,n-1));
    return true;
  }
  remaining(actor,resource){return this.#remaining.get(JSON.stringify([actor,resource]))??0;}
}
