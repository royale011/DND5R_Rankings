// One disease lifetime on the actual bodies. HP/Exhaustion remain on those
// bodies; this module stores infection provenance/timers, not shadow health.
const need=(x,m)=>{if(!x)throw Error(m);},copy=x=>structuredClone(x);
const DAY=86400;
export function bindSaprophyticPlague({subjects,clock,dice,body,creature,save,queue,permit,exhaust,record,sourceRef}){
  need(Array.isArray(subjects)&&new Set(subjects).size===subjects.length,'unique actual disease subjects required');
  const states=new Map(subjects.map(id=>[id,{infection:null,immuneUntil:0}])),history=[],seen=new Set();let serial=0;
  const state=id=>{need(body(id)&&creature(id)&&states.has(id),'unbound actual disease subject');return states.get(id);};
  const event=(kind,details)=>{const e={at:clock(),kind,...copy(details),sourceRef};history.push(e);record(e);return e;};
  function once(ctx,key){need(permit(ctx)&&ctx.now===clock(),'not an actual source disease event');
    const k=ctx.actionId+':'+key;need(!seen.has(k),'disease event replay');seen.add(k);}
  function infect(ctx,id,origin){
    const s=state(id);if(s.infection)return false;
    const rolled=dice.die(4),token='infection-'+(++serial),first=clock()+rolled*3600;
    s.infection={token,exposedAt:clock(),firstSymptomsAt:first,agencyAt:clock()+DAY,origin,
      symptomatic:false,compelled:false,sourceRef};
    queue({at:first,kind:'disease-symptoms',subject:id,token});
    queue({at:clock()+DAY,kind:'disease-agency',subject:id,token});
    event('infected',{subject:id,token,origin,incubationFace:rolled,firstSymptomsAt:first});return true;
  }
  function test(ctx,id,origin){
    const a=body(id),c=creature(id),s=state(id);
    if(a.dead)return {status:'dead'};
    if(!['Beast','Humanoid'].includes(c.type))return {status:'ineligible-type'};
    need(typeof c.diseaseImmune==='boolean','execution gap: disease immunity state is unbound');
    if(c.diseaseImmune||clock()<s.immuneUntil){event('exposure-immune',{subject:id,origin});return {status:'immune'};}
    const roll=save(id,20,'Constitution',ctx);
    if(roll.success){s.immuneUntil=clock()+DAY;event('exposure-save',{subject:id,origin,roll,immuneUntil:s.immuneUntil});return {status:'saved',roll};}
    event('exposure-save',{subject:id,origin,roll,immuneUntil:s.immuneUntil});
    return {status:infect(ctx,id,origin)?'infected':'already-infected',roll};
  }
  return Object.freeze({
    history:()=>copy(history),
    actual(id){return copy(state(id));},
    contagious(id){return !body(id).dead&&!!state(id).infection;},
    initial(ctx,id){once(ctx,'initial:'+id);return infect(ctx,id,'P2:explicit initial infected patient; no earlier failed save claimed');},
    expose(ctx,id,origin){once(ctx,'exposure:'+id+':'+origin);return test(ctx,id,origin);},
    tick(ctx,kind,id,token){
      once(ctx,kind+':'+id);const s=state(id),i=s.infection,a=body(id);
      if(!i||i.token!==token||a.dead)return {changed:false};
      if(kind==='disease-agency'){
        need(clock()===i.agencyAt,'wrong source agency time');i.compelled=true;
        event('disease-agency',{subject:id,token,behaviour:'barely aware; seeks groups of uninfected creatures; humanoids repeat Xanthoria',
          creatureTypeUnchanged:true,incapacitatedNotGranted:true});
        return {changed:true,agency:true};
      }
      need(kind==='disease-symptoms'&&clock()>=i.firstSymptomsAt&&
        (clock()-i.firstSymptomsAt)%DAY===0,'wrong source disease progression time');
      i.symptomatic=true;const before=a.exhaust;exhaust(ctx,id,1,'saprophytic-plague');
      event('disease-exhaustion',{subject:id,token,before,after:a.exhaust,dead:a.dead});
      if(a.dead){i.endedByDeath=true;event('plague-death',{subject:id,token,corpse:'lifeless-magenta-ooze'});}
      else queue({at:clock()+DAY,kind:'disease-symptoms',subject:id,token});
      return {changed:true,dead:a.dead};
    },
    cure(ctx,id,method){
      once(ctx,'cure:'+id);need(['Lesser Restoration','Heal','Elixir of Health'].includes(method),'unbound disease treatment');
      const a=body(id),s=state(id);if(a.dead)return {cured:false,reason:'dead'};
      const old=s.infection;s.infection=null;
      event('individual-cure',{subject:id,method,cured:!!old,token:old?.token??null,actionId:ctx.actionId,
        hpUnchanged:a.hp,existingExhaustionUnchanged:a.exhaust,immunityNotGranted:true,regionalSourceUnaffected:true});
      return {cured:!!old};
    },
    publicSymptoms(id){const i=state(id).infection;return i?.symptomatic?
      {symptoms:['aches','nausea','slurred-speech','drooling'],behaviour:i.compelled?'compelled-toward-people':'normal'}:
      {symptoms:[],behaviour:'normal'};}
  });
}
