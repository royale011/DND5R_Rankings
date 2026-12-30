// Addressed 1A local route. All output is conditional on the stated escort and
// equipment budget; no full adventure-day, all-class or ranking certification.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {openPartyBattle} from './party_battle.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {cardContracts} from './card_contracts.mjs';
import {ableView,chooseAction,chooseHealing,chooseRecovery} from './ambush_policy.mjs';
import {REF,TEST,need,able,obs,picks,selected,item,ref,transfer,health} from './ambush_turns.mjs';
import {bearerIds,bearerCount,checkLitter,litterLb,litterCp,wageCp} from './ambush_transport.mjs';
const root=new URL('../',import.meta.url),edition=basename(fileURLToPath(root));
const read=n=>readFileSync(new URL(n,root)),sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=read('manifest.json');need(sha(manifest)===edition,'wrong 1A address');
for(const [p,d] of Object.entries(JSON.parse(manifest)))need(sha(read(p))===d,'changed 1A member '+p);
const H=3600,END=24*H;
export const times=Object.freeze({horizon:END});
const ids=Object.freeze(['wizard','cleric','warlock','rogue']);
const yes=x=>x?[{}]:[],ok=(effects=[],information=[])=>({ok:true,effects,information});
const apply=(effects=[],payload=null,information=[])=>({ok:true,effects,payload,information,apply:true});
const no=reason=>({ok:false,reason});
const limits=Object.freeze([
  'PaBTSO road four MM (2014) Goblins and H6 five MM Goblins + two MM Goblin Bosses. The living road fugitive actually reaches H6; no replacement by XMM or LMoP.',
  'The five-mile trail traps and H1-H5 have been secured by a separate local escort. H8 is not visited: its Bugbear, two Goblins, Wolf, cover, fire pit and chimney are not executed. This conditional route does not clear the chapter.',
  'Two cargo wagons are the project task, not the printed one-wagon hook. Separate loan wagons, Draft Horses (not printed oxen), Commoner drivers and optional Commoner litter bearers are scenario resources with a disclosed budget.',
  'Authored flat road and stepped H6 geometry, visible melee approaches, no outside interference on the cleared return corridor. Road surprise uses XPHB disadvantage on initiative. This opening has the ambushers reveal themselves as initiative starts; their melee approaches and attacks still use their own turns.',
  'Each Boss has two carried Javelins in this authored setup and then uses its Scimitar; the stat block does not prescribe ammunition count. Yeemik judges the party to be winning after two den Goblins fall, an explicit referee tactic, not a printed threshold.',
  'Bound native four-class level-1 or level-2 T1 team. Level 2 is a conditional T1 variant, not the printed level-1 start or an automatic level gained mid-run. Optional mastery, invocation and other unchosen tactics are not a complete strategy census.',
  'The demonstrated H6 route refuses the hostage threat, continues the actual battle, and uses actual healing or kit stabilization. Negotiation, Klarg-head delivery, ransom and alternative control/distraction tactics remain outside this route.',
  'Character death saves and stable recovery apply to Sildar by referee choice. The rigid litter divides its load between two actual bearers. The optional escort route needs a willing, ambulatory Sildar, not PC Strength inferred from modifiers.',
  'One protected short rest and at most eight hours of foot travel. A 24-hour result horizon is a project observation window, not a printed deadline. Regression seeds are mechanism examples, not success-rate evidence.',
]);

export function openAmbush({level=1,seed=1,source='verified',secondDelay=0,secondSeconds=90,bearers=true,
  guideWeight=175,policy='refuse',returnMode='litter',...extra}={}){
  need(!Object.keys(extra).length&&[1,2].includes(level)&&['verified','unseen'].includes(source)&&
    Number.isSafeInteger(secondDelay)&&secondDelay>=0&&Number.isSafeInteger(secondSeconds)&&secondSeconds>=60&&
    [true,false,'injured'].includes(bearers)&&['litter','adaptive'].includes(returnMode)&&
    Number.isSafeInteger(guideWeight)&&guideWeight>0&&['refuse','parley'].includes(policy),'unbound 1A options');
  const adaptive=returnMode==='adaptive',hired=bearerCount(bearers);
  let h,s,npc,light=0,travel=null,inspected=false,tracked=false,rested=false,serial=0,pendingRoom=null,unresolvedPosition=false;
  const stock={arrows:20,kit:10},gaps=[],queue=[],queued=new Set();
  const carts=[1,2].map(i=>({id:'cart'+i,driver:'driver'+i,horse:'horse'+i,state:'waiting',depart:null,due:null,arrived:null,
    seconds:i===1?60:secondSeconds,delay:i===1?0:secondDelay,cargo:'intact'}));
  const entities=carts.flatMap(c=>[{id:c.id,kind:'passenger',zone:'approach'},{id:c.id+'-cargo',kind:'item',holder:c.id}]);
  const loans=[],kits=new Map();
  const lend=(id,name,entityId=name)=>{const q=item(name);entities.push({id:entityId,kind:'item',holder:id});
    loans.push({entityId,holder:id,name,sourceRef:q.sourceRef,replacementCp:q.cp,lb:q.lb});return entityId;};
  for(const [i,pick] of picks[level].entries()){
    const q=selected(pick),id=ids[i],kit={};
    if(q.armor)kit.armor=lend(id,q.armor,id+'-armor');
    if(q.shield)kit.shield=lend(id,'Shield');
    if(i<=1)kit.pouch=lend(id,'Component Pouch',id+'-pouch');
    if(i===0)entities.push({id:'spellbook',kind:'item',holder:id});
    if(i===3)for(const name of ['Shortbow','Rapier','Arrows (20)',"Healer's Kit"])lend(id,name);
    kits.set(id,kit);
  }
  if(hired)entities.push({id:'litter',kind:'item',holder:bearerIds[0]});
  const held=id=>s?s.position(id).holder:entities.find(x=>x.id===id)?.holder;
  const position=id=>s?.position(id);
  const at=id=>s.position(id).at,actor=id=>h.party.actors.find(m=>m.id===id)?.actor;
  const missing=(reason,part='guide',sourceRef=REF)=>{if(!gaps.some(g=>g.reason===reason))gaps.push({reason,part,sourceRef});};
  const roomCleared=()=>npc.status().h6.finished&&!npc.status().h6.lost&&npc.status().active.length===0;
  const roadClear=()=>npc.status().road.finished&&!npc.status().road.lost;
  const schedule=(id,t,payload={})=>{const key=`1a-${++serial}`;queue.push({adapterId:id,at:t,key,payload});};
  const pending=new Map(),adapters=[];
  const meta=(id,k,observes=[])=>({id,sourceRef:k.startsWith('project:')?k:ref(k),edition,testRefs:TEST,observes,propose:()=>[]});
  function action(id,k,propose,resolve,{duration=()=>6,channel='main',onApply,payment=null,begin}={}){
    adapters.push({...meta(id,k),propose,precheck(o,d){const {adapterId,...args}=d;
      need(propose(o).some(x=>equal(x,args)),'not a locally known 1A action');
      return payment?payment(o,d):{channel,duration:duration(o,d),payment:null,onInterrupt:!!begin};},
      begin:begin??(()=>ok()),resolve,...(onApply&&{apply:onApply}),
      ...(begin&&{interrupt:ctx=>apply([], {endTravel:true,interrupted:ctx.now>ctx.startedAt})})});
  }
  function world(id,k,resolve,onApply,observes=[]){
    adapters.push({...meta(id,k,observes),world(ctx){const q=pending.get(ctx.attempt.key);
      need(q&&pending.delete(ctx.attempt.key),'foreign 1A world event');return resolve(ctx,q.payload);},...(onApply&&{apply:onApply})});
  }
  function spell(o,name){
    const m=h.party.actors.find(m=>m.id===o.actorId),family=name==='Light'?'cantrip':'slot';
    for(const g of m.sourceInventory.filter(x=>x.resource===name&&x.families.includes(family))){
      const claim={spell:name,route:family,grantId:g.grantId};
      const [q]=m.io.enumerate({actorId:m.id,claim},m.io.snapshot());if(q)return {...claim,rank:q.cost.rank};
    }return null;
  }
  function deferredHealing(o,name){
    // A concrete, source-owned intention for the next actual exploration turn.
    // Neither observing it nor requesting a quote resets an Actor. Payment is
    // still refused until start() schedules and executes that legal own turn.
    if(!['Cure Wounds','Healing Word'].includes(name)||s.currentTurn(o.actorId))return null;
    const m=h.party.actors.find(m=>m.id===o.actorId),st=o.own.state,a=m.access();
    if(m.identity!=='Cleric'||![1,2].includes(st.level)||st.hp<=0||st.dead||st.incapacitated||st.rageOn||
      !(st.slotTurn||name==='Healing Word'&&!st.bonus)||st.inventory.canSpeak!==true||
      name==='Cure Wounds'&&st.inventory.freeHand!==true||!equal(new Set(st.prepared),new Set(a.prepared))||
      !a.classListPrepared.includes(name))return null;
    const rank=st.slots.findIndex(n=>n>0)+1;if(!rank)return null;
    const g=m.sourceInventory.find(g=>g.resource===name&&g.handler==='native-casting-transaction'&&g.basis==='class-list'&&
      g.families.includes('slot')&&a.grants.some(x=>x.id===g.grantId&&x.route==='prepared'&&x.acquisition==='class-list'));
    return g?{spell:name,route:'slot',grantId:g.grantId,rank}:null;
  }
  const planSpell=(o,name)=>{const m=h.party.actors.find(m=>m.id===o.actorId),now=spell(o,name),claim=need(now??deferredHealing(o,name),'no source payment');
    const [q]=m.io.enumerate({actorId:m.id,claim},m.io.snapshot());
    if(q){need(q.cost.duration===6,'unbound cast duration');return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim}};}
    need(!now&&['Cure Wounds','Healing Word'].includes(name),'unexpected payment change while forming plan');
    // An unfunded plan can be inspected, but Session.quotes returns no ticket:
    // the real IO and own-turn authority must both permit it before execution.
    return {channel:name==='Healing Word'?'bonus':'main',duration:6,payment:{timing:'start',claim}};
  };
  action('light','Light',o=>yes(spell(o,'Light')&&!travel),ctx=>ctx.paid?apply([],null,[{sourceRef:ref('Light'),target:'cleric-pouch',until:ctx.now+H}]):no('unpaid light'),
    {payment:o=>planSpell(o,'Light'),onApply:ctx=>{light=ctx.now+H;}});
  for(const [id,name,sides,touch] of [['heal','Healing Word',4,false],['cure-wounds','Cure Wounds',8,true]]){
    action(id,name,o=>spell(o,name)||deferredHealing(o,name)?o.visible.patients.filter(target=>!touch||npc.adjacent(o.actorId,target)).map(target=>({target})):[],ctx=>{
      const target=ctx.attempt.target==='guide'?npc.guide:actor(ctx.attempt.target);
      if(!target||target.dead||at(ctx.attempt.target)!==at(ctx.actorId)||touch&&!npc.adjacent(ctx.actorId,ctx.attempt.target))
        return no(touch?'patient no longer within actual touch':'patient no longer visible/in range');
      need(ctx.paid,'unpaid heal');const m=h.party.actors.find(m=>m.id===ctx.actorId),rank=ctx.plan.payment.claim.rank;
      const faces=Array.from({length:2*rank},()=>h.day.rd[ids.indexOf(ctx.actorId)].die(sides));
      const points=faces.reduce((a,b)=>a+b,0)+m.actor.p.prime;
      return apply([], {target:ctx.attempt.target,points},[{sourceRef:ref(name),spell:name,rank,faces,sides,modifier:m.actor.p.prime,points,
        range:touch?'touch':60,...(touch&&{reach:5})}]);
    },{payment:o=>planSpell(o,name),onApply:(ctx,{payload})=>{
      npc.heal(payload.target,payload.points,ctx.now);npc.trackLife(ctx.now);
    }});
  }
  action('first-aid','life',o=>o.visible.knocked.filter(id=>id!==o.actorId&&npc.adjacent(o.actorId,id)).map(target=>({target})),ctx=>{
    const target=ctx.attempt.target;
    if(!npc.knockout(target)||actor(target).dead||at(target)!==at(ctx.actorId)||!npc.adjacent(ctx.actorId,target))return no('KO patient no longer reachable');
    const modifier=actor(ctx.actorId).p.mod.Medicine;need(Number.isFinite(modifier),'unbound Medicine modifier');
    const face=h.day.rd[ids.indexOf(ctx.actorId)].die(20),passed=face+modifier>=10;
    return apply([], {target,passed},[{sourceRef:ref('life'),target,face,modifier,dc:10,passed,reach:5}]);
  },{onApply:(ctx,{payload})=>{if(payload.passed)npc.endKnockout(payload.target,ctx.now,'successful-first-aid');}});
  const objectUse=new Map();
  action('retrieve-weapon','turn',o=>{
    const turn=s.currentTurn(o.actorId);
    return turn&&objectUse.get(o.actorId)===turn.id?[]:o.visible.looseWeapons.map(weapon=>({weapon}));
  },ctx=>{
    const turn=s.currentTurn(ctx.actorId),weapon=ctx.attempt.weapon,zone=at(ctx.actorId);
    if(!turn||objectUse.get(ctx.actorId)===turn.id||!npc.pickups(ctx.actorId,zone).includes(weapon))return no('no local unused object interaction');
    return apply([{kind:'custody',entityId:weapon,fromHolder:null,toHolder:ctx.actorId,at:zone}],{turn:turn.id},
      [{sourceRef:ref('turn'),weapon,objectInteraction:1,reach:5}]);
  },{channel:'free',duration:()=>0,onApply:(ctx,{payload})=>{objectUse.set(ctx.actorId,payload.turn);}});
  action('inspect-road','road',o=>yes(o.visible.at==='junction'&&!inspected),()=>apply(),{onApply:ctx=>{inspected=true;pendingRoom={room:'road',at:ctx.now};}});
  action('inspect-trail','trail',o=>yes(o.visible.at==='junction'&&o.visible.roadSafe&&!tracked),()=>apply([],null,[{sourceRef:ref('trail'),distanceMiles:5,route:'escorted-cleared-trail'}]),
    {onApply:()=>{tracked=true;}});
  action('send-cart','driving',o=>o.visible.at==='junction'&&o.visible.roadSafe?o.visible.carts.filter(c=>c.state==='waiting').map(c=>({cart:c.id})):[],ctx=>{
    const c=carts.find(c=>c.id===ctx.attempt.cart);
    if(!c||c.state!=='waiting'||!roadClear())return no('road still contested or duplicate cart');
    return apply([], {cart:c.id});
  },{onApply:(ctx,{payload})=>{const c=carts.find(c=>c.id===payload.cart);c.state='ordered';c.depart=ctx.now+c.delay;
    schedule('cart-depart',c.depart,{cart:c.id});}});
  world('cart-depart','driving',(ctx,{cart})=>{
    const c=carts.find(c=>c.id===cart),crew=npc.support.filter(a=>[c.driver,c.horse].includes(a.id));
    if(!roadClear()||c.state!=='ordered'||crew.some(a=>!able(a))||[cart,c.driver,c.horse].some(id=>at(id)!=='approach'))return no('cart driver/horse/road unavailable');
    return apply([], {cart},[{sourceRef:ref('draw'),vehicle:cart,driver:c.driver,horse:c.horse,feet:300,seconds:c.seconds,
      loadLb:780,capacityLb:2700,vehicleLb:400,cargoLb:200,driverLb:180}]);
  },(ctx,{payload})=>{const c=carts.find(c=>c.id===payload.cart);c.state='in-transit';c.depart=ctx.now;c.due=ctx.now+c.seconds;
    schedule('cart-arrive',c.due,{cart:c.id});});
  world('cart-arrive','draw',(ctx,{cart})=>{
    const c=carts.find(c=>c.id===cart),crew=npc.support.filter(a=>[c.driver,c.horse].includes(a.id));
    if(c.state!=='in-transit'||c.due!==ctx.now||!roadClear()||crew.some(a=>!able(a))||c.cargo!=='intact')return no('cart did not complete safe crossing');
    const weight=id=>id===cart?400:id===cart+'-cargo'?200:id===c.driver?180:0;
    return apply([transfer('approach','past-junction',[cart,c.driver,c.horse],ctx.positions,weight,2700),obs(cart,'cargo','intact')],{cart},
      [{sourceRef:ref('draw'),cart,depart:c.depart,elapsed:ctx.now-c.depart,feet:300,loadLb:780,capacityLb:2700}]);
  },(ctx,{payload})=>{const c=carts.find(c=>c.id===payload.cart);c.arrived=ctx.now;c.state='arrived';npc.relocated('past-junction',[c.driver,c.horse]);},['cargo']);
  world('runner-arrives','trail',(ctx,{id})=>{
    const r=npc.runners().find(r=>r.id===id);if(!r||r.arrivalAt!==ctx.now)return no('runner already accounted for');
    return apply([transfer('trail','h6',[id],ctx.positions)],{id},[{sourceRef:ref('trail'),feet:5*5280,seconds:6000,hp:r.e.hp}]);
  },(_,{payload})=>{npc.arriveRunner(payload.id);});
  world('life','life',()=>apply([],null,[{sourceRef:ref('life'),...npc.lifeReadings()}]),ctx=>{npc.recover(ctx.now,s.nativeActive);});
  world('initial','road',()=>ok(carts.map(c=>obs(c.id,'cargo','intact'))),undefined,['cargo']);
  const edges=[['approach','junction',30],['approach','past-junction',300],['junction','trail',60],['trail','h6',5*5280],
    ['junction','threshold',5*5280],['threshold','h6',40],['h6','threshold',40],['threshold','junction',5*5280],['junction','village',12*5280]]
    .map(([from,to,feet])=>({id:from+'>'+to,from,to,feet,sourceRef:REF}));
  function destinations(o){const z=o.visible.at;
    if(travel||unresolvedPosition)return [];
    if(z==='approach')return [{to:'junction'}];
    if(z==='junction')return [...(tracked&&!npc.status().h6.started?[{to:'threshold'}]:[]),...(npc.guide.rescuedAt!==null?[{to:'village'}]:[])];
    if(z==='threshold')return [...(!npc.status().h6.started&&light>s.now?[{to:'h6'}]:[]),...(npc.guide.rescuedAt!==null?[{to:'junction'}]:[])];
    return z==='h6'&&roomCleared()&&npc.guide.rescuedAt!==null?[{to:'threshold'}]:[];
  }
  const porters=()=>npc.support.filter(a=>bearerIds.includes(a.id));
  const litterCheck=zone=>checkLitter(porters(),guideWeight,{able,at,held,zone});
  const canWalk=g=>able(g)&&!g.bound;
  const walkingSpeed=()=>npc.guide.m.speed;
  function journey(from,to){
    const mode=npc.guide.rescuedAt===null?null:npc.guide.transport;
    const followers=to==='h6'?[]:porters().filter(a=>at(a.id)===from&&able(a));
    const roster=[...ids,...followers.map(a=>a.id),...(mode?['guide']:[])];
    const legs=to==='h6'?ids.map(id=>({id,feet:npc.entryFeet(id)})):
      from==='h6'?roster.map(id=>({id,feet:npc.exitFeet(id)})):[];
    const feet=legs.length?Math.max(...legs.map(l=>l.feet)):edges.find(e=>e.from===from&&e.to===to).feet;
    const speed=Math.min(...ids.map(id=>actor(id).p.speed),...followers.map(a=>a.m.speed),
      ...(mode==='escort'?[walkingSpeed()]:[]));
    const seconds=to==='village'?4*H:feet===5*5280?6000:Math.ceil(6*feet/speed);
    return {from,to,mode,roster,legs,feet,speed,seconds:seconds+npc.standingDelay(ids)};
  }
  function transportCheck(from,mode){
    if(npc.guide.dead)return {reason:'guide died before arrival'};
    if(at('guide')!==from||npc.guide.transport!==mode||npc.guide.bound)return {reason:'no living guide on this route'};
    if(mode==='escort')return canWalk(npc.guide)&&!npc.guide.prone?{}:{reason:'guide cannot walk'};
    if(mode==='litter')return litterCheck(from);
    return {reason:'no living loaded or ambulatory guide'};
  }
  function lostPosition(reason){unresolvedPosition=true;missing(reason+'; intermediate position needs a binding');}
  action('travel-party','pace',destinations,ctx=>{
    const {from,to,mode,roster,legs,feet,speed,seconds}=travel??{};
    if(!travel||ctx.now-ctx.startedAt!==seconds||roster.some(id=>at(id)!==from))return no('journey interrupted or roots changed');
    if(ids.some(id=>!able(actor(id)))){lostPosition('Non-ambulatory PC route needs exact load/carry authority');return no('party cannot complete self-powered travel');}
    const check=mode?transportCheck(from,mode):{};
    if(check.reason){
      if(!npc.guide.dead)lostPosition('Guide lost transport en route');
      return no(check.reason);
    }
    if(porters().some(a=>roster.includes(a.id)&&!able(a))){
      lostPosition('A moving bearer stopped en route');return no('bearer cannot complete self-powered travel');
    }
    const carried=mode==='litter',weight=id=>id==='guide'&&carried?guideWeight:id==='litter'?litterLb:0;
    const capacity=carried?check.capacity:roster.includes(bearerIds[0])&&held('litter')===bearerIds[0]?litterLb:0;
    return apply([transfer(from,to,roster,ctx.positions,weight,capacity)],{endTravel:true,to},
      [{sourceRef:ref('pace'),from,to,feet,legs,elapsed:seconds,speed,mode,
        carried:carried?['guide']:[],walking:mode==='escort'?['guide']:[],loadLb:carried?guideWeight+litterLb:0,capacityLb:carried?capacity:0,
        ...(carried&&{bearerLoads:check.loads,capacitySourceRef:ref('capacity')})}]);
  },{channel:'exclusive',duration:(o,d)=>journey(o.visible.at,d.to).seconds,begin:ctx=>{
    const from=at(ctx.actorId),to=ctx.attempt.to;
    if(ids.some(id=>at(id)!==from||!able(actor(id))))return no('split/incapacitated party cannot travel');
    if(ids.some(id=>h.party.rests.state(id).active||id!==ctx.actorId&&lastActions.has(id)&&!lastAction(id)))return no('party still occupied at departure');
    if(from==='h6'&&!roomCleared())return no('persistent H6 enemies block withdrawal');
    const leg=journey(from,to);
    if(npc.guide.rescuedAt!==null){
      const check=transportCheck(from,leg.mode);
      if(check.reason)return no(check.reason);
    }
    if(from==='h6'&&leg.mode==='escort'&&light<=ctx.now+leg.seconds)return no('escorted cave exit needs a lit route');
    return apply([], {startTravel:{...leg,actionId:ctx.actionId}});
  },onApply:(ctx,{payload})=>{if(payload?.startTravel)travel=payload.startTravel;
    if(payload?.endTravel){
      if(payload.to){npc.relocated(payload.to,travel.roster);if(payload.to==='h6')pendingRoom={room:'h6',at:ctx.now};}
      if(payload.interrupted&&travel?.mode)lostPosition('Guide journey interrupted after departure');
      travel=null;
    }}});
  action('approach-guide','h6',o=>yes(o.visible.at==='h6'&&roomCleared()&&!npc.atGuide(ids.indexOf(o.actorId))),()=>apply(),
    {channel:'exclusive',duration:o=>Math.max(1,Math.ceil(6*npc.guideFeet(ids.indexOf(o.actorId))/o.own.state.speed))+npc.standingDelay([o.actorId]),
      onApply:ctx=>npc.approachGuide(ids.indexOf(ctx.actorId))});
  action('stabilize-guide','life',o=>o.visible.at==='h6'&&roomCleared()&&npc.atGuide(ids.indexOf(o.actorId))&&
    npc.guide.hp===0&&!npc.guide.dead&&!npc.guide.stable?
      [{method:'Medicine'},...(held("Healer's Kit")===o.actorId&&stock.kit>0?[{method:'kit'}]:[])]:[],ctx=>{
    if(npc.guide.hp!==0||npc.guide.dead||npc.guide.stable||!npc.atGuide(ids.indexOf(ctx.actorId)))return no('patient not reachable or no longer unstable');
    const kit=ctx.attempt.method==='kit',a=actor(ctx.actorId);
    if(kit&&(held("Healer's Kit")!==ctx.actorId||stock.kit<=0))return no('kit no longer held or empty');
    const modifier=kit?null:a.p.mod.Medicine;need(kit||Number.isFinite(modifier),'unbound Medicine modifier');
    const face=kit?null:h.day.rd[ids.indexOf(ctx.actorId)].die(20),passed=kit||face+modifier>=10;
    return apply([], {kit,passed},[{sourceRef:ref(kit?"Healer's Kit":'life'),target:'guide',face,modifier,dc:kit?null:10,passed,reach:5}]);
  },{onApply:(ctx,{payload})=>{
    if(payload.kit)stock.kit--;
    if(payload.passed){npc.guide.stable=true;npc.guide.failures=0;npc.guide.successes=0;npc.trackLife(ctx.now);}
  }});
  action('unbind-guide','h6',o=>yes(o.visible.at==='h6'&&roomCleared()&&npc.guide.bound&&npc.atGuide(ids.indexOf(o.actorId))),ctx=>{
    if(npc.guide.dead)return no('guide is dead');return apply();
  },{onApply:ctx=>npc.setRescued(ctx.now)});
  action('load-litter','capacity',o=>yes(o.visible.at==='h6'&&roomCleared()&&!npc.guide.bound&&!npc.guide.dead&&npc.guide.transport===null),ctx=>{
    if(npc.guide.dead||npc.guide.bound||npc.guide.transport!==null)return no('guide no longer available for loading');
    const check=litterCheck('threshold');
    if(check.reason){if(!adaptive)missing(check.reason+'; replacement transport is unbound in this opening');return no(check.reason);}
    return apply([transfer('threshold','h6',bearerIds,ctx.positions,id=>id==='litter'?litterLb:0,check.capacity)],null,
      [{sourceRef:ref('capacity'),feet:npc.bearerApproachFeet(),elapsed:ctx.now-ctx.startedAt,litterLb,bodyLb:guideWeight,
        bearerLoads:check.loads,split:'rigid litter: equal load, two Commoners'}]);
  },{channel:'exclusive',duration:()=>Math.ceil(npc.bearerApproachFeet()/5)+16,onApply:()=>{npc.loadLitter();}});
  // H6 establishes where Sildar wants to go. Standing uses his movement, not the PC's.
  action('escort-guide','h6',o=>{
    const g=o.visible.guide;
    return yes(adaptive&&o.visible.h6Safe&&g?.transport===null&&g.hp>0&&!g.bound&&!g.dead&&npc.atGuide(ids.indexOf(o.actorId)));
  },ctx=>{
    const g=npc.guide;
    if(g.transport!==null||!canWalk(g)||!walkingSpeed()||at('guide')!=='h6'||!npc.atGuide(ids.indexOf(ctx.actorId)))return no('guide cannot start walking here');
    const standFeet=g.prone?Math.floor(walkingSpeed()/2):0;
    return apply([],null,[{sourceRef:ref('h6'),guideRef:ref('guide'),standingRef:ref('Prone'),speed:walkingSpeed(),standFeet}]);
  },{channel:'exclusive',duration:()=>6+(npc.guide.prone?3:0),onApply:()=>{npc.guide.prone=false;npc.guide.transport='escort';}});
  const members=picks[level].map((pick,i)=>{const id=ids[i],kit=kits.get(id),has=k=>kit[k]&&held(kit[k])===id;
    // This reviewed loan setup leaves each caster one hand free (the Cleric
    // wears a shield and carries no weapon). No handoff/equip route changes it.
    const readInventory=()=>{
      const inv={canSpeak:true,freeHand:true,wearingArmor:!!has('armor'),usingShield:!!has('shield'),componentPouch:!!has('pouch'),
        held:entities.filter(e=>held(e.id)===id).map(e=>e.id),...(i===3&&{arrows:stock.arrows,kitUses:stock.kit})};return {revision:JSON.stringify(inv),...inv};};
    return {id,pick,zone:'approach',lastLongRestFinished:null,inventory:{read:readInventory,
      readableBook:()=>i===0&&held('spellbook')===id,armorHistory:()=>({actorId:id,donCount:0}),
      allows:(_n,c)=>{const inv=readInventory();return i!==3&&(!c.verbal||inv.canSpeak)&&(!c.somatic||inv.freeHand)&&
        c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&has('pouch'));}}};});
  h=openPartyBattle({members,seed,ambush:{edition,stock,held,position,bearers,sourceStatus:()=>source==='verified',lightUntil:()=>light,policy},bindScene({npcRegistry}){
    npc=npcRegistry;return {scene:{zones:[...new Set(edges.flatMap(e=>[e.from,e.to]))].map(id=>({id,sourceRef:REF})),edges,entities,adapters,
      deadline:{at:END,sourceRef:REF},verification:{sourceRef:REF,times},briefing:{request:'护送两车通过官道路口；获知向导去向后，将活着的向导带回村。',
        condition:'当地人已清通小路陷阱与 H1–H5。两名车夫、列账借用装备在场。'+
          (bearers===false?'未雇担架搬运者。':bearers==='injured'?'已雇两名搬运者；第二人因伤无法行走，留在安全路口。':'两名搬运者和担架在路口待命。')},
      geometry:{sense({actorId,positions}){
        const z=positions.find(p=>p.id===actorId).at;
        const patients=ids.filter(id=>positions.some(p=>p.id===id&&p.at===z)&&actor(id).hp<actor(id).p.hp&&!actor(id).dead);
        if(z==='h6'&&npc.status().h6.started&&source==='verified'&&npc.guide.hp<npc.guide.p.hp&&!npc.guide.dead)patients.push('guide');
        return {at:z,roadSafe:roadClear(),prone:npc.prone.has(actorId),knocked:ids.filter(id=>positions.some(p=>p.id===id&&p.at===z&&npc.knockout(id))),looseWeapons:npc.pickups(actorId,z),carts:carts.map(c=>({id:c.id,state:c.state,at:positions.find(p=>p.id===c.id).at})),patients,
          light:light>(s?.now??0),...(z==='h6'&&npc.status().h6.started&&source==='verified'&&{guide:{...health(npc.guide),bound:npc.guide.bound,transport:npc.guide.transport},
            guideEscort:adaptive,enemies:npc.status().active,h6Safe:roomCleared()})};
      }}}};
  }});
  s=h.session;
  schedule('initial',0);
  let lifeFingerprint=null;
  function flush(){
    if(travel&&s.audit().some(e=>e.actionId===travel.actionId&&['failure','interruption'].includes(e.type)))travel=null;
    if(!s.nativeActive&&s.now<END&&lifeFingerprint!==npc.lifeFingerprint()){lifeFingerprint=npc.lifeFingerprint();schedule('life',s.now);}
    for(const r of npc.runners())if(!queued.has(r.id)){queued.add(r.id);schedule('runner-arrives',r.arrivalAt,{id:r.id});}
    const due=npc.lifeDue();if(due<END&&!queued.has('life'+due)){queued.add('life'+due);schedule('life',due);}
    for(const row of queue.splice(0))if(row.at<END){pending.set(row.key,row);s.schedule({adapterId:row.adapterId,at:row.at,key:row.key,sourceRef:REF});}
  }
  function wait(to){
    need(Number.isSafeInteger(to)&&to>=s.now&&to<=END,'invalid 1A time');
    for(let step=0;step<20000;step++){
      flush();const next=s.nextEventAt();
      if(s.now===to&&(next===null||next>to))return s.now;
      const advance=Math.min(to,next??to);
      if(pendingRoom&&!s.nativeActive&&advance>s.now)missing('Time before pending hostile initiative lacks continuing-enemy adjudication',pendingRoom.room==='road'?'*':'guide',ref(pendingRoom.room));
      s.advanceTo(advance);
    }throw Error('1A clock did not converge');
  }
  const view=id=>{need(ids.includes(id),'party observations only');const v=s.view(id);
    return {...v,attempts:s.nativeActive||travel||unresolvedPosition||h.party.rests.state(id).active?[]:v.attempts};};
  const lastActions=new Map();
  function start(id,d){
    need(view(id).attempts.some(q=>equal(q,d)),'not an observed 1A declaration');
    if(pendingRoom)missing('Action before pending hostile initiative lacks continuing-enemy adjudication',pendingRoom.room==='road'?'*':'guide',ref(pendingRoom.room));
    if(!s.currentTurn(id)){
      const at=s.nextOwnTurnAt(id);s.scheduleOwnTurn({actorId:id,at,sourceRef:REF});wait(at);
    }
    need(view(id).attempts.some(q=>equal(q,d)),'1A declaration changed before own turn');
    const [q]=s.quotes(id,d);need(q,'no legal payment/action window');lastActions.set(id,s.start(q));return q.duration;
  }
  function lastAction(id){
    need(ids.includes(id),'party action receipts only');const actionId=lastActions.get(id);
    if(actionId===undefined)return null;
    const e=s.audit().findLast(e=>e.actionId===actionId&&['completion','failure','interruption'].includes(e.type));
    return e?Object.freeze({actionId,actorId:id,adapterId:e.adapterId,status:e.type,at:e.at,reason:e.reason??null,modelError:e.modelError??false}):null;
  }
  function enter(which){
    need(which==='road'||which==='h6','unknown scene');
    if(which==='road')need(inspected,'horses not inspected');
    const next=Math.max(s.now,...ids.map(id=>s.nextOwnTurnAt(id)));if(next>s.now)wait(next);
    const entered=s.startNative({zone:which==='road'?'junction':'h6',npcOperationId:which});if(entered)pendingRoom=null;return entered;
  }
  function restStart(){
    need(!rested&&!travel&&roadClear()&&ids.every(id=>at(id)==='junction'&&able(actor(id))),'one protected ambulatory short rest only');
    const next=Math.max(s.now,...ids.map(id=>s.nextOwnTurnAt(id)));wait(next);
    for(const id of ids)h.party.rests.begin(id,'short');rested=true;
  }
  function restFinish(){return ids.map(id=>{const r=h.party.rests.finish(id);return r.status==='finished'?h.party.rests.apply(r.recovery):r;});}
  function unresolvedMobility(){
    // Coverage only; this cannot move a body, erase a condition or mint a cure.
    // The controller supplies no cause, expiry, health or success assertion.
    need(!s.nativeActive,'mobility adjudication during initiative');
    const stranded=ids.filter(id=>{const a=actor(id);return a.hp>0&&!a.dead&&!able(a)&&!npc.knockout(id);});
    if(stranded.length)missing('Non-KO incapacitated PC has no bound condition-removal/carry route: '+stranded.join(', '),'guide',ref('life'));
  }
  function result(){
    const b=npc.status(),material=[...gaps];
    if(source!=='verified')material.push({part:'*',reason:'PaBTSO source not certified',sourceRef:ref('road')});
    if(b.h6.gap)material.push({part:'guide',reason:b.h6.gap,sourceRef:ref('h6')});
    for(const room of ['road','h6'])if(b[room].started&&!b[room].finished&&!b[room].gap&&!s.nativeActive)
      material.push({part:room==='road'?'*':'guide',reason:'Encounter stopped with unresolved persistent enemies',sourceRef:ref(room)});
    if(b.h6.lost&&b.active.length)material.push({part:'guide',reason:'Post-defeat H6 custody and continuing enemy presence need a separate binding',sourceRef:ref('h6')});
    if(b.road.lost)material.push({part:'*',reason:'Post-defeat robbery and new equipment route require a separate binding',sourceRef:ref('road')});
    const score=evaluateObjectives(s,cardContracts['1A'],{missing:material});
    const wages=(2+hired)*wageCp,litterCost=hired?litterCp:0;
    return {at:s.now,score,battle:b,carts:structuredClone(carts),guide:{...b.guide,at:at('guide')},
      loans:{provider:'authored prepaid expedition loan',items:structuredClone(loans),equipmentCp:loans.reduce((n,q)=>n+q.replacementCp,0),
        vehiclesCp:2*(item('wagon').cp+item('horse price').cp),hirelingsCp:wages,hirelingSourceRef:ref('hirelings'),litterCp:litterCost,
        budgetCp:loans.reduce((n,q)=>n+q.replacementCp,0)+2*(item('wagon').cp+item('horse price').cp)+wages+litterCost,
        sourceRef:REF,conditions:{cargoLbEach:200,driverLbEach:180,bearers:hired,guideLb:guideWeight,litterLb:hired?litterLb:0,wageCpPerDay:wageCp,returnMode},
        spellbook:{holder:held('spellbook'),sourceRef:selected(picks[level][0]).bookRef}},
      coverage:{rankEligible:false,complete:false,routeVerified:score.scorable&&score.value===1,executionFaults:s.assessment().executionFaults,
        material,sourceSnapshot:h.enrollment.sourceSnapshot,bounds:REF,limits}};
  }
  wait(0);
  return Object.freeze({player:Object.freeze({ids,now:()=>s.now,inCombat:()=>s.nativeActive,view,start,lastAction,wait,enter,restStart,restFinish,unresolvedMobility}),result,session:s,party:h.party,day:h.day,
    referee:Object.freeze({registry:npc})});
}

export function playAmbush(t,{returnGuide=true,finish=true,rest=true}={}){
  const p=t.player,refused=new Map(),key=(id,d)=>JSON.stringify([id,d]);
  const signature=v=>JSON.stringify([v.observation.own.state,v.observation.visible.at,
    v.observation.visible.knocked,v.observation.visible.patients,v.observation.visible.guide]);
  const views=()=>p.ids.map(id=>{const v={id,...p.view(id)},sig=signature(v);
    return {...v,attempts:v.attempts.filter(d=>refused.get(key(id,d))!==sig)};});
  let stopped=null;
  const stop=reason=>{stopped=reason;return false;};
  function execute(choice){
    if(!choice)return false;
    let n;
    try{n=p.start(choice.actorId,choice.declaration);}catch(error){
      // Advancing to this actor's real turn can change the public declaration
      // (for example natural recovery). Re-observe; do not turn that into an
      // invented paid treatment. Other execution faults still surface.
      if(!/not an observed 1A declaration|1A declaration changed before own turn/.test(String(error)))throw error;
      return false;
    }
    p.wait(Math.min(times.horizon,p.now()+n));
    const receipt=p.lastAction?.(choice.actorId);
    if(receipt&&receipt.status!=='completion'){
      if(receipt.modelError)throw Error('1A execution gap: '+receipt.reason);
      refused.set(key(choice.actorId,choice.declaration),signature({id:choice.actorId,...p.view(choice.actorId)}));return false;
    }
    return true;
  }
  const act=(adapter,match)=>execute(chooseAction(views(),adapter,match));
  const go=to=>act('travel-party',d=>d.to===to);
  const battle=room=>{if(!p.enter(room))return false;while(p.inCombat())p.wait(Math.min(times.horizon,p.now()+1));
    const all=views(),v=(all.find(ableView)??all[0]).observation.visible;
    return room==='road'?v.roadSafe:v.h6Safe;};
  function recoverParty(){
    for(;;){
      const all=views();if(all.every(ableView))return true;
      if(all.some(v=>v.observation.own.state.dead))return stop('dead-party-member');
      if(!all.some(ableView))return stop('no-able-operator');
      const recovery=chooseRecovery(all);
      if(recovery){execute(recovery);continue;}
      const knocked=new Set(all.filter(ableView).flatMap(v=>v.observation.visible.knocked??[]));
      const blocked=all.filter(v=>!ableView(v));
      if(blocked.some(v=>v.observation.own.state.hp>0&&!knocked.has(v.id))){
        p.unresolvedMobility?.();return stop('unbound-non-KO-incapacitation');
      }
      // Existing life authority continues death saves / stable recovery / KO
      // rest. Poll public state; never read lifeDue, a rolled 1d4 or KO.until.
      if(p.now()+60>=times.horizon)return stop('observation-window-ended');
      p.wait(p.now()+60);
    }
  }
  function retrieve(waitForNext=true){
    let waitedFor=null;
    for(;;){
      if(act('retrieve-weapon')){waitedFor=null;continue;}
      const remaining=views().filter(ableView).flatMap(v=>(v.observation.visible.looseWeapons??[]).map(w=>[v.id,w]));
      if(!waitForNext||!remaining.length)return;
      const key=JSON.stringify(remaining);if(key===waitedFor||p.now()+6>=times.horizon)return;
      // One free object interaction per genuine exploration turn. The declared
      // local cadence is six seconds; never silently return both dropped items.
      waitedFor=key;p.wait(p.now()+6);
    }
  }
  function secureGuide(){
    let all=views(),g=all.find(ableView)?.observation.visible.guide;
    if(!g||g.dead)return stop('no-living-visible-guide');
    while(g.hp===0&&!g.stable){
      const choice=chooseHealing(all,d=>d.target==='guide')??chooseAction(all,'stabilize-guide',d=>d.method==='kit')??
        chooseAction(all,'stabilize-guide')??chooseAction(all,'approach-guide');
      if(!choice)return stop('no-bound-guide-care');execute(choice);
      all=views();g=all.find(ableView)?.observation.visible.guide;
      if(!g||g.dead)return stop('guide-died');
    }
    if(g.bound){
      if(!act('unbind-guide')&&(!act('approach-guide')||!act('unbind-guide')))return stop('no-guide-release');
    }
    return true;
  }
  function arrangeTransport(){
    if(act('load-litter'))return true;
    for(;;){
      const all=views(),v=all.find(ableView)?.observation.visible,g=v?.guide;
      if(!v?.guideEscort)return stop('guide-transport-unresolved');
      if(!g||g.dead)return stop('guide-died');
      if(g.transport==='escort'||act('escort-guide'))return true;
      const choice=(g.hp===0?chooseHealing(all,d=>d.target==='guide'):null)??chooseAction(all,'approach-guide');
      if(choice){execute(choice);continue;}
      if(g.hp!==0||!g.stable)return stop('guide-not-ambulatory');
      if(p.now()+60>=times.horizon)return stop('observation-window-ended');
      p.wait(p.now()+60);
    }
  }
  function route(){
    let all=views();
    if(all.every(v=>v.observation.visible.at==='approach')){
      if(!go('junction')||!act('inspect-road')||!battle('road'))return stop('road-not-cleared');
    }else if(!all.every(v=>v.observation.visible.at==='junction')||!all.some(v=>v.observation.visible.roadSafe))return stop('unsupported-resume-state');
    // Sending real drivers does not require the injured weapon owner to act.
    act('send-cart',d=>d.cart==='cart1');act('send-cart',d=>d.cart==='cart2');act('inspect-trail');
    if(!recoverParty())return;
    retrieve(!rest);
    if(rest){p.restStart();p.wait(p.now()+H);p.restFinish();retrieve();}
    if(!go('threshold')||!act('light')||!go('h6')||!battle('h6'))return stop('H6-not-cleared');
    if(!secureGuide()||!returnGuide||!arrangeTransport()||!recoverParty())return;
    retrieve();
    const v=views().find(ableView)?.observation.visible;
    if(v?.guide?.transport==='escort'&&!v.light&&!act('light'))return stop('no-light-for-escort');
    if(!go('threshold')||!go('junction')||!go('village'))return stop('return-incomplete');
  }
  route();if(finish)p.wait(times.horizon);return {...t.result(),controller:{stopped}};
}
