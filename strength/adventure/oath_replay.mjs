// Local vault-table relay. Only the referee sees the geometry, sources and IO.
import {pathToFileURL} from 'node:url';
import {loadEdition} from './native_source.mjs';
import {Actor,Dice} from './native.mjs';
import {openParty} from './party_source.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';

const C='carrier', R='reader', TURN=6, HOUR=3600;
const TEST=['tests/test_adventure_oath_replay.py'];
const FIXTURES=new Map([
  ['Paladin/Oath of Devotion/XPHB',{spell:'Aid',pointer:'/spell/1',material:'a strip of white cloth',channel:'main'}],
  ['Paladin/Oath of Glory/XPHB',{spell:'Enhance Ability',pointer:'/spell/120',material:'fur or a feather',channel:'main'}],
  ['Paladin/Oath of the Ancients/XPHB',{spell:'Misty Step',pointer:'/spell/241',channel:'bonus'}],
  ['Paladin/Oath of Vengeance/XPHB',{spell:'Misty Step',pointer:'/spell/241',channel:'bonus'}],
]);
const swap={drop:'Bless',add:'Purify Food and Drink'};
const arms=['oath-long','reserve-slot','unreported','short'];
const need=(v,msg)=>{if(!v)throw Error(msg);};
const plain=(channel='main',duration=TURN)=>({channel,duration,payment:null});
const ok=()=>({ok:true});
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

export function episode(pick,arm='oath-long'){
  const {packet,index}=loadEdition(), replay=packet.oathReplay;
  need(replay?.edition==='paladin-oath-replay-v1'&&replay.picks.includes(pick)&&arms.includes(arm),'not a selected oath replay arm');
  const sel=packet.selections[pick], fixture=FIXTURES.get(sel.identity), reader='Rogue:5:0:0:0:0';
  if(!fixture||sel.level!==5||sel.family!==0||sel.alternative!==0)
    return {pick,arm,status:'unsupported',reason:'Day effects only bound for original level-5 family 0 alternative 0.'};
  const {spell,pointer,material,channel}=fixture, print=index.print(spell);
  need(print?.pointer===pointer&&print.sha256===replay.spellSha256,'unreviewed day spell print');
  const pinned=k=>{const r=replay.evidence.rules[k];return `${r.source}:${r.path}#${r.pointer}`;};
  const sourceRef='project:paladin-oath-replay-v1';
  let session, pending=null, offer=null, study=null, aid=null, enhancement=null;
  const clock=()=>session?.now??0, zone=id=>session?.position(id).at??(id===C?'vault':'landing');
  const stock=Array.from({length:replay.evidence.stock.count},(_,i)=>({id:`vial-${i+1}`,kind:'plain',zone:'vault',
    uid:replay.evidence.stock.uid,quantityUnit:'vial',sourceRef:pinned('table')}));
  if(material)stock.push({id:'component',kind:'material',holder:C,held:true,componentText:material,sourceRef:print.sourceId});
  const inv=createCastingInventory({actors:[C,R].map(id=>({id,hands:2,canSpeak:true,sourceRef})),items:stock,
    clock,locate:zone,withinReach:({actorId,at})=>zone(actorId)===at,accepts:()=>true});
  const dice=new Dice(41), studyDice=new Dice(1);
  // At the handover both actors are within touching distance. For Misty Step,
  // the reader waits clear of the visible, empty destination square.
  const close=()=>zone(C)===zone(R), able=m=>!m.io.snapshot().state.incapacitated;
  const methods=['observe','investigate','report'];
  const informationAdapters={now:clock,
    quote:({actor,method})=>({ok:actor===R&&!pending,token:offer={actor,method,at:clock()}}),
    pay:({request,token,reservation:r})=>({ok:!!offer&&token.at===offer.at&&request.actor===r.actorId&&
      token.method===r.method&&r.startedAt===token.at,costs:[{method:r.method,action:r.actionId,seconds:r.seconds}]}),
    geometry:({actor,op,recipient})=>({ok:actor===R&&close()&&zone(R)==='landing'&&
      (op==='observe'||op==='investigate'||op==='speech'&&recipient===C),scope:op,senses:['sight']}),
    perceive:({scope})=>({observations:[{...(scope==='observe'?{subject:C,predicate:'identity'}:
      {subject:'water manifest',predicate:'purificationRequested'}),value:true,sense:'sight'}]}),
    skill:({actor,op})=>{
      need(actor===R&&op==='investigate'&&close()&&able(witness),'not the reader at the manifest');
      const {mod,checkFloor,advantage}=witness.io.snapshot().state, skill='Investigation';
      const enhanced=!!enhancement&&clock()<enhancement.until&&carrier.actor.con===spell&&able(carrier);
      const rolls=[studyDice.die(20)];if(enhanced||advantage[skill])rolls.push(studyDice.die(20));
      // Glory's paired arms use the harder manifest; compare within an oath.
      const modifier=mod[skill]-2*witness.actor.exhaust, floor=checkFloor[skill]??1, dc=spell==='Enhance Ability'?12:11;
      const total=Math.max(floor,...rolls)+modifier;
      need(Number.isFinite(total),'missing actual Investigation skill');
      study={rolls,modifier,floor,total,dc,enhanced,passed:total>=dc};
      return {ok:study.passed,source:pinned('Study')};
    },
    communication:({actor,recipient,op})=>({ok:op==='executeSpeech'&&actor===R&&recipient===C&&close()&&
      able(carrier)&&able(witness)&&inv.forActor(R).read().canSpeak})};
  const party=openParty({members:[[C,pick],[R,reader]].map(([id,pick])=>({id,pick,inventory:inv.forActor(id),lastLongRestFinished:null})),
    clock,dice,createInformationState,bindInformation:state=>createInformationResolver({state,adapters:informationAdapters,
      opportunities:methods.map(method=>({id:method,method,label:method,...(method==='report'&&{targets:[C]})}))})});
  const [carrier,witness]=party.actors, a=carrier.actor, w=witness.actor, info=party.information;
  const facts=id=>info.projectDecision(id).facts;
  const meta={edition:party.edition,sourceRef,testRefs:TEST,propose:()=>[]};
  const walkEdge={id:'ramp',from:'vault',to:'landing',feet:125,sourceRef};
  const jumpEdge={id:'span',from:'vault',to:'landing',feet:25,sourceRef};
  const transfer=(edge,mode)=>({kind:'transfer',mode,from:edge.from,to:edge.to,edgeId:edge.id,
    ids:[C],loads:[{id:C,units:1}],capacity:1});
  const legal=()=>able(carrier)&&(spell==='Misty Step'?zone(C)==='vault'&&zone(R)==='landing'&&jumpEdge.feet<=30:
    close()&&zone(C)==='landing'&&able(witness)&&!aid&&!enhancement);
  const grants=carrier.sourceInventory.filter(g=>g.basis==='subclass-always'&&g.resource===spell&&
    g.families.includes('slot')&&g.printRef.sourceId===print.sourceId&&g.evidence.unlockedAt===5);
  const gaps=()=>[...party.gaps].map(s=>JSON.parse(s));
  if(grants.length!==1)return {pick,arm,status:'unsupported',reason:'No unique exact native oath grant.',gaps:gaps()};
  const [grant]=grants, claim={spell,route:'slot',rank:2,grantId:grant.grantId};
  const enumerate=(m,claim)=>m.io.enumerate({actorId:m.id,claim},m.io.snapshot());
  const price=()=>enumerate(carrier,claim).find(q=>q.cost.rank===2);
  const cast={...meta,id:'oath-slot',sourceRef:print.sourceId,precheck:({actorId},d)=>{
    need(actorId===C&&!a.con&&legal()&&Object.keys(claim).every(k=>d.claim?.[k]===claim[k]),'wrong target, geometry or claim');
    const q=price();need(q&&q.cost.channel===channel&&q.cost.duration===TURN,'no legal native oath slot');
    return {channel,duration:TURN,payment:{timing:'start',claim}};
  },begin:ok,resolve:e=>{
    need(e.paid&&legal(),'no paid legal oath action');
    return spell==='Misty Step'?{ok:true,effects:[transfer(jumpEdge,'teleport')]}:{ok:true,apply:true};
  },apply:({actionId})=>{
    if(spell==='Aid'){
      const before=[w.hp,w.p.hp];w.hp+=5;w.p.hp+=5;
      aid={actionId,target:R,before,after:[w.hp,w.p.hp],until:clock()+8*HOUR};
    }else{
      need(a.con===spell,'no native concentration');
      enhancement={actionId,target:R,ability:'Intelligence',until:clock()+HOUR};
    }
  }};
  const walk={...meta,id:'ramp',precheck:({actorId})=>{
    need(actorId===C&&zone(C)==='vault'&&able(carrier)&&a.p.speed>0,'not at ramp start');
    return plain('movement',TURN*Math.ceil(walkEdge.feet/a.p.speed));
  },begin:ok,resolve:()=>({ok:true,effects:[transfer(walkEdge,'movement')]})};
  const message={...meta,id:'manifest',precheck:({actorId},d)=>{
    need(actorId===R&&pending&&pending.method===d.method&&close()&&able(witness),'no local information action reservation');
    return plain();
  },begin:()=>({ok:true,apply:true}),resolve:ok,apply:e=>need(info.charge(pending.handle,{
    actorId:R,method:e.attempt.method,seconds:e.plan.duration,startedAt:e.startedAt,actionId:e.actionId}),'information action not charged')};
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,io:m.io,identity:m.identity,zone:zone(m.id)})),
    sourceSnapshot:party.sourceSnapshot,zones:['vault','landing'].map(id=>({id,sourceRef})),edges:[walkEdge,jumpEdge],
    geometry:{sense:({actorId})=>({at:zone(actorId)})},knowledgeView:facts,
    adapters:[cast,walk,message,...inv.adapters({...meta,timing:()=>plain()})]});
  inv.bindSession(session);
  function advance(seconds){
    const to=clock()+seconds;
    for(const e of [enhancement,aid].filter(x=>x&&!x.expiredAt&&x.until<=to).sort((x,y)=>x.until-y.until)){
      session.advanceTo(e.until);
      if(e===enhancement){if(a.con===spell)a.con='';}
      else{need(w.hp>5&&w.p.hp>5,'Aid expiration outside conscious fixture');w.hp-=5;w.p.hp-=5;}
      e.expiredAt=clock();
    }
    session.advanceTo(to);
  }
  function act(id,d){
    const [quote]=session.quotes(id,d);need(quote,'unavailable '+d.adapterId);
    const actionId=session.start(quote);advance(quote.duration);
    const audit=session.audit().filter(e=>e.actionId===actionId), completion=audit.find(e=>e.type==='completion');
    need(completion,audit.find(e=>e.reason)?.reason??'uncompleted '+d.adapterId);
    const payment=audit.find(e=>e.type==='payment'&&e.accepted);
    return {actionId,at:completion.at,effects:completion.effects,payment:payment?{
      id:payment.id,actionId:payment.actionId,at:payment.at,accepted:payment.accepted,cost:payment.payment.cost}:null};
  }
  function inform(method,args={}){
    const job=info.prepare({actor:R,opportunity:method,args});
    need(job.status==='pending','unavailable '+method+': '+(job.event?.reason??job.event?.gap));
    pending={handle:job.handle,method};const action=act(R,{adapterId:'manifest',method});pending=null;
    const result=info.finish(job.handle,{status:'completed'});need(['resolved','failed'].includes(result.status),'unbound '+method);
    const receipt=method==='report'?info.receive(result):null;
    return {actionId:action.actionId,status:result.status,cost:result.trace.costs,receipt:receipt?.status??null};
  }
  const access=()=>{const s=carrier.access();return {ordinary:[...s.ordinaryPrepared],always:[...s.alwaysPrepared],
    prepared:[...s.prepared],slots:a.slots.slice(),revision:s.revision};};
  const initial=access();
  need(a instanceof Actor&&w instanceof Actor&&a.p.short===sel.profile.short&&a.p.prime===a.p.stat[5]&&
    same(initial.slots,sel.profile.slots)&&a.w===w.w,'wrong original native actors');
  const replacement=carrier.sourceInventory.find(g=>g.basis==='class-list'&&g.resource===swap.add);
  if(!replacement||!initial.ordinary.includes(swap.drop)||initial.prepared.includes(swap.add))
    return {pick,arm,status:'unsupported',reason:'No exact represented Bless replacement by Purify Food and Drink.'};
  const replacementClaim={spell:swap.add,route:'slot',grantId:replacement.grantId};
  need(!enumerate(carrier,replacementClaim).length,'replacement payable before preparation');
  const hp=w.hp;w.hit(6,dice);need(w.hp===hp-6&&able(witness),'invalid conscious patient');
  const take=act(C,{adapterId:'inventory:take',itemId:'vial-1'});
  let castReceipt=null;
  function use(){
    a.round();
    try{
      const before=a.slots.slice(), action=act(C,{adapterId:'oath-slot',claim});
      need(action.payment&&a.slots.every((n,i)=>n===before[i]-Number(i===1)),'no exact native oath debit');
      castReceipt={...action,grant,slotsBefore:before,slotsAfter:a.slots.slice()};
    }finally{a.act=false;a.bonus=false;a.react=false;}
  }
  if(spell==='Misty Step'&&arm!=='reserve-slot')use();
  const walkReceipt=zone(C)==='vault'?act(C,{adapterId:'ramp'}):null;
  if(spell!=='Misty Step'&&arm!=='reserve-slot')use();
  const give=act(C,{adapterId:'inventory:give',itemId:'vial-1',to:R});
  const delivery={takeAction:take.actionId,giveAction:give.actionId,at:give.at,item:inv.inspect('vial-1'),
    patientHP:w.hp,patientMaxHP:w.p.hp,loc:zone(R)};
  need(delivery.item.holder===R&&delivery.loc==='landing','no actual vault-table delivery');
  const observed=inform('observe'), studyAction=inform('investigate'), learned=facts(R).filter(f=>f.predicate==='purificationRequested');
  const report=arm!=='unreported'&&learned.length?inform('report',{to:C,factIds:learned.map(f=>f.id)}):null;
  const received=facts(C).filter(f=>f.predicate==='purificationRequested'&&f.value===true);
  const kind=arm==='short'?'short':'long', beforeRest=access(), restStart=clock();
  party.rests.begin(C,kind);advance(kind==='short'?HOUR:8*HOUR);
  const result=party.rests.apply(party.rests.finish(C).recovery);
  need(result.status==='applied','no actual native recovery');
  const event=result.event, afterRecovery=access();
  const ordinary=afterRecovery.ordinary.map(n=>n===swap.drop?swap.add:n);
  if(kind==='long'&&received.length)carrier.prepare(event,ordinary);
  const after=access(), unlocked=enumerate(carrier,replacementClaim);
  need(same(initial.always,after.always)&&after.ordinary.length===initial.ordinary.length&&
    (unlocked.length>0)===(kind==='long'&&received.length>0)&&!session.assessment().executionFaults.length&&
    party.actors[0].actor===a&&session.ownsActorIO(C,carrier.io)&&session.ownsActorIO(R,witness.io),'lost continuity or wrong preparation');
  return {pick,arm,status:'demonstrated',identity:carrier.identity,selection:carrier.selection,readerSelection:witness.selection,
    initial,cast:castReceipt,walk:walkReceipt,delivery,aid,enhancement,observed,study:{...study,action:studyAction},report,received,
    rest:{start:restStart,event,before:beforeRest,recovered:afterRecovery,after,added:after.ordinary.filter(n=>!initial.ordinary.includes(n)),
      dropped:initial.ordinary.filter(n=>!after.ordinary.includes(n)),nextLegalSlot:unlocked[0]?.cost??null},
    inventoryHistory:inv.history(),gaps:gaps()};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const {address,packet}=loadEdition(),{parent,picks}=packet.oathReplay;
  console.log(JSON.stringify({edition:'paladin-oath-day-v1',child:address,parent,rankEligible:false,
    rows:picks.flatMap(pick=>arms.map(arm=>episode(pick,arm)))}));
}
