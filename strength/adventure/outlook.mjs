// Host for one unfinished episode. Only seat(id) belongs on the player side.
// Actor, IO, inventory, knowledge resolver, Session and clock are never replaced.
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {room,shelf,threshold,malaina,starts,distance,same,gate,neighbors,bound,sofa,entryCondition} from './outlook_geometry.mjs';

const rules=JSON.parse(readFileSync(new URL('./outlook-rules.json',import.meta.url))).rules;
const ref=k=>rules[k].ref.sourceId, project='P2:4E18-post-theft-local-scene', copy=structuredClone;
const ids=Object.keys(starts), need=(ok,reason)=>{if(!ok)throw Error(reason);};
const answer='Malaina suspected something was wrong soon after Mordenkainen arrived. Alone, he muttered cruelly; he was angrily defensive when asked how he fared. She put it down to stress and did not act until too late.';
const secret='Malaina-secret', mal='Malaina';
const plan=(duration,extra={})=>({channel:'exclusive',duration,payment:null,...extra});
const yes=()=>({ok:true}), mutate=()=>({ok:true,apply:true});
const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
const contract=cardContract('4E',18),missing=[{part:'pursuit',reason:'No descent, tracking or arrival at Carapace Ridge',sourceRef:ref('47d')}];
const keys=(o,allowed)=>need(Object.keys(o).every(k=>allowed.includes(k)),'unbound field; cannot supply a result or other actor');
const torchUid='Torch|PHB', maxBurn=3600; // PHB p.153; seconds on the Session clock.

// The second argument is for a trusted child edition, not a player declaration.
export function openOutlook(options={}, extend=null){
  keys(options,['entry','extraSeconds','replySeconds','silent','deaf','unsharedLanguage','litTorch','torches','continualFlameOnPouch','seed']);
  const {entry='after-theft',extraSeconds=0,replySeconds=12,silent=[],deaf=[],unsharedLanguage=[],litTorch=null,continualFlameOnPouch=null,seed=1}=options;
  need(entry==='after-theft','gap: entry requires the already stolen assembled rod');
  need([0,3600].includes(extraSeconds)&&[6,12,24].includes(replySeconds),'unreviewed project timing');
  for(const a of [silent,deaf,unsharedLanguage])need(Array.isArray(a)&&a.every(id=>ids.includes(id)),'unknown participant');
  need(litTorch===null||ids.includes(litTorch),'unknown torch holder');
  need(continualFlameOnPouch===null||ids.includes(continualFlameOnPouch),'unknown pouch holder');
  need(!Object.hasOwn(options,'torches')||Array.isArray(options.torches)&&!litTorch,'choose one torch entry condition');
  const muted=new Set(silent),cannotHear=new Set(deaf),other=new Set(unsharedLanguage);
  const dialect=id=>other.has(id)?'Elvish':'Common'; // Public project condition for local ordinary speech.
  let session,party,permit=null,info,reply=null,question=null,milestone=null,firstDeparture=null,entered=false,branch=null;
  const clock=()=>session?.now??0, cell=new Map(Object.entries(copy(starts))), into=new Map(), moving=new Map();
  const notes=[],pending=[],dueAt=new Set(),utterances=new Map(),windows=new Map();
  const note=(kind,detail)=>notes.push({kind,at:clock(),...copy(detail)});
  const pos=id=>session?.position(id).at??room, member=id=>party.actors.find(x=>x.id===id);
  const zone=id=>id===mal?room:pos(id);
  const coords=id=>{
    if(id===mal)return malaina;
    const trip=moving.get(id);
    if(trip?.op==='step'){
      const f=(clock()-trip.at)/(trip.due-trip.at);return trip.from.map((v,i)=>v+(trip.to[i]-v)*f);
    }
    return cell.get(id)??null;
  };
  const position=id=>branch?.position(id)??({zone:pos(id),cell:coords(id),...(pos(id)===shelf?{elevationFt:150}:{}),
    ...(pos(id)===threshold?{emergingInto:into.get(id)}:{})});
  const items=ids.map(id=>({id:`pouch:${id}`,kind:'component-pouch',holder:id,sourceRef:project,
    ...(id===continualFlameOnPouch?{entryLight:ref('continual-flame')}:{})}));
  items.push({id:'personal-spellbook',kind:'spellbook',owner:'Wizard',holder:'Wizard',sourceRef:project});
  // litTorch is the original development fixture: a conditional full balance, not a lighting action.
  const entries=options.torches??(litTorch?[{holder:litTorch,lit:true,remainingSeconds:maxBurn}]:[]);
  for(const spec of entries){
    keys(spec,['holder','lit','remainingSeconds']);
    const {holder,lit,remainingSeconds=null}=spec;
    need(ids.includes(holder)&&typeof lit==='boolean'&&!items.some(i=>i.uid===torchUid&&i.holder===holder),'one held torch per selected actor');
    need(remainingSeconds===null||Number.isSafeInteger(remainingSeconds)&&remainingSeconds>=(lit?1:0)&&remainingSeconds<=maxBurn,'invalid torch fuel balance');
    items.push({id:litTorch?'travel-torch':`travel-torch:${holder}`,kind:'plain',uid:torchUid,holder,held:true,quantity:1,sourceRef:ref('torch'),
      initialBurn:{at:0,lit,remainingSeconds,conditionRef:project}});
  }
  const inventory=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:!muted.has(id),sourceRef:project})),
    items,clock,locate:pos,withinReach:()=>false,accepts:()=>false}); // no custody-changing declaration in this slice
  // Only burn history lives here. Custody, unit count and the starting balance belong to the physical object.
  const torchTokens=items.filter(i=>i.uid===torchUid).map(i=>inventory.evidenceIdentity(i.id)), stopped=new Map();
  function torchState(token){
    const item=inventory.inspect(token.id);
    need(token.verify(session,token,true)&&item.uid===torchUid&&item.quantity===1&&item.alive,'gap: physical torch identity or unit changed');
    const {initialBurn:b}=item, end=stopped.get(token), elapsed=(end?.at??clock())-b.at;
    const remainingSeconds=!b.lit?b.remainingSeconds:b.remainingSeconds!==null?Math.max(0,b.remainingSeconds-elapsed):elapsed>=maxBurn?0:null;
    const lit=!b.lit||end||remainingSeconds===0?false:elapsed===0||remainingSeconds!==null?true:null;
    return {item:item.id,holder:item.holder,held:item.held,initialBurn:b,lit,remainingSeconds,end:end??null,
      gap:lit===null?'unknown starting fuel; continued flame not established':null};
  }
  const flames=()=>[...torchTokens.map(t=>[t.id,torchState(t).lit]),
    ...(continualFlameOnPouch?[[`pouch:${continualFlameOnPouch}`,true]]:[])];
  function exposeTorches(id){
    for(const token of torchTokens){const s=torchState(token);
      if(s.holder!==id||!s.held||s.lit===false)continue;
      // After exposure it is dark either way; an unknown entry balance cannot witness a wind extinction.
      const cause=s.lit?'wind':'wind-or-earlier-burnout';stopped.set(token,{at:clock(),cause});
      note(s.lit?'flame-extinguished':'flame-gap',{id,item:s.item,sourceRef:ref('476'),cause,...(s.gap?{reason:s.gap}:{})});
    }
  }
  const able=id=>id===mal||member(id)?.io.snapshot().state.incapacitated===false;
  const speaks=id=>id===mal||inventory.forActor(id).read().canSpeak;
  const hear=(speaker,id,yell)=>{
    const z=zone(id);
    if(zone(speaker)!==z||![room,shelf].includes(z)||!able(id)||cannotHear.has(id)||!speaks(speaker)||dialect(speaker)!==dialect(id))return false;
    // Neither a moving climber nor a traveller still assigned to the old zone
    // is on the local floor whose acoustics have been bound.
    if(branch&&[speaker,id].some(k=>k!==mal&&branch.position(k)?.feet))return false;
    const a=coords(speaker),b=coords(id);return !!(a&&b&&(z!==shelf||yell)&&distance(a,b)<=10);
  };
  const isAccount=f=>f.subject===secret&&f.predicate==='account';
  // Shared information receipts remain distinct. Project the same account once per seat,
  // retaining its original reportable fact id and that seat's own evidence only.
  function facts(id){const rows=info.projectDecision(id).facts,accounts=rows.filter(isAccount);
    if(!accounts.length)return rows;
    const sources=accounts.map(({id:factId,at,provenance:p})=>({factId,via:p.via,speaker:p.from??mal,from:at-replySeconds,at}));
    return rows.filter(f=>!isAccount(f)||f===accounts[0]).map(f=>isAccount(f)?{...f,sources}:f);
  }
  const known=id=>facts(id).find(isAccount);
  const heardFrom=(id,speaker)=>known(id)?.sources.some(s=>s.speaker===speaker);
  const observe=(id,observations,key)=>{
    permit={id,key,observations};try{
      const r=info.resolve({actor:id,opportunity:'observe',args:{}});need(r.status==='resolved','observation not installed: '+JSON.stringify(r));
    }finally{permit=null;}
  };
  const speak=(id,to,fact,key,yell)=>{
    permit={id,key,to,yell};try{
      const r=info.resolve({actor:id,opportunity:'report',args:{to,factIds:[fact.id]}});
      need(r.status==='resolved'&&info.receive(r).status==='received','actual speech delivery not installed');
    }finally{permit=null;}
  };
  const dice=new Dice(seed);
  party=openParty({clock,dice,members:ids.map(id=>({id,pick:`${id}:18:0:0:0:0`,inventory:inventory.forActor(id),
    lastLongRestFinished:null,...(id==='Wizard'?{scribing:{bookId:'personal-spellbook',workZone:room,sourceRef:project}}:{})})),
    createInformationState,bindInformation:state=>info=createInformationResolver({state,
      opportunities:[{id:'observe',method:'observe',label:'Local perception'},{id:'report',method:'report',label:'Report what you heard',targets:ids}],
      adapters:{now:clock,quote:r=>({ok:permit?.id===r.actor,token:{id:permit?.key??''}}),
        pay:({request,token,reservation})=>({ok:permit?.id===request.actor&&permit.key===token.id&&reservation.id===token.id,costs:[]}),
        time:(_r,charge)=>permit&&charge({id:permit.key})?{status:'completed'}:{status:'denied'},
        geometry:({actor,op,recipient})=>({ok:permit?.id===actor&&(op==='observe'&&!!permit.observations||op==='speech'&&permit.to===recipient&&hear(actor,recipient,permit.yell)),scope:project,senses:['hearing','sight']}),
        perceive:()=>({observations:permit.observations}),communication:({actor,recipient,op})=>({ok:op==='executeSpeech'&&permit?.id===actor&&permit.to===recipient&&hear(actor,recipient,permit.yell)})}})});
  // Conditional balances, NOT a replay of earlier adventures. In particular Arcane
  // Recovery was already used. Do not call rest or reconstruct anyone on arrival.
  for(const {id,actor:a} of party.actors){if(id!=='Rogue'){need(a.slots[0]>0,'changed caster selection');a.slots[0]--;}
    if(id==='Wizard')a.used.add('recovery');if(id==='Bard'){need(a.inspire>0,'changed Bard');a.inspire--;}}
  const snapshot=()=>Object.fromEntries(ids.map(id=>[id,{position:position(id),state:member(id).io.snapshot().state,
    knowledge:facts(id),rest:party.rests.state(id)}]));
  const vacant=(z,p,except)=>!branch?.reserves(z,p,except)&&!ids.some(id=>id!==except&&(pos(id)===z&&same(cell.get(id),p)||
    moving.get(id)?.z===z&&same(moving.get(id)?.to,p)||pos(id)===threshold&&into.get(id)===z&&gate(p)));
  // Check the endpoints of each linear motion and each side transition during an
  // utterance. Distance to a stationary speaker is convex on a straight segment.
  function sample(){for(const u of utterances.values())for(const id of u.audience)if(!hear(u.speaker,id,u.yell))u.audience.delete(id);}
  const beginWords=(key,speaker,targets,yell)=>{
    const u={key,speaker,at:clock(),yell,audience:new Set(targets.filter(id=>hear(speaker,id,yell)))};utterances.set(key,u);return u;
  };
  const adapters=[];
  function add(id,source,methods){adapters.push({id,sourceRef:source,testRefs:['tests/adventure_outlook.mjs'],edition:'outlook-18-v1',propose:()=>[],begin:yes,...methods});}
  // The Session drains world events before action completions at a tied instant.
  // A scheduled check after wind is not a second extinction.
  add('check-torch-fuel',ref('torch'),{world(ctx){const token=torchTokens.find(t=>t.id===ctx.attempt.item),s=torchState(token);
    need(s.initialBurn.lit&&clock()===s.initialBurn.at+s.initialBurn.remainingSeconds,'invalid fuel boundary');
    return {ok:true,apply:!stopped.has(token)};},apply(ctx){const token=inventory.evidenceIdentity(ctx.attempt.item);
    stopped.set(token,{at:clock(),cause:'fuel'});note('torch-burned-out',{id:inventory.inspect(token.id).holder,item:token.id,sourceRef:ref('torch')});}});
  const ready=id=>need(entered&&able(id)&&!moving.has(id),'actor not available');
  const secondsForStep=id=>{const a=member(id).actor,v=a.p.speed-5*a.exhaust;need(v>0,'no bound walking speed');return Math.ceil(6*5/v);};
  const transfer=(id,from,to)=>({kind:'transfer',mode:'movement',from,to,edgeId:from+'>'+to,ids:[id],capacity:1,loads:[{id,units:1}]});
  for(const op of ['step','cross','land'])add(op,ref(op==='cross'?'479':op==='land'?'47a':'52e'),{
    precheck(o,d){const id=o.actorId,z=pos(id),p=cell.get(id);ready(id);keys(d,op==='step'?['adapterId','to']:['adapterId']);
      let to,z2;
      if(op==='step'){to=d.to;z2=z;need(bound(z,to),'gap: beyond bound floor cells (descent, hazards and encounters not executed)');
        need(neighbors(p).some(n=>same(n,to)),'must walk adjacent floor cells');}
      if(op==='cross'){need([room,shelf].includes(z)&&gate(p),'not at the actual door face');z2=z===room?shelf:room;to=[0,0];
        need(!ids.some(k=>pos(k)===threshold||moving.get(k)?.op==='cross'),'doorway occupied');}
      if(op==='land'){need(z===threshold,'not across the threshold');z2=into.get(id);to=[0,0];}
      need(vacant(z2,to,id),'destination occupied');return plan(secondsForStep(id),{z:z2,to,onInterrupt:true});},
    begin:mutate,interrupt:mutate,resolve:ctx=>({ok:true,apply:true,effects:op==='step'?[]:[transfer(ctx.actorId,pos(ctx.actorId),op==='cross'?threshold:ctx.plan.z)]}),
    apply(ctx){const {actorId:id,plan:p,phase}=ctx;
      if(phase==='begin'){moving.set(id,{op,z:p.z,from:cell.get(id),to:p.to,at:clock(),due:clock()+p.duration});return;}
      sample();moving.delete(id);if(phase==='interrupt')return;
      if(op==='cross'){into.set(id,p.z);cell.delete(id);if(firstDeparture===null&&p.z===shelf)firstDeparture=clock();}
      else {cell.set(id,p.to);if(op==='land')into.delete(id);}
      if(op!=='step')for(const u of utterances.values())u.audience.delete(id);
      if(op==='land'&&p.z===shelf){
        exposeTorches(id);
        if(!cannotHear.has(id)&&!facts(id).some(f=>f.subject==='Outlook'&&f.predicate==='sound'))observe(id,[{subject:'Outlook',predicate:'sound',value:'howling wind',sense:'hearing'}],ctx.actionId);
      }
    }});
  add('ask',ref('474'),{
    precheck(o,d){keys(d,['adapterId']);ready(o.actorId);need(!question&&!reply,'Malaina is speaking or being addressed');
      need(hear(o.actorId,mal,false),'cannot ask Malaina here in a shared language');return plan(1,{onInterrupt:true});},
    begin:mutate,interrupt:mutate,resolve:mutate,apply(ctx){const {actionId:key,actorId:id}=ctx;
      if(ctx.phase==='begin'){question=key;return;}question=null;if(ctx.phase==='interrupt'||!hear(id,mal,false))return;
      reply=beginWords(key,mal,ids,false);pending.push({at:clock()+replySeconds,adapterId:'answer',sourceRef:ref('474'),question:key});
      note('asked-what-is-wrong',{id,actionId:key,language:dialect(id),cell:coords(id)});
    }});
  add('answer',ref('474'),{observes:['knowledge'],world(ctx){need(reply&&ctx.attempt.question===reply.key&&clock()===reply.at+replySeconds,'no due NPC reply');
    const audience=[...reply.audience].filter(id=>hear(mal,id,false));return {ok:true,apply:true,payload:audience,effects:audience.length&&!ids.some(known)?[observed(secret,'knowledge','available-to-party')]:[]};},
    apply(ctx,d){for(const id of d.payload)if(!heardFrom(id,mal))observe(id,[{sense:'hearing',subject:secret,predicate:'account',value:answer}],ctx.actionId);
      note('answered',{speaker:mal,language:dialect(mal),said:answer,from:reply.at,question:reply.key,listeners:d.payload,
        listenerCells:Object.fromEntries(d.payload.map(id=>[id,coords(id)]))});utterances.delete(reply.key);reply=null;}});
  add('tell',ref('476'),{precheck(o,d){const id=o.actorId;keys(d,['adapterId','to','yell']);ready(id);need(typeof d.yell==='boolean'&&id!==d.to&&ids.includes(d.to)&&known(id),'no such known report/recipient');
    need(pos(id)===pos(d.to)&&pos(id)!==threshold,'gap: cross-portal acoustics not bound');need(hear(id,d.to,d.yell),'speech not audible/intelligible at current distance and volume');return plan(replySeconds,{onInterrupt:true});},
    begin:mutate,interrupt:mutate,resolve:mutate,apply(ctx){const {phase,actorId:id,actionId:key,attempt:d}=ctx;
      if(phase==='begin'){beginWords(key,id,ids.filter(k=>k!==id),d.yell);return;}
      sample();const u=utterances.get(key);utterances.delete(key);if(phase==='interrupt')return;
      for(const k of u.audience)if(!heardFrom(k,id))speak(id,k,known(id),key,d.yell);
      note('reported',{id,language:dialect(id),to:d.to,yell:d.yell,from:u.at,listeners:[...u.audience],cell:coords(id),
        listenerCells:Object.fromEntries([...u.audience].map(k=>[k,coords(k)]))});}});
  // Mundane assistance at the sofa, no numerical HP or PC-owned loot inferred.
  add('assist',ref('472'),{precheck(o,d){keys(d,['adapterId']);const id=o.actorId;ready(id);
    need(pos(id)===room&&sofa.some(p=>distance(coords(id),p)<=5),'move next to the sofa');return plan(30);},resolve:mutate,
    apply:ctx=>note('passed-sanctum-supplies',{id:ctx.actorId,atSofa:true})});
  add('short-rest',ref('short-rest'),{precheck(o,d){keys(d,['adapterId']);const id=o.actorId;ready(id);keys(d,['adapterId']);ready(id);
    need(pos(id)===room&&extraSeconds===3600&&clock()===0,'gap: only the selected full sanctum hour is bound for resting');
    const a=member(id).actor;need(a.hp>=a.p.hp-2&&!a.con&&!a.summon&&!a.cannon&&!a.bodies.length&&(id!=='Wizard'||a.used.has('recovery')),
      'gap: optional expenditures or active effect lifetime require a further rest binding');return plan(3600,{onInterrupt:true});},
    begin:mutate,interrupt:mutate,resolve:mutate,apply(ctx){const id=ctx.actorId;
      if(ctx.phase==='begin'){party.rests.begin(id,'short',{activity:'light'});return;}
      if(ctx.phase==='interrupt'){party.rests.activity(id,'exertion');return;}
      const r=party.rests.finish(id);need(r.status==='finished','unfinished physical period');const applied=party.rests.apply(r.recovery);
      need(applied.status==='applied','recovery not applied');windows.set(id,applied.event);
    }});
  add('entry',ref('46d'),{observes:['custody'],world:()=>({ok:!entered,effects:[observed('artifact','custody','stolen-by-Kas')],apply:true}),
    apply(ctx){entered=true;for(const id of ids){const initialFacts=ids.filter(k=>k!==id).map(k=>({subject:k,predicate:'identity',value:true,sense:'sight'}));
      // A conditional briefing already given by the women at the sofa; don't
      // make a PC who could not hear/understand it a witness to their words.
      if(!cannotHear.has(id)&&dialect(id)==='Common'&&sofa.some(p=>distance(coords(id),p)<=10))initialFacts.push(
        {subject:'witnesses',predicate:'account',value:'Kas took the rod through the portal. He said it ends in Pandesmos; the exact ritual site is unknown.',sense:'hearing'});
      observe(id,initialFacts,ctx.actionId);}}});
  branch=extend?.({ids:[...ids],ref,clock,pos,coords,member,dice,observe,note,need,keys,plan,transfer,observed,
    able,canHear:id=>!cannotHear.has(id),flames,placeCell:(id,p)=>cell.set(id,p),schedule:event=>pending.push(event)})??null;
  const edges=[[room,threshold],[threshold,shelf],[shelf,threshold],[threshold,room]].map(([from,to])=>({id:from+'>'+to,from,to,sourceRef:ref('479')}));
  const fuelChecks=items.filter(i=>i.uid===torchUid&&i.initialBurn.lit&&i.initialBurn.remainingSeconds!==null)
    .map(i=>({at:i.initialBurn.at+i.initialBurn.remainingSeconds,adapterId:'check-torch-fuel',item:i.id,sourceRef:ref('torch')}));
  const zones=[room,shelf,threshold].map(id=>({id,sourceRef:id===room?project:ref('47a')}));
  session=new AdventureSession({actors:party.actors.map(({id,io,identity})=>({id,io,identity,zone:room})),adapters:[...adapters,...(branch?.adapters??[])],
    sourceSnapshot:party.sourceSnapshot,zones:[...zones,...(branch?.zones??[])],edges:[...edges,...(branch?.edges??[])],
    deadline:branch?.deadline??null,verification:{sourceRef:project},briefing:'The theft has already occurred. The sanctum portal is open.',
    knowledgeView:facts,geometry:{sense:({actorId:id})=>({position:position(id),nearby:ids.filter(k=>k!==id&&pos(k)===pos(id))
      .map(k=>({id:k,...(branch?.position(k)??{cell:coords(k)})})),
      ...(pos(id)===room?{Malaina:{cell:malaina,appearance:'particularly solemn',speaking:!!reply,addressed:!!question},wizards:'Injured, sipping potions on the sofa; supplies keep them safe.',doorFace:[0,0]}:
        pos(id)===shelf?{light:'dim',door:'invisible in cliff at your entry square',entryCell:[0,0]}:{}),...branch?.visible(id)})},
    worldEvents:[{at:0,adapterId:'entry',sourceRef:ref('46d')},...fuelChecks,...(branch?.worldEvents??[])]});inventory.bindSession(session);session.advanceTo(0);
  const initial=snapshot(),windowUsed=()=>Math.min(firstDeparture??clock(),extraSeconds);let cursor=0;
  function after(){sample();const audit=session.audit();for(const e of audit.slice(cursor)){
    if(!milestone&&e.type==='completion'&&e.changes?.some(p=>p.at===shelf&&p.from===threshold))
      milestone=copy({id:e.actorId,eventId:e.id,at:e.at,party:snapshot(),windowUsed:windowUsed(),flames:flames()});
    branch?.committed(e);
  }cursor=audit.length;for(const w of pending.splice(0)){
    if(branch?.deadline && w.at>=branch.deadline.at)continue;
    dueAt.add(w.at);session.schedule(w);
  }}
  function advance(to){need(Number.isSafeInteger(to)&&to>=clock(),'invalid world time');
    if(branch?.deadline)need(to<=branch.deadline.at,'beyond observation horizon');
    // Drain each whole instant before enrolling any reply produced at it. The
    // set contains wakeups, not a second advancing clock or future knowledge.
    do{const next=Math.min(to,...dueAt);session.advanceTo(next);dueAt.delete(next);after();
      need(!session.assessment().executionFaults.length,'scene execution fault: '+JSON.stringify(session.assessment().executionFaults));
    }while(clock()<to);return clock();}
  after();
  function view(id){const o=session.view(id).observation,p=coords(id),z=pos(id);return {...o,
    legalSteps:![room,shelf].includes(z)||moving.has(id)||o.visible.position.feet?[]:neighbors(p).filter(n=>bound(z,n)&&vacant(z,n,id)),
    ownLanguage:dialect(id),voice:speaks(id),rest:party.rests.state(id),extraSeconds,ordinaryPrepared:member(id).access().ordinaryPrepared};}
  const seats=new Map();for(const id of ids){const owned=new WeakSet();const seat=Object.freeze({view:()=>view(id),quote(d){
    need(['step','cross','land','ask','tell','assist','short-rest'].includes(d.adapterId)||branch?.canDeclare(d.adapterId),'gap: unbound declaration');
    branch?.guard(id);const [q]=session.quotes(id,d);owned.add(q);return q;},start(q){need(owned.has(q),'foreign operator or JSON ticket');
    branch?.guard(id);const key=session.start(q);owned.delete(q);const due=clock()+q.duration;dueAt.add(due);after();return {key,due};},
    stopRest(){need(party.rests.state(id).active,'not resting');session.interrupt(id,'left restful activity',project);after();},
    prepare(names){member(id).prepare(windows.get(id),names);note('preparation',{id,names});}});seats.set(id,seat);}
  function report(){const gaps=branch?.missing()??missing;
    return copy({condition:entryCondition(ref),initial,now:clock(),extraSeconds,windowUsed:windowUsed(),firstDeparture,
      costs:session.audit().filter(e=>['completion','interruption'].includes(e.type)).map(e=>({actor:e.actorId,action:e.adapterId,startedAt:e.startedAt,endedAt:e.at,seconds:e.elapsed,payment:e.payment})),
      party:snapshot(),milestone,notes,flames:flames(),torchFuel:torchTokens.map(torchState),secrets:ids.some(known)?[secret]:[],rests:party.rests.history(),missing:gaps,
      resourceGaps:[...party.gaps],unbound:['campaign history','torch lighting/relighting','additional resources and care','cross-plane sound',...(branch?.unbound??['cliff descent, geysers, demon notice/combat, tracking'])],
      ...branch?.report(),objectives:evaluateObjectives(session,contract,{missing:gaps}),rankEligible:false});}
  return Object.freeze({party,inventory,seat:id=>{need(seats.has(id),'unknown operator');return seats.get(id);},advance,
    now:clock,audit:()=>session.audit(),ownsIO:(id,io)=>session.ownsActorIO(id,io),report});
}
