// XPHB rest periods. Recovery remains with the real Actor/source-specific IO.
const HOUR=3600;
const REF={long:'r1/variantrule/XPHB/Long%20Rest',short:'r1/variantrule/XPHB/Short%20Rest'};
const integer=x=>Number.isSafeInteger(x)&&x>=0;
function check(ok,message){if(!ok)throw new Error(message);}
function frozen(x){return Object.freeze(structuredClone(x));}

export class RestAuthority {
  #clock;#health;#recover;#revision;#lastTime=0;#actors=new Map();#pending=new WeakMap();#completed=new WeakSet();#consumed=new WeakMap();#events=[];#seq=0;
  constructor({clock,health,recover,revision,actors,consumers=['preparation','recovery-observers','information']}){
    for(const f of [clock,health,recover,revision])check(typeof f==='function','rest authority requires real clock, health, revision and recovery IO');
    this.#clock=clock;this.#health=health;this.#recover=recover;this.#revision=revision;
    this.consumers=Object.freeze([...consumers]);
    check(new Set(consumers).size===consumers.length&&consumers.every(x=>typeof x==='string'&&x),'invalid rest consumers');
    for(const a of actors){
      check(typeof a.id==='string'&&a.id&&!this.#actors.has(a.id),'duplicate/invalid rest actor');
      check(Object.hasOwn(a,'lastLongRestFinished')&&(a.lastLongRestFinished===null||Number.isSafeInteger(a.lastLongRestFinished)),'initial rest history must be explicit');
      check(a.lastLongRestFinished===null||a.lastLongRestFinished<=this.now(),'rest history lies in the future');
      this.#actors.set(a.id,{lastLongRestFinished:a.lastLongRestFinished,active:null,paused:null});
    }
  }
  now(){const n=this.#clock();check(integer(n)&&n>=this.#lastTime,'rest clock must be monotone nonnegative whole seconds');this.#lastTime=n;return n;}
  #actor(id){const a=this.#actors.get(id);check(a,'unknown rest actor');return a;}
  #alive(id){const h=this.#health(id);check(h&&Number.isFinite(h.hp)&&typeof h.dead==='boolean','missing actual health state');return !h.dead;}
  #startable(id){check(this.#alive(id)&&this.#health(id).hp>=1,'a rest must start with at least 1 HP');}
  #emit(type,actorId,detail={}){const e=frozen({id:`rest-event-${++this.#seq}`,type,actorId,at:this.now(),...detail});this.#events.push(e);return e;}
  history(){return Object.freeze([...this.#events]);}
  state(id){return frozen(this.#actor(id));}
  begin(id,kind,{activity=kind==='long'?'sleep':'light'}={}){
    check(kind==='long'||kind==='short','unsupported rest kind');
    const a=this.#actor(id),now=this.now();this.#startable(id);
    check(!a.active,'actor is already resting');
    check(!a.paused,'resume or abandon the interrupted long rest explicitly');
    if(kind==='long'&&a.lastLongRestFinished!==null)check(now>=a.lastLongRestFinished+16*HOUR,'must wait 16 hours before starting another long rest');
    check(['sleep','light','exertion'].includes(activity),'unsupported activity; source-specific exceptions need an adapter');
    a.active={kind,startedAt:now,at:now,activity,rested:0,slept:0,light:0,exertion:0,segmentRested:0,interruptions:0};
    this.#emit('start',id,{kind,sourceRef:REF[kind]});
  }
  // World scheduler must visit an exertion/finished-period boundary before
  // proceeding beyond it. The authority never retroactively grants recovery.
  nextBoundary(id){
    const r=this.#actor(id).active;if(!r)return null;
    if(r.activity==='exertion')return r.at+(r.kind==='short'?0:HOUR-r.exertion);
    if(r.kind==='short')return r.at+Math.max(0,HOUR-r.rested);
    if(r.activity==='light')return r.at+Math.max(0,2*HOUR-r.light);
    return r.at+Math.max(0,8*HOUR+r.interruptions*HOUR-r.rested,6*HOUR-r.slept);
  }
  sync(id){
    const a=this.#actor(id),r=a.active;check(r,'actor is not resting');
    const at=this.now(),dt=at-r.at;check(integer(dt),'rest clock moved backwards');
    if(r.activity==='exertion'){
      check(dt<=(r.kind==='short'?0:HOUR-r.exertion),'scheduler skipped an exertion interruption');
      r.exertion+=dt;r.at=at;
      if(r.kind==='short'||r.exertion===HOUR)return this.#stop(id,'exertion');
    }else{
      check(r.kind!=='long'||r.activity!=='light'||r.light+dt<=2*HOUR,'long-rest light activity exceeded two hours');
      r.rested+=dt;r.segmentRested+=dt;
      if(r.activity==='sleep')r.slept+=dt;else r.light+=dt;
      r.at=at;
    }
    return null;
  }
  activity(id,next){
    check(['sleep','light','exertion'].includes(next),'unsupported restful activity');
    const recovery=this.sync(id),a=this.#actor(id);
    if(!a.active)return recovery;
    a.active.activity=next;
    this.#emit('activity',id,{activity:next});
    if(next==='exertion'&&a.active.kind==='short')return this.#stop(id,'non-restful activity');
    return recovery;
  }
  interrupt(id,{kind,damage=0,spellLevel=null,sourceRef}){
    check(typeof sourceRef==='string'&&sourceRef,'interruption needs its source');
    check(['initiative','damage','spell'].includes(kind),'unsupported interruption event');
    check(Number.isFinite(damage)&&damage>=0,'invalid damage');
    if(kind==='spell')check(Number.isSafeInteger(spellLevel)&&spellLevel>=0&&spellLevel<=9,'spell level is required');
    const a=this.#actor(id);if(!a.active)return null;
    const prior=this.sync(id);if(prior||!a.active)return prior;
    if(kind==='damage'&&damage===0||kind==='spell'&&spellLevel===0)return null;
    return this.#stop(id,kind,sourceRef);
  }
  #stop(id,reason,triggerRef=null){
    const a=this.#actor(id),r=a.active;check(r,'no active period to interrupt');
    a.active=null;
    const event=this.#emit('interrupted',id,{kind:r.kind,reason,triggerRef:triggerRef??REF[r.kind],rested:r.rested,segmentRested:r.segmentRested});
    if(r.kind==='short')return null;
    a.paused={...r,interruptions:r.interruptions+1,at:this.now(),segmentRested:0,exertion:0};
    return r.segmentRested>=HOUR?this.#receipt(id,'short',event,'interrupted-long-rest'):null;
  }
  resume(id,{activity='sleep'}={}){
    const a=this.#actor(id);check(a.paused&&!a.active,'no interrupted long rest to resume');
    this.#startable(id);check(['sleep','light'].includes(activity),'resume in restful activity');
    a.active={...a.paused,at:this.now(),activity};a.paused=null;
    this.#emit('resumed',id,{interruptions:a.active.interruptions,requiredRestSeconds:8*HOUR+a.active.interruptions*HOUR});
  }
  abandon(id){
    const a=this.#actor(id);if(a.active)this.sync(id);
    a.active=null;a.paused=null;this.#emit('abandoned',id);
  }
  finish(id){
    const interruption=this.sync(id);if(interruption)return {status:'interrupted',recovery:interruption};
    const a=this.#actor(id),r=a.active;if(!r)return {status:'interrupted',recovery:null};
    const enough=r.kind==='short'?r.rested>=HOUR:r.rested>=8*HOUR+r.interruptions*HOUR&&r.slept>=6*HOUR&&r.light<=2*HOUR;
    if(!enough)return {status:'unfinished',recovery:null};
    check(this.#alive(id),'dead actor cannot finish recovery');
    const event=this.#emit('period-finished',id,{kind:r.kind,rested:r.rested,slept:r.slept,light:r.light,interruptions:r.interruptions});
    a.active=null;
    if(r.kind==='long')a.lastLongRestFinished=this.now();
    return {status:'finished',recovery:this.#receipt(id,r.kind,event,'physical-period')};
  }
  #receipt(actorId,kind,period,origin){
    const handle=Object.freeze({});
    const expectedRevision=this.#revision(actorId);
    check(typeof expectedRevision==='string'||Number.isSafeInteger(expectedRevision),'missing actor recovery revision');
    this.#pending.set(handle,{actorId,kind,period,origin,at:this.now(),expectedRevision});
    return handle;
  }
  apply(handle){
    const r=this.#pending.get(handle);check(r,'foreign or already attempted recovery receipt');
    this.#pending.delete(handle);
    check(this.now()===r.at&&this.#revision(r.actorId)===r.expectedRevision,'stale recovery must not refill later expenditure');
    if(!this.#alive(r.actorId))return Object.freeze({status:'denied',event:null});
    // The real IO must be atomic on refusal/error. A failed application is not
    // retried, and no preparation/completion event is manufactured.
    const result=this.#recover(frozen({...r,sourceRef:REF[r.kind]}));
    check(result&&typeof result.ok==='boolean','recovery IO must attest to its actual result');
    if(!result.ok)return Object.freeze({status:'denied',event:null});
    check(result.evidence!==undefined,'actual recovery evidence is required');
    const event=frozen({id:r.period.id,actorId:r.actorId,kind:`${r.kind}-rest`,completed:true,at:r.at,
      sourceRef:REF[r.kind],origin:r.origin,recoveryEvidence:result.evidence});
    this.#completed.add(event);this.#consumed.set(event,new Set());
    this.#emit('recovery-applied',r.actorId,{event});
    return Object.freeze({status:'applied',event});
  }
  consume(event,consumer){
    check(this.#completed.has(event)&&this.consumers.includes(consumer),'foreign completion or unknown consumer');
    const used=this.#consumed.get(event);check(!used.has(consumer),'completion already consumed by this observer');
    used.add(consumer);return event;
  }
}
