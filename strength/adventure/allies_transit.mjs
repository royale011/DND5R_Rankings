// Authority-only AUD mechanisms. No spell transaction, shadow actor or party inventory.
import {check} from './live_actor.mjs';
import {createInformationResolver} from './information.mjs';
import {bindAutomaticDrops} from './custody_events.mjs';

export const V4='V4', BED='V5e', MOUTH='Mouth of Despair';
export const NOTES='bed-notes',COMPONENTS='bed-components';
export function transfer(ids,from,to,edgeId=null){
  return {kind:'transfer',mode:edgeId?'movement':'teleport',edgeId,from,to,ids,
    capacity:0,loads:ids.map(id=>({id,units:0}))}; // identity accounting, not a weight limit
}
export function ritualBinding({rules,make,pcs,npcs,clock,at,able,host,agreement,readyAt,live}){
  const jobs=new Map(), log=[];
  let phase='idle',since=null;
  const all=[...pcs,...npcs];
  const assembled=()=>all.every(id=>at(id)===V4&&able(id));
  function mark(reason){if(phase!=='gap'){phase='gap';log.push({at:clock(),reason,elapsed:since===null?0:clock()-since,
    gap:'minimum operators, partial passage, resumption and costs unbound'});}}
  const job=make('mage-work','ritual',{
    precheck(o){check(npcs.includes(o.actorId)&&phase==='working'&&!jobs.has(o.actorId)&&assembled(),'operators or participants unavailable');
      return {channel:'exclusive',duration:600,onInterrupt:true,payment:null};},
    begin:()=>({ok:true}),
    interrupt:ctx=>({ok:true,apply:true,payload:{reason:ctx.reason}}),
    resolve(ctx){
      const attended=jobs.get(ctx.actorId)===ctx.actionId&&jobs.size===5&&ctx.now===since+600&&assembled()&&phase==='working';
      if(!attended)return {ok:false,reason:'group changed; exceptional ritual unbound'};
      if(host().assessment().executionFaults.length)return {ok:false,reason:'unresolved execution before delivery'};
      if(ctx.actorId!==npcs.at(-1))return {ok:true};
      const completed=new Set(host().audit().filter(e=>e.type==='completion'&&e.at===ctx.now).map(e=>e.actionId));
      check(npcs.slice(0,-1).every(id=>completed.has(jobs.get(id))),'missing completed operator work');
      return {ok:true,effects:[transfer(pcs,V4,MOUTH)]};
    },apply(ctx,d){if(ctx.phase==='interrupt')mark(d.payload.reason);}
  });
  const request=make('request-ritual','proposal',{
    propose:o=>pcs.includes(o.actorId)&&o.visible.zone===V4&&live&&phase==='idle'?[{}]:[],
    precheck(o){check(live&&pcs.includes(o.actorId)&&at(o.actorId)===V4&&phase==='idle','no current request');
      return {channel:'free',duration:0,payment:null};},begin:()=>({ok:true}),
    resolve(){if(!agreement||clock()<readyAt)return {ok:false,reason:'agreement or research readiness outstanding'};
      return assembled()?{ok:true}:{ok:false,reason:'not all four ready PCs and five able operators present; partial transport unbound'};}
  });
  function beginWork(){
    check(phase==='idle'&&assembled()&&live&&agreement&&clock()>=readyAt,'no actual assembly');
    phase='working';since=clock();
    try{for(const id of npcs){const [ticket]=host().quotes(id,{adapterId:job.id});jobs.set(id,host().start(ticket));}}
    catch(e){mark(e.message);for(const id of jobs.keys())host().interrupt(id,'incomplete assembly',job.sourceRef);throw e;}
  }
  function reconcile(){if(phase!=='working')return;
    if(clock()>=since+600&&pcs.every(id=>at(id)===MOUTH)&&npcs.every(id=>at(id)===V4))phase='arrived';
    else if(!assembled()||clock()>=since+600)mark('roster or activity changed');
  }
  return {adapters:[request,job],beginWork,reconcile,mark,state:()=>({agreement,readyAt,since,phase,jobs:[...jobs],log:structuredClone(log),sourceRef:rules.ritual.ref.sourceId})};
}

// A private permit relates the resolver's observation or speech payment to exactly
// one actual arrival, Study or main-action explanation. Never derived from view().
export function noteInformation({clock,at,able,aware,pcs}){
  let info,permit=null;
  const hear=(id,to)=>able(id)&&aware(to)&&at(id)===at(to);
  function withPermit(p,run){check(!permit,'nested information event');permit=p;try{return run();}finally{permit=null;}}
  const bind=state=>info=createInformationResolver({state,opportunities:[
    {id:'see',method:'observe',label:'Local observation'},{id:'tell',method:'report',label:'Explain the notes',targets:pcs}],adapters:{
    now:clock,quote:({actor})=>({ok:actor===permit?.actorId,token:{id:permit?.actionId??null}}),
    pay:({request,token,reservation})=>({ok:request.actor===permit?.actorId&&token.id===permit.actionId&&reservation.id===token.id,
      costs:[{actionId:permit.actionId,at:clock()}]}),time:(_r,charge)=>({status:charge({id:permit.actionId})?'completed':'denied'}),
    geometry:({actor,op,recipient})=>op==='observe'?{ok:aware(actor)&&actor===permit?.actorId&&!!permit.observations,scope:at(actor),senses:['sight']}:
      {ok:op==='speech'&&hear(actor,recipient),scope:at(actor)},perceive:()=>({observations:permit.observations}),
    communication:({op,actor,recipient})=>({ok:op==='executeSpeech'&&hear(actor,recipient)})
  }});
  function observe(actorId,actionId,observations){if(!observations.length)return;
    const e=withPermit({actorId,actionId,observations},()=>info.resolve({actor:actorId,opportunity:'see',args:{}}));
    check(e.status==='resolved','observation not resolved: '+JSON.stringify(e));}
  function identities(actionId,observers=pcs){for(const id of observers.filter(aware)){
    const facts=info.projectDecision(id).facts;
    observe(id,actionId,pcs.filter(to=>to!==id&&at(to)===at(id)&&!facts.some(f=>f.subject===to&&f.predicate==='identity')).map(subject=>({sense:'sight',subject,predicate:'identity',value:true})));
  }}
  function explain(ctx){const {to,factIds}=ctx.attempt;
    return withPermit(ctx,()=>{const e=info.resolve({actor:ctx.actorId,opportunity:'tell',args:{to,factIds}});
      check(e.status==='resolved','speech not resolved: '+JSON.stringify(e));const r=info.receive(e);check(r.status==='received','report not received: '+JSON.stringify(r));return r;});}
  return {bind,observe,identities,explain};
}

export function notesBinding({rules,make,pcs,at,able,aware,host,member,inventory,dice,knowledge,dead,readable,setting}){
  const ref=k=>rules[k].ref.sourceId,history=[],drops=new Map();
  const present=id=>dead()&&pcs.includes(id)&&able(id)&&at(id)===BED&&readable(id)&&[NOTES,COMPONENTS].every(key=>{
    const x=inventory.inspect(key);return x?.alive&&(x.holder===null?x.zone===BED:x.holder===id&&(x.held||inventory.forActor(id).read().freeHand));});
  const method=f=>f.subject===NOTES&&f.predicate==='identified-method';
  const main={channel:'main',duration:0,payment:null};
  const studyOrFollow=(study)=>make(study?'study':'follow-notes',study?'bed':'unfinished',{
    propose:o=>present(o.actorId)?[{}]:[],precheck(o){check(present(o.actorId),'notes/materials not currently accessible or readable');return main;},
    begin:()=>({ok:true}),resolve(ctx){const id=ctx.actorId;
      if(!present(id))return {ok:false,reason:'physical access changed'};
      check(host().currentTurn(id)&&ctx.plan.channel==='main','no real own main');
      const a=member(id).actor,{mod,floor,adv}=a.p,dc=study?15:20;
      check(Number.isInteger(mod.Arcana)&&Number.isInteger(floor.Arcana)&&floor.Arcana>=1&&floor.Arcana<=20&&Number.isInteger(a.exhaust)&&a.exhaust>=0&&a.exhaust<=5,'unbound current Arcana or Exhaustion');
      const faces=[dice.die(20),...(adv.Arcana===true?[dice.die(20)]:[])];
      const total=Math.max(floor.Arcana,...faces)+mod.Arcana-2*a.exhaust,success=total>=dc;
      const roll={faces,floor:floor.Arcana,modifier:mod.Arcana,exhaustion:a.exhaust,total,dc,success};
      const damageDice=study?[]:Array.from({length:success?5:10},()=>dice.die(8));
      return {ok:true,apply:study,effects:study?[]:[transfer([id],BED,MOUTH)],information:[{sourceRef:ref(study?'bed':'unfinished'),roll,damageDice}]};},
    apply(ctx,d){if(d.information[0].roll.success)knowledge.observe(ctx.actorId,ctx.actionId,[{sense:'sight',subject:NOTES,predicate:'identified-method',value:'unfinished transit method, incantation and components'}]);}
  });
  const report=make('explain','bed',{
    propose(o){const f=o.facts.find(method);return f?pcs.filter(id=>id!==o.actorId&&o.visible.people.includes(id)&&o.facts.some(x=>x.subject===id&&x.predicate==='identity')).map(to=>({to,factIds:[f.id]})):[];},
    precheck(o,d){check(this.propose(o).some(p=>p.to===d.to&&p.factIds[0]===d.factIds[0]&&d.factIds.length===1),'not a known method or listener');return {...main,duration:6};},
    begin:()=>({ok:true}),resolve:ctx=>able(ctx.actorId)&&aware(ctx.attempt.to)&&at(ctx.actorId)===at(ctx.attempt.to)?{ok:true,apply:true}:{ok:false,reason:'speaker or listener unavailable'},
    apply(ctx){history.push({at:ctx.now,actionId:ctx.actionId,received:knowledge.explain(ctx)});}
  });
  function attach(party){for(const id of pcs){const actor=member(id).actor;
    drops.set(id,bindAutomaticDrops({inventory:inventory.forActor(id),actor,session:host(),catalog:party.catalog,
      unconsciousState:c=>({...c,status:'inactive',sourceRef:setting}),physicalState:c=>({...c,size:'M',holdingModel:'separate-items',dropExceptions:'none',deathGrip:'releases-loose-items',
        zeroHpResponse:'unconscious',zeroHpSourceRef:ref('zeroHp'),sourceRef:setting,held:c.held.map(x=>({id:x.id,mode:'loose',sourceRef:x.sourceRef}))})}));}}
  // Only the broker calls this immediately after the source action. Re-read the
  // kernel's actual completion, not a player result. Install happened already.
  const settled=new Set();
  const hurt=make('arrival-force','unfinished',{
    world(ctx){const e=host().audit().findLast(e=>e.actionId===ctx.attempt.origin&&e.type==='completion'&&e.adapterId==='follow-notes');
      check(e&&e.at===ctx.now&&!settled.has(e.actionId)&&at(e.actorId)===MOUTH&&e.changes.some(p=>p.id===e.actorId&&p.from===BED&&p.at===MOUTH),'no unsettled actual arrival');
      return {ok:true,apply:true,payload:{origin:e.actionId,id:e.actorId,...e.information[0]}};},
    apply(ctx,{payload:p}){const a=member(p.id).actor,life=()=>({hp:a.hp,temp:a.temp,dead:a.dead,con:a.con}),before=life();
      settled.add(p.origin);a.hit(p.damageDice.reduce((n,x)=>n+x,0),dice);const after=life(),drop=drops.get(p.id).apply();
      history.push({...p,at:ctx.now,zone:at(p.id),before,after,drop});check(drop.status!=='gap','unbound destination custody: '+drop.reason);}
  });
  function finish(e){check(e.type==='completion'&&e.adapterId==='follow-notes','not a follow completion');
    const s=host(),w=s.schedule({at:s.now,adapterId:hurt.id,origin:e.actionId,sourceRef:hurt.sourceRef});s.advanceTo(s.now);
    check(s.audit().findLast(x=>x.actionId===w)?.type==='world','incomplete Force consequence');}
  return {adapters:[studyOrFollow(true),studyOrFollow(false),report,hurt],attach,finish,history:()=>structuredClone(history)};
}
