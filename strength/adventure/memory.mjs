// Source-effect integration, not the complete 2C city or a character score.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {AdventureSession} from './session.mjs';
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const sha=b=>createHash('sha256').update(b).digest('hex'),check=(v,m)=>{if(!v)throw Error(m);};
const manifest=read('manifest.json'),edition=sha(manifest);
check(edition===basename(fileURLToPath(root)),'wrong memory edition');
for(const [p,h] of Object.entries(JSON.parse(manifest)))check(sha(read(p))===h,'changed memory member '+p);
const {native,rules}=JSON.parse(read('memory.json'));
check(/^[a-f0-9]{64}$/.test(native),'invalid native address');
const lib=n=>import(new URL(`../${native}/adventure/${n}.mjs`,root));
const [{openParty},{Dice},{createInformationState,createInformationResolver,bindMemoryEffects}]=
  await Promise.all(['party_source','native','information'].map(lib));
const ref=k=>rules[k].ref.sourceId,protectedObserver='Ahn-Jun',receiver='intake-clerk';
const authored='authored:2C-memory-alcove-and-intake',sharedCurse='Dae Won-Ha:Faded Memories';
const testRefs=['tests/test_adventure_memory.py','tests/adventure_memory.mjs'];
const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
const spellNames=['Remove Curse','Greater Restoration'];
const identity=(facts,id)=>facts.some(f=>f.subject===id&&f.predicate==='identity'&&f.value===true);
const fogFact=f=>f.subject==='city-square'&&f.predicate==='fog-seen'&&f.value===true;
export const assumptions=Object.freeze({sourceRef:authored,notRAW:true,
  location:'Quiet authored clinic and intake alcoves within the city fog, which the source explicitly allows inside buildings. Awake, present participants observe the fog at the actual observation event; the caster is excluded while resting or incapacitated. Only the selected resident loses memory. Declared touching distance is 5 ft, with a separate visible 10-ft comparison. No tactical city encounter is represented.',
  contact:'The authored resident is a Commoner with Common as its one language. The caster and intake clerk also speak Common in this scenario. Cooperation and shared-language counterfactuals are explicit inputs. Only the resident is interviewed; Ahn-Jun tests the source ring protection, not unconditional historical disclosure.',
  observation:'Actual arrival supplies visible public identity handles for present people without an extra investigation action. Arrival and fog sight are recorded by source-qualified events; querying view never creates knowledge or advances time. A personal sighting supplies neither a resident reportedClaim nor an intake receipt, and does not identify the supernatural cause or reveal hidden choices.',
  dialogue:'One focused question/reply or report occupies six seconds exclusively in this authored quiet scene, not a universal RAW speech action. Speech requires actual co-location within 10 ft, shared language, an able speaker, an available listener and an unobstructed audible channel at completion. Pending replies read current memory only at completion.',
  channels:'interviewBlocked describes the local question/reply channel at the clinic; reportBlocked independently describes the report channel at intake. These authored acoustic conditions leave the caster able to speak and supply Verbal spell components; no Silence spell is modeled.',
  intake:'The intake alcove is 30 ft away behind a sight/sound partition; its traversal takes six seconds of actual movement at the represented caster speed. Arrival reveals the clerk only if present. A receipt attests only this relayed testimony, not two historical proofs, a hearing outcome or a complete 2C score.',
  resources:'Diamond dust, when present, is an explicit 100 GP scenario resource. Ordinary slot casting and Divine Intervention use the same native IO and rest ledger. Initial preparation is preserved; changing it requires an actual completed long rest.'});

// A reviewed child can install a different city around the same caster, clock,
// memory authority and restoration actions. The standalone fixture is the default.
export function openMemoryScene({level=6,seed=1,selected=true,dust=1,distance=5,
  witnessWilling=true,witnessCommon=true,receiverCommon=true,receiverPresent=true,interviewBlocked=false,reportBlocked=false,
  receiverDepartureAt=null}={}, child=null){
  check([6,9,10].includes(level)&&Number.isSafeInteger(seed)&&[selected,witnessWilling,witnessCommon,receiverCommon,receiverPresent,interviewBlocked,reportBlocked].every(v=>typeof v==='boolean')&&
    [0,1].includes(dust)&&[5,10].includes(distance)&&
    (receiverDepartureAt===null||Number.isSafeInteger(receiverDepartureAt)&&receiverDepartureAt>0),'unsupported memory case');
  const observer=child?.resident??'city-witness';
  const testimony=f=>f.subject===observer&&f.predicate==='reportedClaim'&&fogFact(f.value);
  let session,info,permit=null,serial=0,dustCount=dust,dustRevision=0;
  const clock=()=>session?.now??0,dice=new Dice(seed),issued=new WeakSet(),pending=new Map(),dialogues=[];
  const targets=child?.targets??[observer,protectedObserver],people=[...targets,receiver];
  const position=(id,rows=permit?.positions)=>rows?.find(p=>p.id===id)?.at??session?.position(id).at;
  const nearby=(actor,target,rows)=>actor!==target&&position(actor,rows)===position(target,rows)&&people.includes(target);
  const able=()=>{const s=caster.io.snapshot().state;return s.hp>0&&!s.dead&&!s.incapacitated;};
  const hearing=(actor,target)=>permit?.phase==='resolve'&&nearby(actor,target,permit.positions)&&
    actor==='cleric'&&able();
  const currentFog=()=>info.projectDecision(observer).facts.filter(fogFact);
  const authorized=r=>permit?.kind==='observation'?r.method==='observe'&&permit.observers.includes(r.actor):
    permit?.kind==='dialogue'&&r.actor===permit.actorId&&r.method===permit.attempt.adapterId;
  const inventory={read:()=>({revision:dustRevision,canSpeak:true,freeHand:true,
    held:[...(dustCount?[{id:'diamond-dust',valueCp:10000,quantity:dustCount}]:[]),
      ...(child?.copperWire?[{id:'copper-wire',valueCp:0,quantity:1}]:[])]}),
    allows:(n,c)=>c.materials.every(m=>n==='Greater Restoration'&&m.consumed&&m.minCp===10000&&dustCount===1||
      child?.copperWire&&n==='Sending'&&m.text==='a copper wire'&&!m.consumed&&!m.minCp),
    spend(req,pay){if(req.expectedRevision!==dustRevision||req.spell!=='Greater Restoration'||dustCount!==1)return false;
      if(!pay())return false;dustCount--;dustRevision++;return true;}};
  const party=openParty({clock,dice,members:[{id:'cleric',pick:`Cleric:${level}:0:0:0:0`,zone:child?.start??'clinic',lastLongRestFinished:null,inventory}],
    createInformationState,bindInformation:state=>info=createInformationResolver({state,adapters:{
      now:clock,
      quote:r=>({ok:!!authorized(r),token:{actionId:permit?.actionId??null}}),
      pay:({request,token,reservation})=>{const ok=!!authorized(request)&&token.actionId===permit.actionId&&reservation.actionId===permit.actionId&&
        (permit.kind==='observation'||permit.phase==='resolve'&&permit.now-permit.startedAt===permit.plan.duration);
        return {ok,costs:ok&&permit.kind==='dialogue'?[{actor:request.actor,actionId:permit.actionId,exclusiveSeconds:permit.plan.duration}]:[]};},
      time:(_req,charge)=>permit?.kind==='observation'&&charge({actionId:permit.actionId})?{status:'completed'}:{status:'denied'},
      geometry:({actor,op,recipient})=>{
        if(op==='observe')return {ok:permit?.kind==='observation'&&permit.observers.includes(actor),scope:permit?.scope??null,senses:child?['sight','hearing']:['sight']};
        return {ok:op==='interview'?!interviewBlocked&&hearing(actor,observer):op==='speech'&&!reportBlocked&&hearing(actor,recipient),scope:position(actor)??null};
      },
      perceive:({observer:id,scope})=>{
        check(permit?.kind==='observation'&&scope===permit.scope&&permit.observers.includes(id),'unbound memory-scene observation');
        if(child)return {observations:permit.rows[id]};
        if(scope==='source-fog-observation')return {observations:[{sense:'sight',subject:'city-square',predicate:'fog-seen',value:true}]};
        return {observations:people.filter(target=>nearby(id,target,permit.positions)).map(subject=>({sense:'sight',subject,predicate:'identity',value:true}))};
      },
      contact:({actor,target,op,args})=>{
        const eligible=target===observer&&args.question==='What did you observe in the fog?';
        if(op==='assess')return {present:eligible&&nearby(actor,target,permit?.positions),communicates:eligible&&witnessCommon&&!interviewBlocked,
          knows:eligible&&currentFog().length>0,willingness:witnessWilling?'willing':'refuses',creatureType:'Humanoid',scope:'resident-fog-testimony'};
        check(op==='reply'&&eligible&&!interviewBlocked&&hearing(actor,target)&&witnessCommon&&witnessWilling,'unbound resident reply');
        return {claims:currentFog().map(({subject,predicate,value})=>({subject,predicate,value}))};
      },
      skill:()=>({unsupported:'This bounded witness is willing or refuses; no Influence adjudication is supplied.'}),
      communication:({actor,recipient,op,facts})=>({ok:op==='executeSpeech'&&recipient===receiver&&receiverCommon&&
        !reportBlocked&&hearing(actor,recipient)&&facts.length>0&&facts.every(testimony)})
    },opportunities:[{id:'observe',method:'observe',label:'观察实际到场者或亲见的雾'},
      {id:'interview',method:'interview',label:'询问居民亲见的雾',targets:[observer]},
      {id:'report',method:'report',label:'向受理人转述居民证词',targets:[receiver]}]})});
  const [caster]=party.actors;
  check(party.edition===native,'wrong memory native party');
  const memory=bindMemoryEffects({state:party.informationState,clock,verify:e=>issued.delete(e)});
  function apply(kind,target,at,from=0,through=300){
    const e=Object.freeze({id:`memory-${++serial}`,kind,actor:target,curse:sharedCurse,at,from,through,sourceRef:ref('memory')});
    issued.add(e);check(memory.accept(e).status==='accepted','source memory receipt refused');
  }
  function observe(ctx,observers,scope,positions=ctx.positions,rows=null){
    check(permit===null,'nested information authority');permit={...ctx,kind:'observation',observers,scope,positions,rows};
    try{for(const actor of observers)check(info.resolve({actor,opportunity:'observe',args:{}}).status==='resolved','source observation failed');}
    finally{permit=null;}
  }
  const make=(id,sourceRef,rest)=>({id,edition,sourceRef,testRefs,propose:()=>[],begin:()=>({ok:true}),...rest});
  const arrival=make('arrival-observed',authored,{world:()=>({ok:true,apply:true}),apply:ctx=>observe(ctx,['cleric'],'arrival')});
  const fog=make('fog-observed',ref('fog'),{world:()=>({ok:true,apply:true,information:[{sourceRef:ref('fog-interiors')}]}),
    apply(ctx){const present=id=>['clinic','intake'].includes(position(id,ctx.positions));
      const observers=[...targets,...(present('cleric')&&able()&&!party.rests.state('cleric').active?['cleric']:[]),...(present(receiver)?[receiver]:[])];
      observe(ctx,observers,'source-fog-observation');}});
  const end=make('fog-ended',ref('memory'),{observes:['fog'],world(){
    const face=selected?dice.die(20):null,modifier=Math.floor((rules.commoner.row.wis-10)/2);
    const failed=selected&&face+modifier<16;
    return {ok:true,apply:true,payload:{failed},information:[
      {target:observer,selected,ability:'Wisdom',dc:16,face,modifier,failed,sourceRef:ref('memory')},
      {target:protectedObserver,immune:true,sourceRef:ref('magistrate')}],effects:[observed('square','fog','ended')]};
  },apply(ctx,{payload}){if(payload.failed)apply('forget',observer,ctx.now);}});
  const available=()=>!party.rests.state('cleric').active;
  const casts=spellNames.map(spell=>{
    const source=rules[spell];
    const grants=caster.sourceInventory.filter(g=>g.resource===spell&&g.families?.some(f=>['slot','intervention'].includes(f)));
    const offers=o=>!available()||distance>5?[]:grants.flatMap(g=>caster.io.enumerate({actorId:'cleric',claim:{spell,grantId:g.grantId}},caster.io.snapshot())
      .filter(q=>['slot','intervention'].includes(q.cost.route)&&q.cost.duration===6&&q.cost.channel==='main')
      .flatMap(q=>targets.filter(target=>o.visible.people.some(p=>p.id===target)&&identity(o.facts,target))
        .map(target=>({spell,grantId:g.grantId,route:q.cost.route,rank:q.cost.rank,target}))));
    return make('memory:'+spell,source.ref.sourceId,{propose:offers,
      precheck(o,d){check(offers(o).some(x=>equal(x,(({adapterId,...x})=>x)(d))),'no owned legal restoration');return caster.io.plan(o,d);},
      resolve(ctx){check(ctx.paid,'unpaid restoration effect');
        return distance<=5&&targets.includes(ctx.attempt.target)&&nearby(ctx.actorId,ctx.attempt.target,ctx.positions)?
          {ok:true,apply:true,information:[{spell,route:ctx.attempt.route,target:ctx.attempt.target,sourceRef:source.ref.sourceId}]}:
          {ok:false,reason:'target left declared touch alcove'};},
      apply(ctx){apply('restore',ctx.attempt.target,ctx.now);}});
  });
  function install(config){
    check(!session,'memory session already installed');
    // The child runs consecutively timed actions outside initiative. A paid
    // six-second spell ends its local turn interval, even if interrupted; only
    // the native per-turn latch is cleared, never slots or feature uses.
    let turnDue=null;
    const turn=child&&make('exploration-spell-turn',
      '5etools-src/data/book/book-xphb.json#/bookData/0/data/7/entries/3/entries/4/entries/1',{
        testRefs:['tests/test_adventure_memory_hearing.py'],
        world:ctx=>({ok:ctx.now===turnDue,apply:ctx.now===turnDue}),
        apply(){caster.actor.slotTurn=false;turnDue=null;}
      });
    session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:[{id:'cleric',identity:'Cleric',zone:child?.start??'clinic',io:caster.io}],
      knowledgeView:id=>info.projectDecision(id).facts,...config,adapters:turn?[...config.adapters,turn]:config.adapters});
    if(turn){
      const start=session.start.bind(session);
      Object.defineProperty(session,'start',{value(ticket){
        const id=start(ticket);
        if(ticket.cost?.slotRank!=null&&caster.actor.slotTurn){
          const due=ticket.at+ticket.duration;
          if(due<(config.deadline?.at??Infinity)){
            turnDue=due;session.schedule({at:due,adapterId:turn.id,sourceRef:turn.sourceRef});
          }
        }
        return id;
      }});
    }
    session.advanceTo(0);
    for(const method of ['begin','resume','finish','apply']){
      const original=party.rests[method].bind(party.rests);
      Object.defineProperty(party.rests,method,{value:(...args)=>{
        check(session.permitsRest('cleric'),'rest overlaps active action');
        if(child)check(child.restAt(session.position('cleric').at,session.now),'no represented rest here');
        return original(...args);
      }});
    }
    return session;
  }
  function restPrepare(ordinaryPrepared){
    const rests=party.rests;rests.begin('cleric','long');session.advanceTo(rests.nextBoundary('cleric'));
    const r=rests.apply(rests.finish('cleric').recovery);check(r.status==='applied','real long rest unfinished');
    caster.prepare(r.event,ordinaryPrepared);return r.event;
  }
  function prepare(spell){
    check(spellNames.includes(spell),'unsupported memory remedy');const old=caster.access().ordinaryPrepared;
    return restPrepare(old.includes(spell)?old:[spell,...old.slice(1)]);
  }
  function execute(adapterId,match=()=>true){
    const d=session.view('cleric').attempts.find(d=>d.adapterId===adapterId&&match(d));
    check(d,'no current source action: '+adapterId);const [q]=session.quotes('cleric',d);check(q,'no current source payment');
    const id=session.start(q);session.advanceTo(q.at+q.duration);return id;
  }
  function cast(spell,target=observer,route=null){
    const d=session.view('cleric').attempts.find(d=>d.adapterId==='memory:'+spell&&d.target===target&&(route===null||d.route===route));
    check(d,'no current source remedy');return execute(d.adapterId,x=>equal(x,d));
  }
  const api={party,info,memory,prepare,restPrepare,cast,execute,
    view:()=>session.view('cleric'),known:id=>info.projectDecision(id),dust:()=>dustCount};
  if(child)return child.bind({...api,install,casts,clock,dice,able,available,rules,
    observe:(ctx,rows)=>observe(ctx,Object.keys(rows),ctx.adapterId??'city',ctx.positions,rows),memoryEffect:apply});

  function dialogue(method,offers){return make(method,authored,{propose:o=>available()?offers(o):[],
    precheck(o,d){check(available()&&offers(o).some(x=>equal(x,(({adapterId,...x})=>x)(d))),'no current '+method);
      return {channel:'exclusive',duration:6,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){check(permit===null,'nested dialogue');permit={...ctx,kind:'dialogue'};
      try{
        if(ctx.phase==='begin'){
          const {target,question,to,factIds}=ctx.attempt,args=method==='interview'?{target,question}:{to,factIds};
          const p=info.prepare({actor:ctx.actorId,opportunity:method,args});check(p.status==='pending','information declaration not prepared');pending.set(ctx.actionId,p.handle);
        }else{
          const h=pending.get(ctx.actionId);check(h,'no pending dialogue');pending.delete(ctx.actionId);
          const status=ctx.phase==='interrupt'?'interrupted':'completed';
          if(status==='completed')check(info.charge(h,{actionId:ctx.actionId}),'unpaid dialogue interval');
          const event=info.finish(h,{status});
          check(['resolved','no-answer','failed','interrupted'].includes(event.status),'unbound dialogue result');
          const received=method==='report'&&event.status==='resolved'?info.receive(event):null;
          dialogues.push(Object.freeze({actionId:ctx.actionId,at:ctx.now,sourceRef:authored,event,received}));
          if(method==='report'&&event.status==='resolved')check(received?.status==='received',
            'unsupported testimony receipt: '+(received?.gap??received?.reason??received?.status??'missing result'));
        }
      }finally{permit=null;}
    }});}
  const interview=dialogue('interview',o=>o.visible.people.some(p=>p.id===observer)&&identity(o.facts,observer)?
    [{target:observer,question:'What did you observe in the fog?'}]:[]);
  const report=dialogue('report',o=>{
    const factIds=o.facts.filter(testimony).map(f=>f.id);
    return factIds.length&&o.visible.people.some(p=>p.id===receiver)&&identity(o.facts,receiver)?[{to:receiver,factIds}]:[];
  });
  const links=[['clinic','intake'],['intake','clinic'],['intake','away']],edge=(from,to)=>from+'>'+to;
  const transfer=(id,from,to)=>({kind:'transfer',mode:'movement',edgeId:edge(from,to),ids:[id],from,to,capacity:1,loads:[{id,units:1}]});
  const walking=o=>available()&&o.own.state.speed>=30?links.filter(([from,to])=>from===o.visible.at&&to!=='away').map(([,to])=>({to})):[];
  const walk=make('walk',authored,{propose:walking,
    precheck(o,d){check(walking(o).some(x=>equal(x,(({adapterId,...x})=>x)(d))),'no current walking route');
      return {channel:'movement',duration:6,payment:null};},
    resolve(ctx){return {ok:true,apply:true,effects:[transfer(ctx.actorId,position(ctx.actorId,ctx.positions),ctx.attempt.to)]};},
    apply(ctx){observe(ctx,[ctx.actorId],'arrival',ctx.positions.map(p=>p.id===ctx.actorId?{...p,zone:ctx.attempt.to,at:ctx.attempt.to}:p));}});
  const depart=make('clerk-departed',authored,{world:ctx=>({ok:true,effects:position(receiver,ctx.positions)==='intake'?[transfer(receiver,'intake','away')]:[]})});
  install({verification:{sourceRef:ref('memory'),times:{'fog-end':300}},
    entities:[...targets.map(id=>({id,kind:'passenger',zone:'clinic'})),{id:receiver,kind:'passenger',zone:receiverPresent?'intake':'away'}],
    zones:['clinic','intake','away'].map(id=>({id,sourceRef:authored})),edges:links.map(([from,to])=>({id:edge(from,to),from,to,sourceRef:authored})),
    adapters:[arrival,fog,end,...casts,interview,report,walk,depart],worldEvents:[
      {at:0,adapterId:arrival.id,sourceRef:arrival.sourceRef},{at:10,adapterId:fog.id,sourceRef:fog.sourceRef},{at:300,adapterId:end.id,sourceRef:end.sourceRef},
      ...(receiverDepartureAt===null?[]:[{at:receiverDepartureAt,adapterId:depart.id,sourceRef:depart.sourceRef}])],
    geometry:{sense:({actorId,positions})=>({at:position(actorId,positions),people:people.filter(id=>nearby(actorId,id,positions)).map(id=>({id,distanceFt:targets.includes(id)?distance:5}))})}});
  return Object.freeze({...api,session,dialogues:()=>Object.freeze([...dialogues]),
    receipts:()=>Object.freeze(dialogues.filter(d=>d.received?.status==='received')),
    assumptions,scope:'One source fog episode, a native commoner save, source-protected Ahn-Jun, actual Cleric restoration routes, and a bounded resident interview / walk / relayed testimony receipt. No city combat, written-note destruction, historical proof or complete 2C score.',rankEligible:false});
}
