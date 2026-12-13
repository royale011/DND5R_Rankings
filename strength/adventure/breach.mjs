// Authority for one bounded episode. Only a seat's view/act belongs to a policy.
import {readFileSync} from 'node:fs';
import {Actor,Dice} from './native.mjs';
import {openParty} from './party_source.mjs';
import {AdventureSession} from './session.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {createCastingInventory,bindCastingActor,bindCastingIO,bindCustodyEventInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {cardContract,windowSeconds} from './breach_contract.mjs';
import {PCs,doctor,mother,witness,foe,C6,basket,home,danger,tepui,hammock,spare,shard,dusk,toBasket,toMonastery,
  startCell,startZone,bays,landing,distance,diameter,inBounds,same,transfer,edge,face,visibleMouth} from './breach_geometry.mjs';

const binding=JSON.parse(readFileSync(new URL('./breach-binding.json',import.meta.url)));
const ref=k=>binding.rules[k].ref.sourceId, fixture='project:3D-silver-tapir-v2';
const testRefs=['tests/adventure_breach.mjs'], contract=cardContract('3D');
const need=(v,msg)=>{if(!v)throw Error(msg);};
const keys=(o,list)=>need(o&&Object.keys(o).every(k=>list.includes(k)),'unbound declaration field');
const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
const main=Object.freeze({channel:'main',duration:0,occupancy:0,payment:null}), move={...main,channel:'movement'};
const yes=()=>({ok:true}), mutate=()=>({ok:true,apply:true}), fail=reason=>({ok:false,reason});
const active=a=>!!a&&a.hp>0&&!a.dead&&!a.incapacitated&&!a.special.incapacitated&&!a.away;
const ids=[...PCs,mother,doctor,witness,foe];

// NPCs need bodies and hands, not PC spell grants. No NPC is a fifth PC.
function npc(id,key,inventory){
  const {hp,ac,speed}=binding.profiles[key];
  const profile={adventureActorId:id,cls:'NPC',hp,ac,speed,gear:new Set(),slots:[]};
  const actor=new Actor(profile,{adventurePrepared:{[id]:{prepared:[],arcanum:[]}},tables:{}},0,0,'original');
  const hand=inventory.forActor(id);
  bindCastingActor(hand,actor);
  const io=Object.freeze({snapshot(){const state={hp:actor.hp,maxHp:hp,dead:actor.dead,incapacitated:!active(actor)};
    return {version:JSON.stringify([state,hand.read().revision]),state};},enumerate:()=>[],commit:()=>false});
  bindCastingIO(hand,actor,io);
  return {id,actor,io,role:'npc',identity:{name:id,profile:ref(key)},zone:startZone(id)};
}

export const openBreach=(options={})=>episode(options,false);
// Conditional C6 ending, AFTER the first-touch energy has been discharged and
// the D5 fragment actually returned. Never entered by closing a travel mouth.
export const openRestoration=(options={})=>episode(options,true);
function episode(options,p2){
  need(binding.criteria===contract.criteriaRevision.id,'inconsistent opening criterion');
  keys(options,p2?['seed']:['seed','deaf','solid','doctorHp','persistentThreat','alternateWell','extendedWindow','wideMember','doctorHandsFull']);
  const {seed=2026,deaf=[],solid=true,doctorHp=binding.profiles.mage.hp,persistentThreat=false,
    alternateWell=false,extendedWindow=false,wideMember=null,doctorHandsFull=false}=options;
  need(Number.isSafeInteger(seed)&&Array.isArray(deaf)&&deaf.every(id=>PCs.includes(id))&&
    [solid,persistentThreat,alternateWell,extendedWindow,doctorHandsFull].every(v=>typeof v==='boolean')&&
    Number.isInteger(doctorHp)&&doctorHp>0&&doctorHp<=binding.profiles.mage.hp&&
    (wideMember===null||PCs.includes(wideMember)),'unreviewed scene condition');
  const deadline=p2?18:dusk+(extendedWindow?8*3600:0)+90, cannotHear=new Set(deaf), dice=new Dice(seed);
  let session,authority,info,hearing=null,requester=null,working=null,streak=null,screen=null,disrupted=false,restored=false;
  const cells=new Map(ids.map(id=>[id,startCell(id)])), spent=new WeakMap(), memory=new Map(ids.map(id=>[id,{seenBack:{}}]));
  const cloths=new Map(), actors=new Map(), drops=new Map(), lifeDue=new Map(), adapters=[];
  const zone=id=>session?.position(id).at??startZone(id), cell=id=>cells.get(id), time=()=>session?.now??0;
  const turn=id=>session?.currentTurn(id), round=()=>Math.floor((time()-dusk)/6);
  const body=id=>actors.get(id)?.actor, able=id=>active(body(id));
  const near=(a,b,ft=5)=>zone(a)===zone(b)&&distance(cell(a),cell(b))<=ft;
  const vacant=(z,p,except)=>!ids.some(id=>id!==except&&zone(id)===z&&same(cell(id),p));
  const items=PCs.map(holder=>({id:`pouch:${holder}`,kind:'component-pouch',holder,sourceRef:fixture}));
  items.push({id:'green-sash',kind:'plain',holder:'Wizard',sourceRef:fixture},
    {id:'spellbook',kind:'spellbook',holder:'Wizard',owner:'Wizard',sourceRef:fixture},
    {id:hammock,kind:'plain',uid:'Hammock of Worlds|JttRC',sourceRef:ref('hammock'),holder:mother,held:true});
  if(alternateWell)items.push({id:spare,kind:'plain',uid:'Well of Many Worlds|XDMG',sourceRef:ref('well'),holder:'Rogue',held:true});
  if(doctorHandsFull)items.push({id:'bulky-bundle',kind:'plain',holder:doctor,hands:2,held:true,sourceRef:fixture});
  if(p2)items.push({id:shard,kind:'plain',holder:'Rogue',held:true,sourceRef:ref('shard')});
  const inventory=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:fixture})),items,clock:time,locate:zone,
    withinReach:({actorId,recipientId,itemId,at})=>recipientId?near(actorId,recipientId):zone(actorId)===at&&cloths.has(itemId)&&distance(cell(actorId),cloths.get(itemId).base)<=5,
    accepts:(to,item)=>item!==hammock||to!==mother});
  const hand=id=>inventory.forActor(id).read();
  for(const id of [hammock,...(alternateWell?[spare]:[])])cloths.set(id,{token:inventory.evidenceIdentity(id),base:landing,portal:null,next:0,openings:0});
  const party=openParty({clock:time,dice,createInformationState,currentTurn:a=>turn(a.p.adventureActorId),
    members:PCs.map((id,i)=>({id,pick:binding.picks[i],inventory:inventory.forActor(id),lastLongRestFinished:null})),
    bindInformation:state=>info=createInformationResolver({state,opportunities:[{id:'account',method:'observe',label:'Hear Yarana'}],adapters:{
      now:time,quote:({actor})=>({ok:actor===hearing?.id,token:{id:hearing?.key}}),
      pay:({request,token,reservation})=>({ok:request.actor===hearing?.id&&token.id===hearing.key&&reservation.id===hearing.key,costs:[]}),
      time:(_r,charge)=>({status:charge({id:hearing.key})?'completed':'denied'}),
      geometry:({actor})=>({ok:actor===hearing?.id&&canHear(actor),scope:C6,senses:['hearing']}),
      perceive:()=>({observations:[{subject:witness,predicate:'erosion-account',value:'Far Realm: Drought Elder, corrupted Sleeping Stone',sense:'hearing'}]})}})});
  for(const rule of Object.values(binding.rules))party.catalog.verifySource(rule.ref);
  const residents=[[doctor,'mage'],[mother,'giant'],[witness,'scout'],[foe,'whistler']].map(([id,k])=>npc(id,k,inventory));
  for(const m of [...party.actors,...residents])actors.set(m.id,m);
  body(doctor).hp=doctorHp;
  // Membership belongs to the individual, not a sash, skill, class or caller-supplied role.
  const members=new Set([body(doctor)]);
  authority=registerOwnTurns({actors:[...actors.values()],clock:time,rests:{state:id=>PCs.includes(id)?party.rests.state(id):{active:false}}});
  const canHear=id=>able(id)&&able(witness)&&hand(witness).canSpeak&&!cannotHear.has(id)&&near(id,witness,10);
  function add(id,sourceRef,fields,precheck,methods){
    adapters.push({id,sourceRef,edition:party.edition,testRefs,propose:()=>[],begin:yes,
      precheck(o,d){keys(d,['adapterId',...fields]);return precheck(o.actorId,d);},...methods});
  }
  const objects=new Map(inventory.adapters({edition:party.edition,sourceRef:binding.turns.rules.yourTurn.sourceId,testRefs,timing:()=>main}).map(a=>[a.id,a]));
  const objectOp=(op,ctx,args)=>objects.get('inventory:'+op).apply({...ctx,attempt:args});
  const held=(id,item)=>{const x=inventory.inspect(item);return x?.alive&&x.held&&x.holder===id;};
  const heard=id=>info.projectDecision(id).facts.some(f=>f.subject===witness&&f.predicate==='erosion-account');
  add('listen',ref('testimony'),[],id=>{need(PCs.includes(id)&&zone(id)===C6&&near(id,witness,10),'no local witness');return main;},{
    observes:['identified'],resolve:({actorId:id})=>canHear(id)?{ok:true,apply:true,effects:[observed('investigation','identified','erosion-source')]}:yes(),
    apply({actorId:id,actionId:key}){hearing={id,key};try{
      const r=info.resolve({actor:id,opportunity:'account',args:{}});need(r.status==='resolved'&&heard(id),'account not learned');
    }finally{hearing=null;}}
  });
  add('journey',ref('road'),['to'],(id,{to})=>{
    need(!p2&&PCs.includes(id)&&turn(id)&&!body(id).exhaust&&body(id).p.speed>=30,'gap: no ordinary guide-paced departure');
    const first=zone(id)===C6&&to===basket;
    need(first||zone(id)===basket&&to===home,'not a bound guided route');
    return {channel:'exclusive',duration:first?toBasket:toMonastery,payment:null};
  },{resolve:({actorId:id,attempt:{to}})=>vacant(to,bays[id],id)?{ok:true,apply:true,effects:[transfer(id,zone(id),to)]}:fail('receiving bay occupied'),
    apply({actorId:id}){cells.set(id,bays[id]);}});
  add('ask-gift',ref('gift'),[],id=>{need(PCs.includes(id)&&near(id,mother)&&hand(id).canSpeak&&able(mother),'no hearing with the Dawn Mother');return main;},
    {resolve:mutate,apply:({actorId})=>{requester=actorId;}});
  add('give',ref('gift'),['itemId','to'],(id,d)=>{
    need(d.itemId===hammock&&held(id,hammock)&&(!working||id!==doctor)&&
      (id===mother?d.to===requester:PCs.includes(id)&&d.to===doctor),'no agreed physical handoff');
    return objects.get('inventory:give').precheck({actorId:id,now:time()},d);
  },{resolve:mutate,apply(ctx){objectOp('give',ctx,ctx.attempt);}});
  const remaining=id=>turn(id)?Math.max(0,body(id).p.speed-5*body(id).exhaust-(spent.get(turn(id))??0)):0;
  const walking=id=>need(turn(id)&&remaining(id)>=5&&!body(id).away&&!(id===doctor&&working),'movement unavailable');
  function walkCost(id){spent.set(turn(id),(spent.get(turn(id))??0)+5);}
  add('step',fixture,['to'],(id,{to})=>{
    walking(id);need(inBounds(to)&&distance(cell(id),to)===5&&vacant(zone(id),to,id),'not a vacant adjacent square');return move;
  },{resolve:mutate,apply({actorId:id,attempt:{to}}){walkCost(id);cells.set(id,to);}});

  function physical(item){
    const c=cloths.get(item),x=inventory.inspect(item);
    need(c&&c.token.verify(session,c.token,true)&&x.alive&&x.quantity===1&&x.sourceRef===c.token.sourceRef,'unbound cloth instance');return c;
  }
  function canPlace(id,item,to){
    const c=physical(item),z=zone(id),base=face(item,z);
    return able(id)&&held(id,item)&&!c.portal&&distance(cell(id),base)<=5&&vacant(z,base,id)&&
      (item===hammock?members.has(body(id))&&z===home&&solid&&[danger,tepui].includes(to):
        z===danger&&to===home); // DM destination of the optional second physical Well
  }
  function opened(ctx,item,to,protectedOpen){
    const c=physical(item);
    if(!canPlace(ctx.actorId,item,to)||time()<c.next)return fail('cloth, solid deployment site or reuse interval unavailable');
    const hours=dice.die(8),taskMouth=item===hammock&&to===danger;
    return {ok:true,apply:true,payload:{item,to,hours},information:[{item,to,hours,diameterFt:diameter,sourceRef:ref('well')}],
      effects:taskMouth?[observed('rift','passage','opened'),...(protectedOpen?[observed('opener','ritual','completed-under-protection')]:[])]:[]};
  }
  function install(ctx,{item,to,hours}){
    const c=physical(item),from=zone(ctx.actorId);objectOp('drop',ctx,{itemId:item});
    c.base=face(item,from);c.portal={from,to,opened:time()};c.next=time()+hours*3600;c.openings++;
    if(item===hammock)memory.get(ctx.actorId).hasOpened=true;
  }
  const inRiteWindow=()=>time()>=dusk&&time()<dusk+windowSeconds;
  const threatHere=()=>inRiteWindow()&&able(foe)&&near(foe,doctor,10);
  add('screen',fixture,[],id=>{need(PCs.includes(id)&&near(id,doctor)&&near(id,foe,10)&&threatHere(),'no local threat to draw');return main;},
    {resolve:mutate,apply:({actorId:id})=>{screen={id,round:round()};}});
  add('dance',ref('dance'),['to'],(id,{to})=>{
    need(inRiteWindow()&&(time()-dusk)%6===0&&!working&&canPlace(id,hammock,to),'no qualified deployment this round');
    return {...main,duration:6,occupancy:6,onInterrupt:true};
  },{observes:['ritual','passage'],begin:mutate,interrupt:mutate,
    resolve(ctx){const to=ctx.attempt.to;
      if(!canPlace(ctx.actorId,hammock,to))return {...mutate(),payload:{abandoned:true}};
      return working.count===3?opened(ctx,hammock,to,working.guarded===3):mutate();},
    apply(ctx,d){
      if(ctx.phase==='begin'){
        const previous=streak?.end===time()&&streak.to===ctx.attempt.to?streak:null;
        working={count:(previous?.count??0)+1,guarded:previous?.guarded??0,to:ctx.attempt.to};return;
      }
      if(ctx.phase==='interrupt'||d.payload?.abandoned){working=null;streak=null;return;}
      if(d.payload){install(ctx,d.payload);streak=null;}else streak={...working,end:time()};working=null;
    }});
  add('unfold',ref('well'),['itemId','to'],(id,{itemId,to})=>{
    need(canPlace(id,itemId,to)&&(itemId===spare||physical(itemId).openings>0||to===tepui),'use the arranged dusk rite for the first D1 trip');return main;
  },{observes:['passage'],resolve:ctx=>opened(ctx,ctx.attempt.itemId,ctx.attempt.to,false),apply:(ctx,d)=>install(ctx,d.payload)});
  function canFold(id,item){const c=physical(item),x=inventory.inspect(item);
    return !!c.portal&&x.holder===null&&x.zone===zone(id)&&x.zone===c.portal.from&&distance(cell(id),c.base)<=5&&hand(id).freeHand&&
      (item!==hammock||members.has(body(id)));}
  add('fold',ref('well'),['itemId'],(id,{itemId})=>{need(canFold(id,itemId),'not a reachable open cloth for these hands/user');return main;},{
    observes:['passage'],resolve({actorId:id,attempt:{itemId}}){if(!canFold(id,itemId))return fail('no longer foldable');
      return {ok:true,apply:true,effects:itemId===hammock&&physical(itemId).portal.to===danger?[observed('rift','passage','sealed')]:[]};},
    apply(ctx){const {itemId}=ctx.attempt;objectOp('take',ctx,{itemId});physical(itemId).portal=null;}
  });
  add('cross',ref('D1'),['itemId'],(id,{itemId})=>{
    walking(id);need(PCs.includes(id)&&visibleMouth(physical(itemId).portal,zone(id),cell(id),itemId)&&(id===wideMember?7:5)<=diameter,'no passable local aperture');return move;
  },{observes:['evacuation'],resolve({actorId:id,attempt:{itemId}}){const {from,to}=physical(itemId).portal,z=zone(id),dest=z===from?to:from;
    if(!vacant(dest,face(itemId,dest),id))return fail('occupied receiving square');
    return {ok:true,apply:true,payload:{dest},effects:[transfer(id,z,dest,'teleport'),...(dest===danger?[observed(id,'evacuation','entered-danger')]:[])]};},
    apply({actorId:id,attempt:{itemId}},d){const {dest}=d.payload,p=face(itemId,dest);walkCost(id);cells.set(id,p);
      const m=memory.get(id);if(dest===danger){m.visited=true;m.arrivedRound=round();}
      // Direct witnesses only; no sight or sound projected across a closed mouth.
      if(able(doctor)&&zone(doctor)===home&&distance(cell(doctor),face(itemId,home))<=10){const seen=memory.get(doctor).seenBack;
        if(dest===home)seen[id]=round();else if(zone(id)===home)delete seen[id];}
    }});
  function harm(id,damage){const a=body(id);a.hit(damage,dice);
    if(a.hp===0){drops.get(id).apply();if(!a.dead)lifeDue.set(id,time()-time()%6+6);}}
  add('swipe',ref('whistler'),[],id=>{need(id===foe&&able(id)&&threatHere(),'no whistler in reach');return main;},{
    resolve(){const guard=screen?.round===round()&&able(screen.id)&&near(screen.id,doctor)&&near(screen.id,foe,10)?screen.id:null;
      const target=guard??doctor,face=dice.die(20),hit=face===20||face!==1&&face+8>=body(target).p.ac;
      const damage=hit?dice.sum(face===20?4:2,10)+4:0;
      return {ok:true,apply:true,payload:{target,damage},information:[{sourceRef:ref('whistler'),target,face,hit,damage}]};},
    apply(ctx,d){const {target,damage}=d.payload;if(damage)harm(target,damage);
      if(working&&target!==doctor)working.guarded++;
      if(working&&target===doctor&&damage>0)disrupted=true;
    }});
  if(p2)add('restore-fragment',ref('ending'),[],id=>{
    need(!restored&&held(id,shard)&&zone(id)===C6&&distance(cell(id),landing)<=5,'not holding the returned fragment at C6');return main;
  },{observes:['restoration'],resolve({actorId:id}){const roll=dice.die(20),saved=roll+body(id).p.save[4]>=20,raw=dice.sum(12,6);
    return {ok:true,apply:true,payload:{damage:saved?Math.floor(raw/2):raw},information:[{roll,raw,saved,sourceRef:ref('stone')}],
      effects:[observed(shard,'restoration','rejoined-at-C6')]};},
    apply(ctx,d){objectOp('drop',ctx,{itemId:shard});restored=true;harm(ctx.actorId,d.payload.damage);}});
  const life={id:'life',sourceRef:ref('zeroHp'),edition:party.edition,testRefs,propose:()=>[],world:mutate,
    apply({attempt:{id}}){const a=body(id);lifeDue.delete(id);if(a.dead||a.hp>0)return;
      if(a.stable){a.hp=1;a.stable=false;return;}a.deathSave(dice);
      if(a.stable){a.failures=a.successes=0;lifeDue.set(id,time()+dice.die(4)*3600);}
      else if(!a.dead&&!a.hp)lifeDue.set(id,time()+6);
    }};
  const entry={id:'entry',sourceRef:fixture,edition:party.edition,testRefs,propose:()=>[],observes:['passage','ritual','evacuation','identified'],
    world:()=>({ok:true,effects:[observed('rift','passage','folded-unused'),observed('opener','ritual','not-started'),
      observed('investigation','identified','not-learned'),...PCs.map(id=>observed(id,'evacuation','not-entered'))]})};
  function sense({actorId:id}){
    if(!able(id))return {awake:false};
    const m=memory.get(id),z=zone(id);
    return {awake:true,zone:z,cell:cell(id),round:round(),mainReady:authority.actionAllowed(id,main),movement:remaining(id),
      people:ids.filter(k=>near(id,k,10)),held:hand(id).held.map(x=>x.id),requester:z===basket?requester:null,
      portal:visibleMouth(cloths.get(hammock).portal,z,cell(id),hammock),riteWindow:inRiteWindow(),threat:near(id,foe,10)&&threatHere(),
      hasOpened:!!m.hasOpened,visited:!!m.visited,arrivedRound:m.arrivedRound??null,seenBack:{...m.seenBack}};
  }
  session=new AdventureSession({actors:[...party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:C6})),...residents],
    sourceSnapshot:party.sourceSnapshot,adapters:[...adapters,entry,life],turnAuthority:authority,
    evidenceIdentities:[...cloths.values()].map(c=>c.token).concat(p2?[inventory.evidenceIdentity(shard)]:[]),geometry:{sense},knowledgeView:id=>info.projectDecision(id).facts,
    zones:[C6,basket,home,danger,tepui].map(id=>({id,sourceRef:ref(id===danger?'D1':'chapter')})),
    edges:[[C6,basket],[basket,home]].map(([from,to])=>({id:edge(from,to),from,to,sourceRef:ref('road')})),
    briefing:{purpose:p2?'Restore the recovered shard at C6.':'Aid threatened Atagua; obtain the cloth, escort a visit and return together.',dusk,roster:PCs},
    verification:{sourceRef:fixture,groups:{'danger-team':PCs},times:{'ritual-origin':dusk,'opening-cutoff':dusk+windowSeconds+1}},deadline:{at:deadline,sourceRef:fixture},
    worldEvents:[{at:0,adapterId:'entry',sourceRef:fixture}]});
  inventory.bindSession(session);
  for(const {id,actor} of actors.values())drops.set(id,bindCustodyEventInventory({actor,session,inventory:inventory.forActor(id),assess(c){
    need(c.actor===actor&&actor.hp===0&&c.held.every(x=>!x.shield),'unbound loss of grip');
    for(const x of c.held)if(cloths.has(x.id))cloths.get(x.id).base=cell(id);
    return {status:'drop',cause:'ordinary-zero-hp',ids:c.held.map(x=>x.id),retainedIds:[],sourceRefs:[ref('zeroHp'),ref('unconscious')]};
  }}));
  function act(id,d){need(adapters.some(a=>a.id===d.adapterId)&&(d.adapterId!=='swipe'||id===foe),'not a seat action');
    const [q]=session.quotes(id,d);need(q,'no unspent own action window');const key=session.start(q);session.advanceTo(time());
    const e=session.audit().findLast(e=>e.actionId===key);
    need(!session.assessment().executionFaults.length,'scene fault: '+e.reason);
    return {key,status:e.type,due:e.due,reason:e.reason??null};}
  function windows(at,who){for(const actorId of who)if(at<deadline&&session.lastOwnTurn(actorId)?.at!==at)
    session.scheduleOwnTurn({at,actorId,sourceRef:binding.turns.rules.yourTurn.sourceId});}
  const strikeTimes=Array.from({length:6},(_,i)=>dusk+3+i*6);
  function advance(to){need(Number.isSafeInteger(to)&&to>=time()&&to<=deadline,'outside episode clock');
    for(;;){const t=Math.min(to,...lifeDue.values(),...strikeTimes.filter(t=>t>time()));
      for(const [id,at] of lifeDue)if(at===t&&t<deadline)session.schedule({at:t,adapterId:'life',sourceRef:ref('zeroHp'),id});
      if(strikeTimes.includes(t)&&t>time()){
        windows(t,[foe]);session.advanceTo(t);
        if(able(doctor)&&threatHere()&&(working||persistentThreat&&physical(hammock).portal))act(foe,{adapterId:'swipe'});
        if(disrupted){session.interrupt(doctor,'lost the arrangement under a psychic swipe',fixture);disrupted=false;}
      }else{if(t===to&&t%6===0)windows(t,ids.filter(id=>id!==foe));session.advanceTo(t);}
      if(t===to)break;
    }
    need(!session.assessment().executionFaults.length,'execution fault: '+JSON.stringify(session.assessment().executionFaults));return time();}
  advance(0);
  const seats=new Map(ids.filter(id=>id!==foe).map(id=>[id,Object.freeze({view:()=>session.view(id).observation,act:d=>act(id,d)})]));
  return Object.freeze({party,inventory,advance,deadline,seat:id=>{need(seats.has(id),'unknown seat');return seats.get(id);},
    authority:{session,actors},report:()=>({objectives:p2?null:evaluateObjectives(session,contract),rankEligible:false,regionalCure:restored,
      passages:[...cloths].map(([id,c])=>({id,portal:structuredClone(c.portal),openings:c.openings,next:c.next})),
      positions:Object.fromEntries(ids.map(id=>[id,{zone:zone(id),cell:[...cell(id)]}]))})});
}
