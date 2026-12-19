// Source-addressed 2A local execution. No published rating is computed here.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {openPartyBattle} from './party_battle.mjs';
import {data,REF,TEST,ref,need} from './giants_turns.mjs';
import {range} from './giants_geometry.mjs';
const root=new URL('../',import.meta.url),edition=basename(fileURLToPath(root)),read=p=>readFileSync(new URL(p,root)),sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=read('manifest.json');need(sha(manifest)===edition,'wrong Triboar address');
for(const [p,h] of Object.entries(JSON.parse(manifest)))need(sha(read(p))===h,'changed Triboar edition member '+p);
export const ids=Object.freeze(['wizard','cleric','warlock','rogue']);
export const limits=Object.freeze([
 'Local highsun, open-street geometry only, not the full printed Triboar map. Northern civilian node [0,-20], southern node [0,-140] are 120 feet apart; eight individually live MM Commoners form two fixed groups of four. Public safe endpoints lie at y=-250. Paths minimize reachable grid distance then steps and the remaining taxicab distance; they plan around currently visible bodies and the declared public tents. An unseen obstruction stops the actually traveled prefix rather than being known in advance. Arrival does not grant invulnerability. The declared civilian and Buster evacuation policies decline optional Opportunity Attacks; they do not supply extra combat attacks. T11/T7 approach damage, full buildings, other printed residents and later fire spread remain scope gaps.',
 'All 31 attackers persist: two MM Fire Giants, five MM Orogs, six MM Orcs, six MM Axe Beaks and twelve MM Magmins. No XMM reprint replacement. Crossing the full north boundary ends local tracking; departed raiders retain identity, HP and custody with a last observed exit point, not a claimed frozen exact position. Further pursuit outside this map remains unbound. Four source special NPCs were selected before the case: Darathra, Darz, Urgala, Ghelryn, each immediately after its assigned PC at the same initiative. Narth and Othovir do not participate. Special NPC initial points and intervening travel are authored local conditions, not exact printed-map reconstruction.',
 'The six source riders use the XPHB controlled-mount branch, a project choice in the part SKT leaves unspecified. Each mount has separate HP and movement and one Dash/Disengage/Dodge action on the rider turn; no independent Beak main is granted. Rider/mount loss and subsequent independent control are material gaps until their full fall/control lifetime is bound.',
 'Darathra owns unarmored Buster in her SKT description. This separate MM Warhorse is initially unridden at [-32.5,-122.5] and not PC-controlled. Its declared evacuation behavior gives no free combat attack or Trampling Charge. Recapture, mounting and alternate control remain candidates.',
 'The authored excavation work footprint is a 15-foot square, with ordinary five-foot adjacent work; this is not a generic weapon-Reach grant to tool interaction. Book-clock excavation begins with zero progress: ten actual giant actions in total, then one separate pull action. The 1000-pound, eleven-foot fragment has actual custody; carry requires two hands, source dragging would use one but is unbound. A giant reaching 81 HP or less produces the printed retreat intention; withdrawal and underling orders still require live turns, communication and movement. A declared prearranged visual withdrawal signal must actually reach a conscious underling that can see the giant within 240 feet; Common/Orc/Ignan speakers are not silently granted Giant language. The declared rear-guard tactic attacks a visible pursuer already within weapon range while a visible giant remains within 60 feet; otherwise it withdraws. This is an explicit local tactic, not a replacement stat block. R5 departure/R7 comparison from the project card is not installed or scored. Observation timeout cannot preserve the object.',
 'Ildmane starts attuned to the ten-charge Rod of the Vonindod, holding it in one hand and the sword in the other. Initial attunement, unobstructed detection and source-scripted identification of T2 are explicit initial conditions. The actual first action consumes one charge, uses PHB Locate Object and maintains concentration. Greatsword as a digging tool does not automatically inherit the weapon Two-Handed attack property.',
 'Known mundane ammunition: allies retain the printed twenty arrows/bolts/stones; each Orog/Orc has an authored four-javelin stock. Every shot is debited. A mounted rider without an available ranged attack Dodges; alternative dismount is not implemented. NPC weapon sizes/weights absent from the source are not inferred via a universal scaling formula. The source explicitly authorizes giant transport of the fragment; the party is not granted that capacity.',
 'The party consists of the unchanged level-five source Wizard/Cleric/Warlock/Rogue projections, explicit frozen cantrip choices and declared equipment loans. Actor/IO, HP, slots, hands, inventory, movement, death saves and recovery share one Session clock. Full subclass/origin/invocation choices and many effects remain coverage gaps, not empty choices. Post-raid fire, unconscious survivors, rescue and later recovery are not certified; the clock refuses to advance after the local execution ends rather than freeze those unresolved processes. No success rate, P1/P2 completion, class ranking or formal card score is claimed.',
 'Controller choices use actual observations and own resources. They do not read exact enemy HP, hidden dig progress, failed-save state or future recovery dice. A seen carrier/worker can motivate action. Origin evidence requires actually seeing northeast movement and a separate spoken receipt to live Darathra within the authored clear 60-foot speech range. The Twelve remain away; no instantaneous defensive reinforcement is created.',
 'Only the same-named ongoing Magmin Touch fire is applied once per victim turn, using the explicit compatible DMG same-feature rule. Death Burst is a separate actual death event, including its damage and ignition of unworn objects. Each empty tent is an authored Large resilient cloth object, AC 11 and HP 27 from the XPHB suggested table. Touch rolls damage and destroyed cloth ceases to obstruct the local route. Further burning/spread and town consequences remain unbound, not zero damage.'
]);
export function openGiants({seed=1,source='verified',...extra}={}){
 need(!Object.keys(extra).length&&Number.isSafeInteger(seed)&&seed>=0&&['verified','unseen'].includes(source),'unbound Triboar options');
 let h,s,npc;
 const entities=[{id:'fragment',kind:'item',zone:'town'},{id:'rod',kind:'item',holder:'ildmane'}],loans=[],kit=new Map(),hands=new Map(ids.map(id=>[id,new Set()])),loose=new Map(),stock={arrows:20};
 const orders=Object.fromEntries(ids.map(id=>[id,{main:'auto',goal:'defend',report:true,command:null,target:null}]));
 function loan(id,name,key=id+'-'+name){const q=data.gear[name];entities.push({id:key,kind:'item',holder:id});loans.push({id:key,name,holder:id,...q});return key;}
 for(const [i,pick] of data.picks.entries()){
  const p=data.qualified[pick],id=ids[i],k={};if(p.armor)k.armor=loan(id,p.armor);if(p.shield)k.shield=loan(id,'Shield');
  if(i<=1)k.pouch=loan(id,'Component Pouch');if(i===0)entities.push({id:'spellbook',kind:'item',holder:id});
  if(i===3){k.bow=loan(id,'Shortbow','Shortbow');k.rapier=loan(id,'Rapier','Rapier');k.arrows=loan(id,'Arrows (20)','Arrows');k.quiver=loan(id,'Quiver','Quiver');hands.get(id).add('Shortbow');}
  kit.set(id,k);
 }
 const place=id=>s?.position(id)??{...entities.find(x=>x.id===id),at:'town'},held=id=>place(id)?.holder;
 const owner=id=>{let x=held(id);while(x!==null&&x!==undefined&&!ids.includes(x))x=held(x);return x;};
 const free=id=>2-hands.get(id).size-Number(!!kit.get(id).shield&&held(kit.get(id).shield)===id);
 function weaponReady(id,name,xy,z){const p=place(name),q=loose.get(name);return p&&(p.holder===id||p.holder===null&&p.at===z&&q?.zone===z&&range({xy,width:5},{xy:q.point,width:5})<=5);}
 const gear={
  held:id=>[...hands.get(id)],
  drop(id,xy,z){const list=[...hands.get(id)],effects=list.map(item=>({kind:'custody',entityId:item,fromHolder:id,toHolder:null,at:z}));return {effects,detail:{action:'drop-held',id,items:list,point:[...xy],zone:z,sourceRef:ref('Unconscious')},apply(){for(const item of list){hands.get(id).delete(item);loose.set(item,{point:[...xy],zone:z});}}};},
  weapons(id,xy,z){return ['Rapier','Shortbow'].filter(n=>weaponReady(id,n,xy,z)&&(n!=='Shortbow'||stock.arrows>0&&owner('Arrows')===id&&held('Quiver')===id));},
  equip(id,name,xy,z,interaction){if(!weaponReady(id,name,xy,z))return null;const p=place(name),other=[...hands.get(id)].filter(n=>n!==name);if(other.length>1||other.length&&!interaction||name==='Shortbow'&&kit.get(id).shield)return null;
   return {effects:p.holder===null?[{kind:'custody',entityId:name,fromHolder:null,toHolder:id,at:z}]:[],interaction:other.length>0,
    detail:{action:'equip-weapon',id,name,point:[...xy],zone:z,ordinaryInteraction:other.length,attackEquip:1,sourceRef:ref('Attack')},apply(){for(const n of other)hands.get(id).delete(n);hands.get(id).add(name);loose.delete(name);}};},
  arrow(id){if(stock.arrows<=0||owner('Arrows')!==id||held('Quiver')!==id)return false;stock.arrows--;return true;}
 };
 const members=data.picks.map((pick,i)=>{const id=ids[i],k=kit.get(id),has=n=>!!k[n]&&held(k[n])===id;return {id,pick,zone:'town',lastLongRestFinished:null,
  inventory:{read(){const inv={canSpeak:true,freeHand:free(id)>0,freeHands:free(id),wearingArmor:has('armor'),usingShield:has('shield'),componentPouch:has('pouch'),held:[...hands.get(id)],carried:entities.filter(x=>owner(x.id)===id).map(x=>x.id),arrows:owner('Arrows')===id?stock.arrows:0};return {revision:JSON.stringify(inv),...inv};},
   readableBook:()=>i===0&&held('spellbook')===id,armorHistory:()=>({actorId:id,donCount:0}),
   allows:(_name,c)=>(!c.somatic||free(id)>0)&&(!c.materials.length||free(id)>0)&&c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&has('pouch'))}};});
 const pending=new Set(),adapters=[{id:'giants-life',edition,sourceRef:ref('life'),testRefs:TEST,propose:()=>[],world(ctx){need(pending.delete(ctx.attempt.key),'foreign recovery');return {ok:true,apply:true};},apply:ctx=>npc.recover(ctx.now)}];
 const zones=['town','south-safe','north-exit'],edges=zones.flatMap(from=>zones.filter(to=>to!==from).map(to=>({id:from+'>'+to,from,to,feet:1,sourceRef:REF})));
 h=openPartyBattle({members,seed,giants:{edition,gear,sourceStatus:()=>source==='verified',orders,clock:()=>s?.now??0},bindScene({npcRegistry}){
  npc=npcRegistry;entities.push(...npc.itemEntities);
  return {scene:{zones:zones.map(id=>({id,sourceRef:REF})),edges,entities,adapters,verification:{sourceRef:REF,times:{}},
   briefing:{request:'以同队、同物件和同一时钟观察并阻止挖掘，撤离两批民众，将亲见来路传给 Darathra。',localCondition:'两节点相隔120尺，每批4人；安全终点仍保留真实生命状态。',book:{digActions:10,pullActions:1,retreatHP:81},cardComparison:{departureRound:5,lastRound:7,implemented:false}},
   geometry:{sense:({actorId})=>({at:s?.position(actorId).at??'town',local:npc.read(actorId)})}}};
 }});s=h.session;
 function flush(){const due=npc.recoveryDue();if(Number.isFinite(due)&&!pending.has('life-'+due)){const key='life-'+due;pending.add(key);s.schedule({adapterId:'giants-life',at:due,key,sourceRef:ref('life')});}}
 function wait(to){need(Number.isSafeInteger(to)&&to>=s.now&&to<=24*3600,'invalid Triboar time');need(npc.status().started||to===0,'Enter the highsun attack before advancing its shared clock');need(!npc.status().started||s.nativeActive||to===s.now,'Unbound ongoing scene cannot be frozen while time advances');for(let n=0;n<20000;n++){
  const state=npc.status();if(state.started&&!s.nativeActive&&to>s.now)return s.now;
  flush();const next=s.nextEventAt();if(s.now===to&&(next===null||next>to))return s.now;s.advanceTo(Math.min(to,next??to));
 }throw Error('Triboar clock did not converge');}
 function enter(){need(source==='verified','unapproved adventure source');return s.startNative({zone:'town',npcOperationId:'triboar'});}
 function result(){const state=npc.status(),faults=s.assessment().executionFaults,material=[...state.material];
  if(source!=='verified')material.push({reason:'Unapproved adventure source',sourceRef:ref('attack')});
  if(state.started&&!s.nativeActive&&!state.done&&!material.length&&!faults.length)material.push({reason:state.round>=80?'80-round observation horizon; ongoing world continuation is unbound':'Observation ended without local aftermath',sourceRef:REF});
  const complete=state.done&&!material.length&&!faults.length,raiders=state.npcs.filter(r=>r.team==='raiders'),civilians=state.npcs.filter(r=>r.id.startsWith('civil-'));
  const locals={fragment:{resolved:complete,preserved:complete?state.fragment.escapedAt===null:null,phase:state.fragment.phase,holder:state.fragment.holder},
   civilians:{arrivedAlive:civilians.filter(r=>r.zone==='south-safe'&&!r.dead).map(r=>r.id),required:civilians.map(r=>r.id),allAliveAtSafety:complete?civilians.every(r=>r.zone==='south-safe'&&!r.dead):null},
   approachEvidence:{received:state.evidence,liveRecipient:!state.npcs.find(r=>r.id==='darathra').dead},
   party:{allAtSafety:complete?state.pcs.every(r=>r.zone==='south-safe'&&!r.dead):null},twelve:{returned:false,basis:'Source decoy to southeast; no delivery/return route has been executed'}};
  return {at:s.now,state,objectives:locals,score:null,actors:h.party.actors.map(m=>({id:m.id,io:m.io.snapshot()})),
   loans:{provider:'declared prepaid expedition loans',items:structuredClone(loans),replacementCp:loans.reduce((a,b)=>a+b.cp,0),carried:ids.map((id,i)=>({id,lb:loans.filter(x=>owner(x.id)===id).reduce((a,x)=>a+x.lb,0)+(held('spellbook')===id?3:0),capacity:data.qualified[data.picks[i]].strength*15}))},
   ammunition:{remaining:stock.arrows,holder:held('Arrows'),owner:owner('Arrows')},
   coverage:{complete:false,rankEligible:false,localResolved:complete,sourceSnapshot:h.enrollment.sourceSnapshot,material,scopeGaps:state.scopeGaps,executionFaults:faults,limits,
    candidateGaps:['Eldritch Blast object attacks; this branch handles observed creatures only','Magmin Death Burst propagation through structure cover','independent mounts and loss of rider control','nonambulatory PC/civilian transport','one-hand fragment dragging and player transport','Levitate object versus creature target','Enlarge/Reduce object weights require an explicit ruling','Floating Disk split loads','Mold Earth acquisition and loose earth','Web/Hypnotic Pattern and concentration lifetimes','Command Approach/Flee/Grovel and non-giant targets','full fire spread and town aftermath','full origin/invocation/subclass acquisition history',...h.party.actors.flatMap(m=>m.sourceInventory.filter(g=>g.resource&&!Object.hasOwn(data.spells,g.resource)&&g.resource!=='Command').map(g=>m.id+': '+g.resource))],
    characterGaps:[...h.party.gaps].map(x=>JSON.parse(x))}};
 }
 return Object.freeze({player:Object.freeze({ids,now:()=>s.now,view:id=>{need(ids.includes(id),'unknown PC');return s.view(id);},enter,wait,inCombat:()=>s.nativeActive,
  order(id,q){need(ids.includes(id)&&Object.keys(q).every(k=>['main','goal','report','command','target'].includes(k))&&(q.target===undefined||q.target===null||npc.read(id).foes.some(f=>f.id===q.target))&&(q.main===undefined||['auto','wait','dodge'].includes(q.main))&&(q.goal===undefined||['defend','withdraw'].includes(q.goal))&&(q.report===undefined||typeof q.report==='boolean')&&(q.command===undefined||q.command===null||['Halt','Drop'].includes(q.command)),'unbound own policy declaration');Object.assign(orders[id],q);}}),result,party:h.party,day:h.day,session:s,referee:{registry:npc,stock,hands,loose}});
}
export function playGiants(t,{until=480}={}){t.player.enter();while(t.player.inCombat()&&t.player.now()<until)t.player.wait(t.player.now()+1);return t.result();}
