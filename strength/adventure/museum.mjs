// Authority entry in the addressed task edition. Only trial.player goes to the script.
import {readFileSync} from 'node:fs';
import {basename, dirname, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {isDeepStrictEqual, parseArgs} from 'node:util';
import {AdventureSession} from './session.mjs';
import {play} from './museum_script.mjs';

const dir=dirname(fileURLToPath(import.meta.url)), edition=basename(dir);
const hash=b=>createHash('sha256').update(b).digest('hex');
function need(x,msg){if(!x)throw new Error(msg);return x;}
const manifest=readFileSync(resolve(dir,'manifest.json'));
need(hash(manifest)===edition,'not the addressed museum edition');
for(const [n,h] of Object.entries(JSON.parse(manifest)))need(hash(readFileSync(resolve(dir,n)))===h,'changed task file '+n);
const card=JSON.parse(readFileSync(resolve(dir,'card.json')));
need(/^[a-f0-9]{64}$/.test(card.native),'bad native edition address');
const nativeDir=resolve(dir,'..',card.native);
need(hash(readFileSync(resolve(nativeDir,'manifest.json')))===card.native,'wrong native dependency');
const load=n=>import(pathToFileURL(resolve(nativeDir,'adventure',n+'.mjs')).href);
const {openParty}=await load('party_source'), {Actor,Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');

const REF='project:museum-quiet-gallery-v1', CARD='docs/work-notes/tier-adventure-days/cards.md#1C';
const TEST=['tests/test_adventure_museum_native.py','tests/adventure_museum_native.mjs'];
const reserve=3600, close=7200, end=14400, egg='murkmire-egg', receiver='recipient';
export const assumptions={sourceRef:REF,notRAW:true,inspiration:'The Murkmire Malevolence / The Clock Is Ticking',
  clock:'20:00 admission, 22:00 closing, exclusive midnight cutoff. Last hour before closing is for survey or rest only.',
  layout:'Adjacent zones take six seconds on foot, single-person movements. The intact display object fits in one free hand; no other cargo or follower transport is modelled.',
  quiet:'A survey finds the screened service bay and return latch. Party members may enter it after discovering the route or receiving an actual report. The closing guard checks the public gallery, not the bay, then leaves by another door. No automatic arrest. A confrontation requires turns outside this binding.',
  work:'After closing a person in the gallery may work the non-destructive display catch. Inspection takes five minutes (DC 12); working the catch takes one minute (DC 14). Failed attempts take the same interval. Re-examination and retries within budget are permitted. These are project checks, not a claim of a complete RAW skill/tool implementation.',
  contact:'A locally visible identifying badge, two public possible meeting points. The receiver and carrier spend twelve seconds checking the seal and signing the receiving slip in person. This specific procedure, not all object interactions, takes twelve seconds.',
  speech:'Conscious co-located gala participants can see and understand ordinary unimpeded speech in a shared language. Sending the route description takes six seconds.',
  returnCondition:'The selected route aims to get each original participant alive and able outside. A person left in the bay has not returned; this is not an arrest and does not decide the 25 percent detention component of the card.',
  schedules:'Project alternatives, not a sampled distribution: stays at quay; moves quay to annex at closing; changes berth ten minutes after closing; or remains on the inaccessible approach until one second after midnight.'};
const schedules={gala:{start:'quay'},diverted:{start:'quay',at:close,to:'annex'},'changed-berth':{start:'quay',at:close+600,to:'annex'},'late-contact':{start:'approach',at:end+1,to:'annex'}};
const links=[['gallery','bay'],['bay','gallery'],['bay','street'],['street','quay'],['quay','annex'],['annex','quay']];
const edge=(from,to)=>from+'>'+to;
const find=(rows,id)=>need(rows.find(p=>p.id===id),'no position for '+id);
const near=(rows,id)=>rows.filter(p=>p.at===find(rows,id).at);
const yes=()=>({ok:true});
const key=s=>String(s).toLowerCase().replace(/[^a-z]/g,'');
const entry=(obj,names)=>Object.entries(obj??{}).find(([k])=>names.some(n=>key(n)===key(k)));
const sourceName=r=>typeof r==='string'?r:r?.sourceId??null;
const wire=x=>JSON.parse(JSON.stringify(x,(_k,v)=>v instanceof Set?[...v]:v instanceof Map?Object.fromEntries(v):v));

// Use the prepared native profile, never a class-name default or an inferred
// proficiency/expertise. Prefer a represented total for the named skill. The
// narrower ability-only adjudication doesn't award missing skill features.
function checkBasis(a,skill,ability,abbr){
  const p=a.actor.p,represented=entry(p.mod,[skill]);
  if(represented&&Number.isSafeInteger(represented[1]))return {skill,kind:'skill',sourceRef:a.selection,
    field:'mod.'+represented[0],nativeValue:represented[1],modifier:represented[1],ability};
  const index=['str','dex','con','int','wis','cha'].indexOf(abbr);
  need(Array.isArray(p.stat)&&p.stat.length===6&&index>=0&&Number.isSafeInteger(p.stat[index]),
    a.selection+': missing actual six-modifier native ability tuple');
  return {skill:null,kind:'ability-only',sourceRef:a.selection,field:'stat.'+index,
    nativeValue:p.stat[index],modifier:p.stat[index],ability};
}
function transfer(ctx,id,to){
  const root=find(ctx.positions,id), loads=ctx.positions.filter(p=>p.id===id||p.holder===id).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
  return {kind:'transfer',mode:'movement',edgeId:edge(root.at,to),ids:[id],from:root.at,to,capacity:1,loads};
}
const custody=(at,fromHolder,toHolder)=>({kind:'custody',entityId:egg,at,fromHolder,toHolder});

export function openMuseum({condition='gala',seed=924}={}){
  need(Object.hasOwn(schedules,condition)&&Number.isSafeInteger(seed),'unknown condition or invalid seed');
  const schedule=schedules[condition], dice=new Dice(seed), ids=card.members.map(m=>m.id);
  const history=[],checks=[],pending=new Map(),spec=[],worldEvents=[];
  let session,party,frame=null,opened=false,encounter=null;
  // RestAuthority can consult time during party construction. After boot the
  // only clock is the session clock, including reads OUTSIDE action callbacks.
  const clock=()=>session?.now??0;
  const at=id=>session.position(id).at;
  const member=id=>need(party.actors.find(a=>a.id===id),'not an original participant: '+id);
  const snapshot=id=>member(id).io.snapshot();
  const able=id=>{const s=snapshot(id).state;return s.hp>0&&!s.dead&&!s.incapacitated;};
  const trace=(kind,ctx,extra)=>history.push({kind,actionId:ctx.actionId,actor:ctx.actorId,at:clock(),...extra});
  const checked=(actor,method,dc)=>{
    const basis=bases.get(actor)[method],roll=dice.sum(1,20);
    need(Number.isInteger(roll)&&roll>=1&&roll<=20,'invalid native d20');
    const total=roll+basis.modifier, row={actor,at:clock(),method,sourceRef:REF,basis,dc,roll,total,success:total>=dc};
    checks.push(row);return row;
  };
  const routeFact=f=>f.subject==='service-bay'&&f.predicate==='routeKnown'&&f.value===true;
  const identity=(facts,id)=>facts.some(f=>f.subject===id&&f.predicate==='identity'&&f.value===true);
  const localIds=(actor,rows)=>near(rows,actor).filter(p=>p.kind==='actor'||p.id===receiver).map(p=>p.id);
  const rows=()=>[...ids,egg,receiver].map(id=>session.position(id));
  const opportunities=['observe','investigate','report'].map(method=>({id:method,label:method,method,...(method==='report'?{targets:ids}:{})}));
  function bindInformation(state){
    return createInformationResolver({state,opportunities,adapters:{now:clock,
      // These bindings are ONLY for mundane observations/speech. The opaque
      // handle spans the actual session action, including interruption.
      quote:r=>({ok:!!frame&&r.actor===frame.actorId&&r.method===frame.attempt.adapterId&&!r.rules,token:frame.actionId}),
      pay:({request,token,reservation})=>{const ok=frame?.phase==='resolve'&&frame.actionId===token&&reservation.id===token&&request.actor===frame.actorId&&frame.now-frame.startedAt===frame.plan.duration;
        return {ok,costs:ok?[{exclusiveSeconds:frame.plan.duration,actor:request.actor,actionId:token}]:[]};},
      geometry:({actor,op,recipient})=>({ok:op==='observe'||op==='investigate'&&at(actor)==='gallery'||op==='speech'&&ids.includes(recipient)&&at(recipient)===at(actor),scope:at(actor),senses:['sight']}),
      skill:({actor,op})=>op==='investigate'?{ok:checked(actor,op,12).success,source:REF+':investigation'}:{unsupported:'no influence adjudication'},
      perceive:({observer,scope})=>{need(scope===at(observer),'stale observation scope');
        const observations=localIds(observer,rows()).map(subject=>({sense:'sight',subject,predicate:'identity',value:true}));
        if(frame.attempt.adapterId==='investigate'&&scope==='gallery')observations.push({sense:'sight',subject:'service-bay',predicate:'routeKnown',value:true});
        return {observations};},
      communication:({actor,recipient,op,scope})=>({ok:op==='executeSpeech'&&able(actor)&&able(recipient)&&at(actor)===scope&&at(recipient)===scope})
    }});
  }
  party=openParty({members:card.members.map(m=>({...m,lastLongRestFinished:null,inventory:{
    // No kit, consumable, book access or casting permission invented here.
    read:()=>{const held=session?.position(egg).holder===m.id;return {revision:Number(held),holdingEgg:held};},allows:()=>false}})),
    dice,clock,createInformationState,bindInformation});
  need(party.actors.every(a=>a.actor instanceof Actor&&a.actor.w===party.actors[0].actor.w&&a.identity==='Rogue'&&a.actor.p.level>=1&&a.actor.p.level<=4),'not one shared native Tier-1 Rogue party');
  const bases=new Map(party.actors.map(a=>[a.id,{investigate:checkBasis(a,'Investigation','Intelligence','int'),unlatch:checkBasis(a,'Sleight of Hand','Dexterity','dex')}]));
  const info=party.information;
  const candidates=new Map(party.actors.map(a=>[a.id,a.sourceInventory.map(r=>({resource:r.resource,sourceRef:sourceName(r.sourceRef),grantId:r.grantId??null,families:r.families??[],taskStatus:'not an executable museum feature method'}))]));
  const testStamp={edition,sourceRef:REF,testRefs:TEST};
  const freeTime=(now,seconds)=>now+seconds<=reserve||now>=close;
  function action(id,seconds,offers,callbacks={},extraPlan={}){
    spec.push({...testStamp,id,propose:offers,precheck(o,d){const {adapterId,...decl}=d;
      need(adapterId===id&&offers(o).some(p=>isDeepStrictEqual(p,decl)),'not a current '+id+' declaration');
      return {payment:null,channel:'exclusive',duration:seconds,...extraPlan};},begin:yes,resolve:yes,...callbacks});
  }
  function infoAction(method,seconds,offers){
    action(method,seconds,offers,{begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
      apply(ctx){need(frame===null,'nested information callback');frame=ctx;
        try{
          if(ctx.phase==='begin'){
            const {to,factIds}=ctx.attempt,args=method==='report'?{to,factIds}:{};
            const p=info.prepare({actor:ctx.actorId,opportunity:method,args});
            need(p.status==='pending','information declaration not prepared: '+JSON.stringify(p.event));pending.set(ctx.actionId,p.handle);
          }else{
            const h=need(pending.get(ctx.actionId),'no pending information action');pending.delete(ctx.actionId);
            const status=ctx.phase==='interrupt'?'interrupted':'completed';
            if(status==='completed')need(info.charge(h,{id:ctx.actionId}),'mundane time reservation not paid');
            const event=info.finish(h,{status});
            trace(method,ctx,{event,received:method==='report'&&event.status==='resolved'?info.receive(event):null});
            need(['resolved','failed','interrupted'].includes(event.status),'unbound information operation: '+JSON.stringify(event));
          }
        }finally{frame=null;}}
    },{onInterrupt:true});
  }
  infoAction('observe',6,()=>[{}]);
  infoAction('investigate',300,o=>o.visible.at==='gallery'&&o.now+300<=close?[{basis:bases.get(o.actorId).investigate}]:[]);
  infoAction('report',6,o=>o.visible.people.filter(to=>to!==o.actorId&&ids.includes(to)&&identity(o.facts,to)).flatMap(to=>{
    const factIds=o.facts.filter(routeFact).map(f=>f.id);return factIds.length?[{to,factIds}]:[];}));
  action('walk',6,o=>!freeTime(o.now,6)?[]:links.filter(([from,to])=>from===o.visible.at&&
    (from!=='gallery'||o.facts.some(routeFact))&&(!(from==='bay'&&to==='gallery')||o.now>=close)).map(([,to])=>({to})),{
    resolve:ctx=>({ok:true,effects:[transfer(ctx,ctx.actorId,ctx.attempt.to)]})});
  action('unlatch',60,o=>o.now>=close&&o.visible.at==='gallery'&&o.visible.caseOpen===false&&o.facts.some(routeFact)?[{basis:bases.get(o.actorId).unlatch}]:[],{
    resolve(ctx){if(opened||at(ctx.actorId)!=='gallery')return {ok:false,reason:'case no longer available'};
      const r=checked(ctx.actorId,'unlatch',14);return {ok:r.success,apply:r.success,reason:r.success?'released':'catch slipped',information:[r]};},apply(){opened=true;}});
  action('lift',6,o=>o.now>=close&&o.visible.caseOpen&&o.visible.looseEgg?[{}]:[],{resolve(ctx){const p=find(ctx.positions,egg);
    return opened&&p.holder===null&&p.at===at(ctx.actorId)?{ok:true,effects:[custody(p.at,null,ctx.actorId)]}:{ok:false,reason:'not loose and within reach'};}});
  action('receipt',12,o=>o.visible.holding&&o.visible.people.includes(receiver)&&identity(o.facts,receiver)?[{target:receiver}]:[],{
    resolve(ctx){const p=find(ctx.positions,egg);return p.holder===ctx.actorId&&p.at===at(receiver)?{ok:true,effects:[custody(p.at,ctx.actorId,receiver)]}:{ok:false,reason:'carrier and identified receiver must finish together'};}});
  action('short-rest',3600,o=>o.visible.at==='bay'&&o.now+3600<=close?[{}]:[],{
    sourceRef:'r1/variantrule/XPHB/Short%20Rest',begin:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){if(ctx.phase==='begin')party.rests.begin(ctx.actorId,'short');else party.rests.abandon(ctx.actorId);}}, {rest:'short',onInterrupt:true});
  const world=(id,atTime,callbacks)=>{spec.push({...testStamp,id,propose:()=>[],...callbacks});worldEvents.push({at:atTime,adapterId:id,sourceRef:REF});};
  world('closing',close,{world(ctx){const seen=ctx.positions.filter(p=>ids.includes(p.id)&&p.at==='gallery').map(p=>p.id);
    return {ok:true,apply:seen.length>0,payload:{seen},interruptActors:seen.length?ids:[],reason:'guard confrontation needs initiative and turns'};},
    apply(ctx,d){encounter={at:ctx.now,actors:d.payload.seen,sourceRef:REF,reason:'unbound guard encounter: no source-qualified turn handler; state held at contact'};}});
  if(schedule.at!=null&&schedule.at<end)world('recipient-walk',schedule.at,{world:ctx=>({ok:true,effects:[transfer(ctx,receiver,schedule.to)]})});
  const actors=party.actors.map(a=>({id:a.id,identity:a.identity,zone:'gallery',io:{...a.io,snapshot:()=>wire(a.io.snapshot()),finishRest(req){
    if(req.expectedVersion!==a.io.snapshot().version)return {ok:false};
    const period=party.rests.finish(a.id);if(period.status!=='finished')return {ok:false};
    const r=party.rests.apply(period.recovery);if(r.status!=='applied')return {ok:false};
    return {ok:true,recovery:r.event.recoveryEvidence,completionEvent:r.event};}}}));
  session=new AdventureSession({actors,entities:[{kind:'item',id:egg,zone:'gallery'},{kind:'passenger',id:receiver,zone:schedule.start}],
    zones:['gallery','bay','street','quay','annex','approach'].map(id=>({id,sourceRef:REF})),edges:links.map(([from,to])=>({id:edge(from,to),from,to,sourceRef:REF})),
    deadline:{at:end,sourceRef:CARD},adapters:spec,worldEvents,sourceSnapshot:party.sourceSnapshot,
    predicates:[{id:'received',kind:'delivery',entityId:egg,recipient:receiver,before:end,sourceRef:CARD}],objectives:[{id:'handoff',kind:'all',predicates:['received'],sourceRef:CARD}],
    briefing:{reserve,close,end,possibleBerths:['quay','annex'],goal:'Transfer the intact egg to the badged receiver before midnight. Everyone must get out.'},
    knowledgeView:id=>info.projectDecision(id).facts,geometry:{sense({actorId,positions}){const me=find(positions,actorId),p=find(positions,egg);
      return {at:me.at,people:localIds(actorId,positions),caseOpen:me.at==='gallery'?opened:null,looseEgg:p.at===me.at&&p.holder===null,holding:p.holder===actorId};}}});
  const initial=Object.fromEntries(ids.map(id=>[id,wire(snapshot(id).state)]));
  const occupied=new Map();
  const stopped=()=>!!encounter||!session.assessment().scorable||clock()===end;
  function view(id){const v=session.view(id);return {...v,attempts:stopped()||(occupied.get(id)??0)>clock()?[]:v.attempts,
    represented:structuredClone(candidates.get(id))};}
  function wait(t){need(Number.isSafeInteger(t)&&t>=clock()&&t<=end,'invalid wait');
    // Never advance a pending battle off-clock or beyond the first model fault.
    const boundaries=[close,schedule.at,...occupied.values(),t].filter(x=>x!=null&&x>=clock()&&x<=t);
    for(const b of [...new Set(boundaries)].sort((a,c)=>a-c)){if(stopped())break;session.advanceTo(b);}return clock();}
  function start(id,d){need(view(id).attempts.some(a=>isDeepStrictEqual(a,d)),'not on current personal menu');
    const [q]=session.quotes(id,d);need(q,'no current quote');session.start(q);
    occupied.set(id,clock()+q.occupancy);return Math.min(end,clock()+q.duration);}
  const player=Object.freeze({ids:Object.freeze([...ids]),now:clock,view,start,wait,stopped});
  function result(){
    const assessment=session.assessment(), complete=clock()===end&&!encounter&&assessment.scorable;
    const participants=ids.map(id=>{const position=session.position(id),s=wire(snapshot(id).state);
      return {id,selection:member(id).selection,position,outsideAtEvaluation:complete?able(id)&&['street','quay','annex'].includes(position.at):null,state:s};});
    const held=session.position(egg),handoff=session.outcome()[0];
    const coverageGaps=[...party.gaps].map(x=>JSON.parse(x));
    coverageGaps.push(...['no combat turn binding','no Influence, contested concealment, tool or forced-entry adjudication','straight native modifier checks only; no complete feature/advantage/check-floor census','one scripted ordinary strategy; no search or whole-class comparison'].map(reason=>({sourceRef:REF,reason})));
    if(encounter)coverageGaps.push(encounter);
    return {card:'1C',purpose:'regression-scope',publishable:false,strategy:'scripted quiet-route regression witness',edition,nativeEdition:card.native,sourceSnapshot:party.sourceSnapshot,seed,condition,
      assumptions,authoritySchedule:schedule,at:clock(),deadline:end,assessment,encounter,initial,participants,object:held,recipient:session.position(receiver),
      observedHandoff:handoff.delivered.includes(egg),diagnostic:complete?{intactHandoff:handoff.value&&held.holder===receiver,everyoneOut:participants.every(p=>p.outsideAtEvaluation),detentionAssessed:false,
        routeCompleted:!!handoff.value&&held.holder===receiver&&participants.every(p=>p.outsideAtEvaluation)}:null,
      checks,information:history,events:session.audit().map(({before,after,...e})=>e),rests:party.rests.history(),coverageGaps,sourceCandidates:Object.fromEntries(candidates)};
  }
  return {player,result};
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  const {values}=parseArgs({options:{seed:{type:'string',default:'924'},condition:{type:'string',default:'gala'}}});
  const trial=openMuseum({seed:Number(values.seed),condition:values.condition});play(trial.player);
  console.log(JSON.stringify(trial.result()));
}
