// A selected route and an observation-driven search over the same dispatch mission.
import {readFileSync} from 'node:fs';
import {basename,dirname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {Actor,prepareProfiles,Dice} from './native.mjs';
import {check,digest,nativeBridge} from './live_actor.mjs';
import {AdventureSession} from './session.mjs';
import {RestAuthority} from './rest.mjs';
import {createCapabilityCatalog,discoverCapabilities} from './capabilities.mjs';
import {createPreparationPlanner} from './preparation.mjs';
import {createInformationResolver,createInformationState,describeAction} from './information.mjs';
import {chooseDispatch,investigationPrior} from './dispatch_policy.mjs';

const root = new URL('../',import.meta.url), hash = b => createHash('sha256').update(b).digest('hex');
const C='Cleric', R='Rogue', body='old-captain', tag='testimony-from-corpse', targetSpell='Speak with Dead';
const src='authored:live-cr5-v1', testRefs=['tests/test_adventure_live_pilot.py'];
const assumptions={briefing:'Bring the sealed dispatch back to the waiting courier before closing. Search the nearby site for a way in.',
  deadline:30000, edgeFeet:30, movementSeconds:6, checkSeconds:60, dialogueSeconds:6, mainSeconds:6, restSeconds:28800,
  investigationDC:12, loadUnits:'one per traveller or light carried object; path capacity three',
  components:'Cleric carries a Holy Symbol; free component hand; both can speak and hear Common. No costly or consumed stock.',
  restSite:'camp is safe for one uninterrupted long rest; previous long rest finished 16 hours before t=0',
  previousLongRestFinished:-57600,
  partition:'a closed sound-blocking partition separates site and camp; returning traverses it',
  witness:'cooperative Common-speaking deceased captain, intact mouth, knows the word used in life only',
  gate:'only the present word releases the physical latch, which then stays open'};
function edition() {
  const m=readFileSync(new URL('manifest.json',root)), bundle=hash(m);
  check(basename(dirname(fileURLToPath(new URL('manifest.json',root))))===bundle,'wrong edition address');
  const files=JSON.parse(m);
  for(const [path,h] of Object.entries(files)) check(hash(readFileSync(new URL(path,root)))===h,`changed bundle file: ${path}`);
  return {P:JSON.parse(readFileSync(new URL('packet.json',root))),bundle,files};
}
export function run({seed=1,changed=false,report='return',rest='complete',boundary=null,controller='selected',nodeBudget=4000,checkDC=12,
  witnessKnowsWord=true,clueExpiresAt=30000}={}) {
  check(typeof witnessKnowsWord==='boolean','invalid witness history');
  check(Number.isSafeInteger(clueExpiresAt)&&clueExpiresAt>=60&&clueExpiresAt<=assumptions.deadline,'invalid search window');
  check(Number.isSafeInteger(seed)&&seed>=0&&seed<=0xffffffff && typeof changed==='boolean' && ['return','remote'].includes(report) && ['complete','none','incomplete'].includes(rest) && [null,'depleted-fork'].includes(boundary) && ['selected','search'].includes(controller) && Number.isInteger(nodeBudget)&&nodeBudget>=100 && Number.isInteger(checkDC)&&checkDC>=5&&checkDC<=30,'invalid probe inputs');
  check(controller!=='search'||(report==='return'&&boundary===null),'search and selected-path boundary controls are separate');
  const restWindow=rest!=='none'; // Announced at the outset. Interruptions are not.
  const {P,bundle,files}=edition(), world=P.world, dice=new Dice(seed), gaps=new Set();
  const receipts=[], checks=[], effects=new Map(), positions=['camp','site','vault'];
  const captain={id:body,at:'site',diedAt:-1,word:'reed'};
  const gate={word:changed?'ash':captain.word,open:false}; // authority only; never in a decision view
  const attr={edition:P.edition,testRefs,sourceRef:src};
  const catalog=createCapabilityCatalog({edition:P.edition,sources:[P.spell,P.grant],adapters:[{id:'corpse-testimony',resource:targetSpell,
    routes:['prepared'],sourceRef:P.spell,effectTags:[tag],limits:{minTime:6},testRefs,status:'supported'}]});
  check(describeAction(targetSpell).sourceId===P.spell.sourceId,'resolver/source pointer mismatch');
  const raws=[C,R].map(k=>({...P.profiles[k],adventureActorId:k}));
  const ps=prepareProfiles(raws,world); world.adventurePrepared=Object.create(null);
  const actors={}, bridges={}, inventory={}, clergy=ps[0];
  for(const p of ps) {
    check(p.adventureActorId===p.cls && p.level===5 && !p.short,'unexpected prepared profile');
    world.adventurePrepared[p.cls]={prepared:[...p.known],arcanum:[...p.arcanum]};
    actors[p.cls]=new Actor(p,world,0,0,'original');
  }
  function leveled(n) {
    const level=world.spells[n]?.level;
    check(Number.isInteger(level)&&level>=0,'missing spell rank: '+n);
    if(level>0) check(clergy.slots.some((v,i)=>v>0 && i+1>=level),'out-of-rank preparation: '+n);
    return level>0;
  }
  const ordinary=[...clergy.releasable].filter(n=>clergy.known.has(n)&&leveled(n));
  const pool=[...new Set([...ordinary,...clergy.longBook].filter(leveled))];
  check(ordinary.length===clergy.prepCapacity && !ordinary.includes(targetSpell) && pool.includes(targetSpell),'unexpected initial Cleric preparation');
  const grants=pool.map(resource=>({id:'cleric-list:'+resource,resource,route:'prepared',acquisition:'class-list',sourceRef:P.grant}));
  const planner=createPreparationPlanner({catalog,actorId:C,profile:{...clergy,releasable:ordinary},grants});
  let session, restAuthority, pending=null;
  const loc=id=>session.position(id).at;
  const entities=[{id:'symbol',kind:'item',holder:C},{id:'dispatch',kind:'item',zone:'vault'},{id:'courier',kind:'passenger',zone:'camp'}];
  for(const id of [C,R]) {
    let last=null, revision=0;
    inventory[id]={read(){
      const held=entities.filter(e=>session.position(e.id).holder===id).map(e=>e.id).sort();
      const key=JSON.stringify(held); if(last!==null && key!==last) revision++; last=key;
      return {held,revision,freeHand:true,canSpeak:actors[id].hp>0 && !actors[id].dead};
    },allows(spell,components,g){
      const inv=this.read();
      return id===C && g.resource===spell && g.sourceRef.sourceId===P.grant.sourceId && !!components &&
        (!components.verbal||inv.canSpeak) && (!components.somatic||inv.freeHand) && components.materials.every(m=>
          m.focusOrPouchAllowed && m.minCp===0 && !m.consumed && inv.held.includes('symbol') && inv.freeHand);
    }};
    bridges[id]=nativeBridge({actor:actors[id],dice,access:()=>id===C?planner.access:null,descriptor:describeAction,inventory:inventory[id],gaps});
  }
  const snapshots=()=>Object.fromEntries([C,R].map(k=>[k,bridges[k].snapshot()]));
  const methods=['observe','investigate','report',targetSpell,'deadQuestion'];
  const opportunities=methods.map(method=>({id:method,label:method,method,...(method==='report'?{targets:[C]}:method===targetSpell?{targets:[body]}:{})}));
  function ready(p) {
    const io=bridges[p.id], s=io.snapshot();
    return p.spell?io.enumerate({claim:p.claim},s).filter(q=>p.args.rank==null||q.cost.rank===p.args.rank):[{path:'scheduled-time',cost:{channel:p.channel,seconds:p.duration}}];
  }
  // Synchronous authority seam: resolve -> time(req,charge) -> real session reservation.
  // Only the session advances seconds. Only pay(), called INSIDE charge by the resolver,
  // calls the native commit. Session completion here means the interval elapsed, NOT that facts were obtained.
  const informationState=createInformationState({verifyLongRest:event=>restAuthority.consume(event,'information')===event});
  const info=createInformationResolver({state:informationState,opportunities,adapters:{
    now:()=>session.now,
    components(){const p=pending,g=planner.access.grants.find(g=>g.resource===p.method);return {ok:!!g && inventory[p.id].allows(p.method,p.desc.components,g)};},
    quote(){const p=pending, q=ready(p)[0]; if(!q) return {ok:false};
      p.offer={...q,version:bridges[p.id].snapshot().version}; return {ok:true,token:p.offer};},
    pay(){const p=pending,t=p.reservation;
      if(!t||p.didPay||t.path!==p.offer?.path||p.offer.version!==t.expectedVersion||!ready(p).some(q=>q.path===t.path && digest(q.cost)===digest(t.cost))) return {ok:false};
      if(p.spell && !bridges[p.id].commit({claim:p.claim},t)) return {ok:false};
      p.didPay=true; return {ok:true,costs:[t.cost]};},
    time(_req,charge){const p=pending;
      check(!p.scheduled && !p.reservation,'duplicate resolver reservation'); p.scheduled=true;
      p.charge=charge;
      const q=session.quotes(p.id,{adapterId:'info:'+p.method,args:p.args}).find(q=>q.path===p.offer?.path && q.version===p.offer.version);
      if(!q) return {status:'denied'};
      const id=session.start(q); p.actionId=id; session.advanceTo(session.now+q.duration);
      const completed=session.audit().some(e=>e.type==='completion'&&e.actionId===id);
      return {status:completed?'completed':p.didPay?'interrupted':'denied'};},
    geometry(){const {id,method,args}=pending;
      const ok=method==='observe'?loc(id)==='camp':method==='investigate'?loc(id)==='site':method==='report'?loc(id)===loc(args.to):false;
      return {ok,scope:`${id}:${method}:${loc(id)}`,distanceFt:ok?0:30,senses:['sight']};},
    skill(){const p=pending; check(p.method==='investigate' && p.id===R && loc(R)==='site' && !p.check,'unexpected Investigation');
      const a=actors[R], rolls=[dice.die(20)]; if(a.p.adv.Investigation) rolls.push(dice.die(20));
      const mod=a.p.mod.Investigation, floor=a.p.floor.Investigation; check(Number.isFinite(mod)&&Number.isFinite(floor),'missing Investigation profile');
      const total=Math.max(floor,...rolls)+mod, dc=checkDC;
      // The trail, not the body, is lost at the specified time. The
      // investigator must finish before that instant. A prior report survives.
      const trailIntact=session.now<clueExpiresAt;
      p.check={rolls,mod,floor,total,dc,at:session.now,trailIntact}; checks.push(p.check);
      return {ok:trailIntact&&total>=dc,source:'materialized profile:SK.Investigation; authored DC'+dc};},
    perceive(){const p=pending, here=loc(p.id), see=(subject,predicate,value)=>({sense:'sight',subject,predicate,value});
      if(p.method==='observe' && here==='camp') return {observations:[see(C,'identity',true)]};
      if(p.method==='investigate' && here==='site' && p.check?.trailIntact && p.check.total>=p.check.dc) return {observations:[see(body,'identity',true),see(body,'corpseLocation',here)]};
      return {observations:[]};},
    communication({op}){const {id,args,method}=pending;
      return {ok:op==='executeSpeech' && method==='report' && id===R && args.to===C && loc(id)===loc(C) && inventory[id].read().canSpeak && actors[C].hp>0};},
    corpse({op}){const p=pending, present=p.id===C && loc(C)===captain.at;
      if(op==='inspect') return {ok:present && p.args.target===body,key:body,distanceFt:present?0:30,hasMouth:true,undeadAtDeath:false,diedAt:captain.diedAt};
      if(op==='reply') return {communicates:present,hostile:false,claims:present && witnessKnowsWord && p.args.question==='Which word did you use at this gate in life?'?
        [{subject:body,predicate:'wordInLife',value:captain.word,knownInLife:true,knownAt:-2,aboutUntil:captain.diedAt}]:[]};
      return {unsupported:'unreviewed corpse operation'};},
    effect(req){ // One reviewed spell instance in this selected-path probe.
      const {op}=req, e=req.effect, owner=e?.owner??req.actor, key=`${owner}:${req.key}`;
      const old=effects.get(key), live=old && session.now<old.expiresAt && old.owner===pending.id;
      if(op==='get') return {effect:live?old:null};
      if(op==='start' && pending.method===targetSpell && !old && e){effects.set(key,e);return {ok:true};}
      if(op==='update' && live && e && e.castEvent===old.castEvent){effects.set(key,e);return {ok:true};}
      if(op==='end' && live){effects.delete(key);return {ok:true};}
      return {unsupported:'unreviewed effect operation'};}
  }});
  const facts=id=>info.projectDecision(id).facts;
  const edges=[['camp','site'],['site','camp'],['site','vault'],['vault','site']].map(([from,to])=>({id:from+'>'+to,from,to,sourceRef:src}));
  const okay=()=>({ok:true});
  function action(id,plan,resolve,extra={}) {return {...attr,id,propose:()=>[],precheck:plan,begin:okay,resolve,...extra};}
  const plain=(channel,duration)=>({channel,duration,payment:null});
  const adapters=methods.map(method=>action('info:'+method,(o,d)=>{
    const p=pending; check(p?.method===method && o.actorId===p.id && digest(d.args)===digest(p.args),'unbound information reservation');
    return {channel:p.channel,duration:p.duration,payment:{timing:'start',claim:p.claim}};
  },okay,{sourceRef:describeAction(method).sourceId}));
  adapters.push(action('walk',(o,d)=>{check(edges.some(e=>e.from===o.visible.at && e.to===d.to),'not adjacent');return plain('movement',6);},ctx=>{
    const from=loc(ctx.actorId),to=ctx.attempt.to;
    if([from,to].includes('vault')&&!gate.open) return {ok:false,reason:'latched'};
    const loads=ctx.positions.filter(e=>e.id===ctx.actorId||e.holder===ctx.actorId).map(e=>({id:e.id,units:1}));
    return {ok:true,effects:[{kind:'transfer',mode:'movement',from,to,edgeId:from+'>'+to,ids:[ctx.actorId],capacity:3,loads}]};}),
    action('long-rest',o=>{check(o.actorId===C && o.visible.at==='camp','not at rest site');return {...plain('exclusive',28800),rest:'long',onInterrupt:true};},okay,
      {sourceRef:P.grant.sourceId,begin:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
       apply(ctx){
         if(ctx.phase==='begin') restAuthority.begin(ctx.actorId,'long');
         else if(ctx.reason==='authored interruption') {
           const receipt=restAuthority.interrupt(ctx.actorId,{kind:'initiative',sourceRef:src});
           if(receipt) restAuthority.apply(receipt);
         } else restAuthority.abandon(ctx.actorId);
       }}),
    action('try-word',(o,d)=>{check(o.visible.at==='site' && typeof d.word==='string' && o.own.state.inventory.canSpeak,'gate not in speaking reach');return plain('main',6);},
      ctx=>ctx.attempt.word===gate.word?{ok:true,apply:true}:{ok:false,reason:'word rejected'}, {apply:()=>{gate.open=true;}}),
    action('take',()=>plain('main',6),ctx=>({ok:true,effects:[{kind:'custody',entityId:'dispatch',at:loc(ctx.actorId),fromHolder:null,toHolder:ctx.actorId}]})),
    action('handoff',()=>plain('main',6),ctx=>({ok:true,effects:[{kind:'custody',entityId:'dispatch',at:loc(ctx.actorId),fromHolder:ctx.actorId,toHolder:'courier'}]})));
  function sessionIO(id){const io=bridges[id];return {snapshot:io.snapshot,
    finishRest(req){
      if(req.kind!=='long'||req.expectedVersion!==io.snapshot().version)return {ok:false};
      const result=restAuthority.finish(id);
      if(result.status!=='finished')return {ok:false,reason:'actual rest period unfinished'};
      const applied=restAuthority.apply(result.recovery);
      if(applied.status!=='applied')return {ok:false,reason:'actual recovery refused'};
      check(info.acceptRecovery(applied.event).status==='accepted','information did not observe the actual recovery');
      const event=restAuthority.consume(applied.event,'preparation');
      return {ok:true,recovery:event.recoveryEvidence,completionEvent:event};
    },
    enumerate(req){return pending?.id===id && req.adapterId==='info:'+pending.method?ready(pending):[];},
    commit(req,t){const p=pending;
      if(p?.id!==id||req.adapterId!=='info:'+p.method||!p.charge||p.reservation||p.didPay||t.expectedVersion!==io.snapshot().version) return false;
      p.reservation=t; try {p.charge({actionId:t.actionId,actor:id,at:session.now,channel:p.channel,seconds:p.duration});return p.didPay===true;} finally {p.reservation=null;}
    }};}
  session=new AdventureSession({actors:[C,R].map(id=>({id,io:sessionIO(id),identity:{cls:id,level:5},zone:'camp'})),entities,
    zones:positions.map(id=>({id,sourceRef:src})),edges,adapters,
    briefing:assumptions.briefing+(restWindow?' A rest window is available.':' No rest window is available.')+' The tracks disappear at second '+clueExpiresAt+'.',knowledgeView:facts,
    geometry:{sense:({actorId,positions})=>{const at=positions.find(e=>e.id===actorId).at;return {at,near:positions.filter(e=>e.at===at).map(e=>e.id),...(at==='site'?{gateOpen:gate.open}:{})};}},
    sourceSnapshot:bundle,deadline:{at:assumptions.deadline,sourceRef:src},predicates:[{id:'received',kind:'delivery',entityId:'dispatch',recipient:'courier',zone:'camp',before:assumptions.deadline,sourceRef:src}],
    objectives:[{id:'dispatch-received',kind:'all',predicates:['received'],sourceRef:src}]});
  restAuthority=new RestAuthority({clock:()=>session.now,
    health:id=>({hp:actors[id].hp,dead:actors[id].dead}),revision:id=>bridges[id].snapshot().version,
    actors:[C,R].map(id=>({id,lastLongRestFinished:assumptions.previousLongRestFinished})),
    recover:req=>{
      const result=bridges[req.actorId].finishRest({kind:req.kind,actorId:req.actorId,
        expectedVersion:req.expectedRevision,actionId:req.period.id});
      return result.ok?{ok:true,evidence:result.recovery}:{ok:false};
    }});
  function inform(id,method,args={}) {
    check(!pending && methods.includes(method),'invalid information dispatch');
    const desc=describeAction(method,args),spell=!!desc.rules;
    if(spell) check(desc.rules.baseTime.unit==='action' && desc.rules.baseTime.number===1 && args.route==='slot','unreviewed casting time/route');
    pending={id,method,args,desc,spell,channel:'main',duration:method==='investigate'?60:6,
      claim:spell?{spell:method,route:args.route}:{method},didPay:false};
    const before=snapshots(), started=session.now;
    try {const result=info.resolve({actor:id,opportunity:method,args});
      const delivered=method==='report' && result.status==='resolved'?info.receive(result):null;
      receipts.push({method,id,started,at:session.now,actionId:pending.actionId??null,result,delivered,before,after:snapshots(),facts:facts(id)});
    } finally {pending=null;}
  }
  function start(id,adapterId,args={}) {const [q]=session.quotes(id,{adapterId,...args});check(q,'missing declaration');return {id:session.start(q),due:session.now+q.duration};}
  function doAction(id,adapter,args={}) {const a=start(id,adapter,args); session.advanceTo(a.due);return a.id;}
  const walk=(id,to)=>doAction(id,'walk',{to});
  const observation=id=>session.view(id).observation;
  const initial={actors:snapshots(),observations:[observation(C),observation(R)]};
  let received=[],restEvent=null,preparation=null,search=null;
  function prepareNow(){
  received=observation(C).facts;
  if(rest!=='none') {
    const a=start(C,'long-rest');session.advanceTo(a.due-Number(rest==='incomplete'));
    if(rest==='incomplete') session.interrupt(C,'authored interruption',src);
    restEvent=session.preparationToken(a.id);
  }
  if(restEvent){
    const before=bridges[C].snapshot();
    const grantId=planner.registerWindowGrant({id:'window:'+restEvent.id,sourceRef:P.grant,actorId:C,eventId:restEvent.id,
      windowKind:'long-rest',accessRoute:'class-list',cls:C,minLevel:1,remainingChanges:ordinary.length,eligiblePool:pool,capacity:ordinary.length,mode:'replace'});
    const token=planner.openWindow(restEvent,grantId);
    // Baseline and ALL one-for-one edits, including blind preparations; no knowledge predicate in legality.
    const decision=planner.choosePreparedLoadout({token,budget:1+ordinary.length*(pool.length-ordinary.length),observation:{goalTags:['delivery'],
      revealedFacts:received.map(f=>({tags:f.predicate==='corpseLocation'?[tag]:[]}))}});
    bridges[C].bindCommitted(planner.commitPrep(token,decision.loadout));
    preparation={event:restEvent,pool,ordinaryBefore:ordinary,ordinaryAfter:planner.access.ordinaryPrepared,chosen:decision.loadout.chosen,dropped:decision.loadout.dropped,
      coveredTags:decision.rationale.coveredTags,visited:decision.visited,before,after:bridges[C].snapshot()};
  }
  }
  inform(R,'observe');
  if(controller==='selected'){
    walk(R,'site'); inform(R,'investigate');
    const clue=facts(R).filter(f=>f.subject===body && ['identity','corpseLocation'].includes(f.predicate));
    if(report==='return') walk(R,'camp');
    if(clue.length) inform(R,'report',{to:C,factIds:clue.map(f=>f.id)});
    prepareNow();
  }else{
    const decisions=[];
    let wordRejected=false,interruptedRest=false,unanswered=false,halted=false;
    // Fixed PUBLIC prior, separate from checkDC and the hidden gate state. A
    // scenario variant never writes its true answer or DC into the controller.
    const prior={travelSeconds:6,searchSeconds:60,clueExpiresAt,speechSeconds:6,actionSeconds:6,restSeconds:28800,
      spellLevel:3,clueProbability:investigationPrior(observation(R).own.state,12),unchangedWordProbability:.75};
    for(let step=0;step<128;step++){
      const ownEffect=effects.get(`${C}:${targetSpell}`);
      const plan=chooseDispatch({views:{Cleric:session.view(C),Rogue:session.view(R)},catalog,pool,
        restCompleted:!!restEvent,restPermitted:restWindow&&!interruptedRest,
        castActive:!!ownEffect&&session.now<ownEffect.expiresAt,wordRejected,unanswered,prior,
        deadline:assumptions.deadline,nodeBudget});
      decisions.push({step,at:session.now,actionId:plan.actionId,predictedValue:plan.predictedValue??null,
        lowerBound:plan.lowerBound??null,upperBound:plan.upperBound??null,planDigest:plan.plan?digest(plan.plan):null,
        observationKey:plan.observationKey??null,diagnostics:plan.diagnostics??null});
      if(!plan.actionId){halted=true;break;}
      const id=plan.actionId;
      if(id==='rogue:site')walk(R,'site');
      else if(id==='rogue:search')inform(R,'investigate');
      else if(id==='rogue:return')walk(R,'camp');
      else if(id==='rogue:report'){
        const clue=observation(R).facts.filter(f=>['identity','corpseLocation'].includes(f.predicate));
        inform(R,'report',{to:C,factIds:clue.map(f=>f.id)});received=observation(C).facts;
      }else if(id==='cleric:prepare'){prepareNow();interruptedRest=!restEvent;}
      else if(id==='cleric:site'){
        const destination=observation(C).facts.find(f=>f.predicate==='corpseLocation');
        check(destination,'controller selected an unknown destination');walk(C,destination.value);
      }else if(id.startsWith('cleric:cast:')){
        const destination=observation(C).facts.find(f=>f.predicate==='corpseLocation');
        check(destination,'controller selected an unknown target');
        inform(C,plan.resource,{route:'slot',rank:Number(id.split(':')[2]),target:destination.subject});
      }else if(id==='cleric:question'){
        inform(C,'deadQuestion',{question:'Which word did you use at this gate in life?'});
        // This controller has one question about the password. An unsuccessful
        // answer rules out repeating that plan, not other questions or spells.
        unanswered=receipts.at(-1).result.status==='no-answer';
      }
      else if(id==='cleric:word'){
        const past=observation(C).facts.find(f=>f.predicate==='wordInLife');
        check(past,'controller selected an unknown word');
        const actionId=doAction(C,'try-word',{word:past.value});
        wordRejected=session.audit().some(e=>e.actionId===actionId&&e.type==='failure'&&e.reason==='word rejected');
      }else if(id==='cleric:vault')walk(C,'vault');
      else if(id==='cleric:take')doAction(C,'take');
      else if(id==='cleric:leave')walk(C,'site');
      else if(id==='cleric:return')walk(C,'camp');
      else if(id==='cleric:handoff'){
        const actionId=doAction(C,'handoff');
        if(session.audit().some(e=>e.actionId===actionId&&e.delivered?.includes('dispatch'))){halted=true;break;}
      }else throw new Error('unbound discovered declaration: '+id);
    }
    search={prior,decisions,truncated:!halted,nodeBudget,
      completeForecastSearch:decisions.every(d=>d.diagnostics?.complete===true)};
  }
  const discovery=discoverCapabilities({catalog,access:planner.access,quotePayments:({grant})=>{
    const s=bridges[C].snapshot(); return bridges[C].enumerate({claim:{spell:grant.resource,route:'slot'}},s).map(q=>({key:q.path,rank:q.cost.rank,version:s.version}));}});
  const candidate=catalog.adapters.find(a=>a.effectTags.includes(tag) && grants.some(g=>g.resource===a.resource));
  const destination=received.find(f=>f.predicate==='corpseLocation' && received.some(k=>k.predicate==='identity' && k.value===true && k.subject===f.subject));
  let fork=null;
  if(boundary==='depleted-fork') {
    check(preparation && planner.access.prepared.includes(candidate.resource),'depleted fork requires real committed preparation');
    const a=new Actor(clergy,world,0,0,'original'); a.slots.fill(0);
    const io=nativeBridge({actor:a,dice,access:()=>planner.access,descriptor:describeAction,inventory:inventory[C],gaps});
    const req={claim:{spell:candidate.resource,route:'slot'}},s=io.snapshot(),cost={...req.claim,rank:3};
    fork={label:'separate initially depleted native Actor; not an adventure measurement',start:s,paths:io.enumerate(req,s),
      accepted:io.commit(req,{cost,path:'slot:3',expectedVersion:s.version}),end:io.snapshot()};
  } else if(controller==='selected' && destination && candidate) {
    walk(C,destination.value); inform(C,candidate.resource,{route:'slot',target:destination.subject});
    if(effects.has(`${C}:${candidate.resource}`)) inform(C,'deadQuestion',{question:'Which word did you use at this gate in life?'});
    const past=observation(C).facts.find(f=>f.predicate==='wordInLife' && f.subject===destination.subject);
    if(past){doAction(C,'try-word',{word:past.value});
      if(observation(C).visible.gateOpen){walk(C,'vault');doAction(C,'take');walk(C,'site');walk(C,'camp');doAction(C,'handoff');}}
  }
  return {scope:controller==='selected'?'synthetic selected path only':'synthetic mission with observation-driven search',
    seed,changed,rest,report,controller,search,checkDC,witnessKnowsWord,
    assumptions:{...assumptions,investigationDC:checkDC,clueExpiresAt,
      witness:witnessKnowsWord?assumptions.witness:'cooperative deceased captain with intact mouth who never knew the password',
      restSite:rest==='complete'?assumptions.restSite:rest==='none'?'no rest window':'initiative interrupts before completion'},
    provenance:{bundle,edition:P.edition,controller:P.controller_sha256,producer:P.producer_sha256,selection:P.selection,packet:files['packet.json'],legacy:P.legacy_tree_sha256,
      native:files[P.actor_path],originalNative:P.legacy_actor_sha256,sourceRefs:[P.grant,P.spell]},initial,received,checks,preparation,restEvent,receipts,fork,
    legalCandidates:discovery.legalCandidates.map(x=>({resource:x.grant.resource,quotes:x.quotes})),
    coverageGaps:[...gaps,'Free, item, feature, cantrip and acquisition routes not integrated','No combat turn controller: bonus, reactions and source extra actions not granted','No search of other tasks, paths or families'],
    events:session.audit(),restHistory:restAuthority.history(),end:{at:session.now,actors:snapshots(),facts:{Cleric:facts(C),Rogue:facts(R)},positions:[C,R,...entities.map(e=>e.id)].map(id=>session.position(id)),handoff:session.outcome()[0].value}};
}
export function summarizeRun(result){
  const scorable=typeof result.end.handoff==='boolean'&&!result.search?.truncated;
  return {status:scorable?'complete':'unscorable',measurement:{scorable,value:scorable?Number(result.end.handoff):null,
    unit:'dispatch-delivered-in-authored-probe',scope:result.scope,ranking_eligible:false},
    elapsedSeconds:result.end.at,investigationAttempts:result.checks.length,
    planningComplete:result.search?.completeForecastSearch??null,coverageGaps:result.coverageGaps};
}
if(process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) process.stdout.write(JSON.stringify(run(JSON.parse(process.argv[2]??'{}')))+'\n');
