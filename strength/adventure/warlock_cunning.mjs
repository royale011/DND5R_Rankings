// Actual one-minute non-spell work on the original Warlock. A missing initial
// history is unknown, never an unused feature. Only the Party's real rest
// consumer can clear the usage record. Interrupted usage remains unresolved.
import {Actor} from './native.mjs';
import {check,digest} from './live_actor.mjs';
const frozen=x=>Object.freeze(structuredClone(x));
const whole=x=>Number.isSafeInteger(x)&&x>=0;
const nonempty=x=>typeof x==='string'&&x.trim().length>0;

export function bindWarlockCunning({sel,actor,baseIO,history,clock,restState,consumeRecovery,gaps}) {
  const rule=sel.warlockCunning;
  if(!rule){check(history===undefined,'Magical Cunning history supplied without owned feature');return null;}
  const id=actor.p.adventureActorId;
  check(actor instanceof Actor&&actor.p.cls==='Warlock'&&actor.p.level===rule.level&&
    rule.level>=2&&rule.level<=20&&rule.sourceId===sel.sourceId&&rule.durationSeconds===60&&
    rule.recoveryMaximum===(rule.level===20?rule.maximumSlots:Math.ceil(rule.maximumSlots/2)),
    'unbound source Magical Cunning Actor');
  check(history===undefined||history&&Object.getPrototypeOf(history)===Object.prototype&&
    Object.keys(history).length===2&&typeof history.usedSinceLastLongRest==='boolean'&&nonempty(history.sourceRef),
    'initial Magical Cunning history needs explicit use and provenance');
  const initialHistory=history===undefined?null:frozen(history);
  let usage=initialHistory===null?'unknown':initialHistory.usedSinceLastLongRest?'used':'ready';
  let epoch=0,pending=null;
  const records=[];
  const ruleRef=rule.featureRef.sourceId;
  let unresolvedGap=null;
  const problem=reason=>{unresolvedGap=JSON.stringify({actorId:id,profileRef:sel.sourceId,resource:'Magical Cunning',sourceId:ruleRef,reason});gaps.add(unresolvedGap);};
  function pool() {
    check(actor.p.cls==='Warlock'&&actor.p.level===rule.level&&actor.slots.length===5&&actor.p.slots.length===5,
      'execution gap: changed Magical Cunning class or slot shape');
    for(let i=0;i<5;i++)check(whole(actor.slots[i])&&actor.p.slots[i]===(i+1===rule.pactRank?rule.maximumSlots:0)&&
      actor.slots[i]<=actor.p.slots[i], 'execution gap: unbound Pact Magic slot pool');
    return actor.slots[rule.pactRank-1];
  }
  function view() {
    const slots=pool(),rest=restState(),contextGaps=[];
    if(usage==='unknown')contextGaps.push('Initial use since the last Long Rest has not been established.');
    if(usage==='interrupted-unresolved')contextGaps.push('Interrupted rite use has no bound interpretation; actual elapsed time and resources are retained.');
    if(rest.active)contextGaps.push('Rite/rest activity compatibility is unbound; this is not a general RAW prohibition.');
    if(actor.dead||actor.hp<=0||actor.incapacitated||actor.special?.incapacitated)
      contextGaps.push('Current consciousness/incapacitation context is not bound for this non-action rite.');
    if(!whole(actor.exhaust)||actor.exhaust>=6)
      contextGaps.push('Current Exhaustion/life state is unbound; level 6 is death, not an awake recovery opportunity.');
    return frozen({feature:'Magical Cunning',featureRef:rule.featureRef,masterRef:rule.masterRef,
      usage,initialHistory,pending:pending?{actionId:pending.actionId,startedAt:pending.at,due:pending.at+60}:null,
      durationSeconds:60,pactRank:rule.pactRank,maximumSlots:rule.maximumSlots,slots,
      exhaustion:actor.exhaust,lifeRef:rule.lifeRef,
      recoveryMaximum:rule.recoveryMaximum,wouldRecover:Math.min(rule.recoveryMaximum,rule.maximumSlots-slots),
      available:usage==='ready'&&!pending&&!contextGaps.length,contextGaps});
  }
  function snapshot() {
    const base=baseIO.snapshot(),state={...base.state,magicalCunning:view()};
    return {...base,state,version:digest([base.version,epoch,state.magicalCunning])};
  }
  const io={...baseIO,snapshot,
    enumerate(req,s){if(s?.version!==snapshot().version)return [];return baseIO.enumerate(req,baseIO.snapshot());},
    commit(req,t){if(t?.expectedVersion!==snapshot().version)return false;
      return baseIO.commit(req,{...t,expectedVersion:baseIO.snapshot().version});},
    recover(req){if(req.expectedRevision!==snapshot().version)return {ok:false};
      return baseIO.recover({...req,expectedRevision:baseIO.snapshot().version});}
  };
  function ready(actorId){
    check(actorId===id,'foreign Magical Cunning actor');
    const state=view();check(state.available,state.contextGaps.length?'execution gap: '+state.contextGaps.join(' '):'Magical Cunning already used or active');
  }
  function matching(ctx){check(pending&&pending.actionId===ctx.actionId&&ctx.actorId===id&&pending.at===ctx.startedAt,
    'foreign or stale Magical Cunning activity');}
  const adapter={id:'magical-cunning:'+id,sourceRef:ruleRef,edition:rule.edition,testRefs:['tests/adventure_cunning.mjs'],
    propose(o){return o.actorId===id&&view().available?[{}]:[];},
    precheck(o,d){ready(o.actorId);check(Object.keys(d).every(k=>k==='adapterId'),'unknown Magical Cunning declaration');
      return {channel:'exclusive',duration:60,payment:null,onInterrupt:true};},
    begin(ctx){ready(ctx.actorId);return {ok:true,apply:true};},
    resolve(ctx){matching(ctx);check(ctx.now===pending.at+60&&usage==='ready','incomplete or repeated Magical Cunning rite');
      const current=view();check(!current.contextGaps.length,'execution gap: '+current.contextGaps.join(' '));
      const before=pool(),recovered=Math.min(rule.recoveryMaximum,rule.maximumSlots-before);
      return {ok:true,apply:true,payload:{before,recovered,after:before+recovered}};},
    interrupt(ctx){matching(ctx);return {ok:true,apply:true};},
    apply(ctx,d){
      if(ctx.phase==='begin'){
        ready(ctx.actorId);pending={actionId:ctx.actionId,at:ctx.now};epoch++;
        records.push(frozen({kind:'rite-start',actorId:id,at:ctx.now,actionId:ctx.actionId,sourceRef:rule.featureRef}));return;
      }
      matching(ctx);
      if(ctx.phase==='interrupt'){
        usage='interrupted-unresolved';
        records.push(frozen({kind:'rite-interrupted',actorId:id,at:ctx.now,elapsed:ctx.now-pending.at,
          actionId:ctx.actionId,reason:ctx.reason,slots:pool(),usage}));
        pending=null;epoch++;problem('Interrupted non-spell rite: use cost/restart remains unresolved; no completed recovery, refund or consumed-use claim.');return;
      }
      check(ctx.phase==='resolve'&&ctx.now===pending.at+60&&d.payload?.before===pool()&&
        d.payload.after===d.payload.before+d.payload.recovered&&d.payload.recovered===Math.min(rule.recoveryMaximum,rule.maximumSlots-pool()),
        'stale Magical Cunning completion');
      actor.slots[rule.pactRank-1]=d.payload.after;usage='used';pending=null;epoch++;
      records.push(frozen({kind:'rite-completed',actorId:id,at:ctx.now,actionId:ctx.actionId,
        sourceRef:rule.featureRef,masterRef:rule.masterRef,...d.payload,slotTurn:!!actor.slotTurn}));
    }
  };
  function afterRecovery(event){
    if(event.kind!=='long-rest')return;
    check(event.actorId===id&&event.at===clock()&&event.completed===true&&!pending,'foreign or overlapping Magical Cunning recovery');
    consumeRecovery(event);usage='ready';epoch++;
    if(unresolvedGap){gaps.delete(unresolvedGap);unresolvedGap=null;} // historical interruption stays in records
    records.push(frozen({kind:'rite-use-recovered',actorId:id,at:clock(),eventId:event.id,sourceRef:event.sourceRef}));
  }
  return {io,afterRecovery,busy:()=>pending!==null,
    public:Object.freeze({view,adapters:Object.freeze([adapter]),audit:()=>frozen(records)})};
}
