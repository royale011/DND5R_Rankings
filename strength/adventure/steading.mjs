import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {openPartyBattle} from './party_battle.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {bindAutomaticDrops} from './custody_events.mjs';
import {bindArrowAmmunition} from './ammunition.mjs';
import {data,REF,TEST,ref,need,EPOCH,executionCoverageFor} from './steading_turns.mjs';
const root=new URL('../',import.meta.url),edition=basename(fileURLToPath(root)),read=p=>readFileSync(new URL(p,root)),sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=read('manifest.json');need(sha(manifest)===edition,'wrong Steading address');
for(const [p,h] of Object.entries(JSON.parse(manifest)))need(sha(read(p))===h,'changed Steading edition member '+p);
export const ids=Object.freeze(['wizard','cleric','warlock','rogue']);
export function openSteading({seed=1,variant='default',source='verified',arrowCount=20}={}){
 need(Number.isSafeInteger(arrowCount)&&arrowCount>=0&&arrowCount<=20&&Number.isSafeInteger(seed)&&seed>=0&&['default','split','asymmetric','short-bridge'].includes(variant)&&['verified','unseen'].includes(source),'unbound Steading parameters');
 let h,s,npc;const stock={},orders=Object.fromEntries(ids.map(id=>[id,{main:'auto',goal:'intercept'}])),loans=[];
 const clock=()=>s?.now??0;
  function itemKey(name){const keys=Object.keys(data.refs).filter(k=>k.endsWith(':'+name)&&/^\/(?:baseitem|item)\/\d+$/.test(data.refs[k].pointer));need(keys.length===1,'missing or ambiguous item '+name);return keys[0];}
  function raw(name){return data.raw[itemKey(name)];}
  function item(id,name,holder=null,extra={}){const key=itemKey(name),r=data.raw[key];const q={id,kind:'plain',uid:name+'|XPHB',holder,zone:holder?null:'world',held:false,hands:1,sourceRef:ref(key),valueCp:r.value??0,lb:r.weight??null,...extra};loans.push(q);return q;}
 const items=[];
 for(let i=0;i<4;i++){
  const id=ids[i];items.push(item(id+'-pen','Ink Pen',id,{held:true,lb:.01,massBasis:'project physical pen mass; source gives no weight'}));
  if(i!==3)items.push(item(id+'-pouch','Component Pouch',id,{kind:'component-pouch'}));
  if(i!==0)items.push(item(id+'-armor',i===1?'Breastplate':'Studded Leather Armor',id));
  if(i===1)items.push(item(id+'-shield','Shield',id,{held:true,shield:true,retention:'secured-without-grip',retentionBasis:'explicit initial forearm fastening remains secure without grip; not inferred from don/doff time'}));
 }
 items.push(item('rogue-shortbow','Shortbow','rogue',{held:false}),item('rogue-rapier','Rapier','rogue'),item('rogue-quiver','Quiver','rogue'));
 const arrowCp=raw('Arrows (20)').value/20;
 if(arrowCount)items.push(item('rogue-arrows','Arrows (20)','rogue',{quantity:arrowCount,quantityUnit:'Arrow|XPHB',valueCp:arrowCp,lb:raw('Arrows (20)').weight/20,unitValuation:'one twentieth of the one source pack'}));
 if(arrowCount<20)items.push(item('camp-arrow-reserve','Arrows (20)',null,{quantity:20-arrowCount,quantityUnit:'Arrow|XPHB',valueCp:arrowCp,lb:raw('Arrows (20)').weight/20,unitValuation:'remaining part of the same one source pack'}));
 const wizardBook={id:'wizard-book',kind:'spellbook',owner:'wizard',holder:'wizard',held:false,hands:1,lb:3,sourceRef:data.qualified[data.picks[0]].classRefs.find(r=>r.name==='Spellcasting').sourceId};items.push(wizardBook);
 items.push({id:'d33-rift-map',kind:'plain',holder:null,zone:'world',held:false,hands:1,lb:.1,sourceRef:ref("33. Chief's Secret Treasure Room"),physicalCondition:'project paper mass/usable legend; actual cask requires discovery/opening'});
 items.push(item('camp-ink','Ink',null,{pagesRemaining:500,lb:.1,massBasis:'project bottle total; source one fluid ounce'}));
 // Finite source-start camp supplies stay at camp. Future use needs a real
 // operation; merely listing them creates no spell components or advantage.
 for(let i=0;i<4;i++)items.push(item('camp-rope-'+i,'Rope'),item('camp-bedroll-'+i,'Bedroll'),item('camp-rations-'+i,'Rations',null,{quantity:21}));
 for(let i=0;i<2;i++)items.push(item('camp-crowbar-'+i,'Crowbar'),item('camp-pole-'+i,'Pole'));
 for(let i=0;i<8;i++)items.push(item('camp-torch-'+i,'Torch'));
 stock.inventory=createCastingInventory({clock,locate:()=> 'world',withinReach:q=>npc?npc.withinReach(q):true,accepts:()=>true,canSpeakAt:id=>npc?!npc.silenceAt(npc.byId.get(id).xy):true,
  actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:id!=='wizard',sourceRef:REF})),items});
 const token=stock.inventory.evidenceIdentity('d33-rift-map');
 let preludeMode=true;stock.itemAdapters=stock.inventory.adapters({edition,sourceRef:ref('Utilize'),testRefs:TEST,timing:()=>preludeMode?{channel:'main',duration:6}:{channel:'free',duration:0}});
 const write={id:'steading-write-name',edition,sourceRef:data.qualified[data.picks[2]].invocationRules['Gift of the Protectors'].ref.sourceId,testRefs:TEST,
  propose:()=>[],precheck(o){need(stock.inventory.inspect(o.actorId+'-pen')?.held&&stock.inventory.inspect('camp-ink')?.alive&&npc.withinReach({actorId:o.actorId,itemId:'camp-ink'}),'actual held pen and reachable Ink required');return {channel:'main',duration:6,payment:null};},begin:()=>({ok:true}),resolve:()=>({ok:true,apply:true}),apply(ctx){npc.writeName(ctx.actorId);}};
 const members=data.picks.map((pick,i)=>({id:ids[i],pick,zone:'world',inventory:stock.inventory.forActor(ids[i]),lastLongRestFinished:null,
  ...(i===2?{cunningHistory:{usedSinceLastLongRest:false,sourceRef:'project:prebrief-explicit-history-unused'}}:{}),
  ...(i===1?{interventionHistory:{remainingLongRests:0,evidence:'project:prebrief-explicit-history-unused'}}:{})}));
 h=openPartyBattle({members,seed,steading:{edition,clock,variant,orders,stock,sourceStatus:()=>source==='verified'},bindScene({npcRegistry,party}){
  npc=npcRegistry;
  const applyRest=party.rests.apply.bind(party.rests);party.rests.apply=(...args)=>{const q=applyRest(...args);if(q.event?.kind==='long-rest'&&q.event.actorId==='warlock'){npc.gift.used=false;npc.record({action:'Gift use recovered',eventId:q.event.id,at:q.event.at,sourceRef:q.event.sourceRef});}return q;};
  for(const q of items)if(q.holder===null&&q.id!=='d33-rift-map')npc.ground.set(q.id,[600,-900,0]);
  return {scene:{zones:[{id:'world',sourceRef:REF}],entities:[],evidenceIdentities:[token],adapters:[...stock.itemAdapters,write],
   verification:{sourceRef:REF,times:{'force1-last-intercept':EPOCH+1200,'force2-last-intercept':EPOCH+6600},groups:{'locator-evidence':['d33-rift-map']}},
   briefing:{request:'两支实际出征队均须在各自空间末截点前被截停；寻找并将可靠 Frost Rift 定位线索交回营地接应者。',source:'AtG dusk approach, available ordinary supplies and cave; exact dispatch/route/liaison are declared project conditions',clock:{fixedPreludeEnd:EPOCH,firstPermission:EPOCH+600,secondQuietPermission:EPOCH+6000,alarmInterval:18},route:{twoMappedExits:false,frontRoadLength:660,campBranch:900},equipmentBudget:loans.reduce((n,x)=>n+x.valueCp*(x.quantity??1),0)},
   geometry:{sense:({actorId})=>({at:'world',local:npc.read(actorId)})}}};
 }});s=h.session;stock.inventory.bindSession(s);npc.attach(h);
 stock.drops=ids.map((id,i)=>bindAutomaticDrops({inventory:stock.inventory.forActor(id),actor:h.party.actors[i].actor,session:s,catalog:h.party.catalog,
  unconsciousState:c=>({actor:c.actor,session:s,at:c.at,status:'inactive',sourceRef:'project:current ordinary consciousness; positive HP generic Inca is not Unconscious'}),
  physicalState:c=>({actor:c.actor,session:s,at:c.at,sourceRef:REF,size:'M',hands:2,holdingModel:'separate-items',dropExceptions:'none',deathGrip:'releases-loose-items',zeroHpResponse:'unconscious',zeroHpSourceRef:ref('life'),
   held:c.held.map(x=>({id:x.id,mode:x.shield?'equipped-shield':'loose',...(x.shield?{shieldEquipped:true,retention:'secured-without-grip'}:{}),sourceRef:x.sourceRef}))})}));
 stock.arrows=ids.map((id,i)=>bindArrowAmmunition({inventory:stock.inventory.forActor(id),actor:h.party.actors[i].actor,session:s,catalog:h.party.catalog}));
 function own(id){const at=s.nextOwnTurnAt(id);s.scheduleOwnTurn({actorId:id,at,sourceRef:s.ownTurnEvidence().rules.yourTurn.sourceId});if(at>s.now)s.advanceTo(at);else s.advanceTo(s.now);}
 function execute(id,d){own(id);const q=s.quotes(id,d)[0];need(q,'no actual action payment');const actionId=s.start(q);s.advanceTo(s.now+q.duration);return actionId;}
 function prepare(){need(s.now===0&&source==='verified','fresh approved prelude required');
  for(const id of ids)h.party.rests.begin(id,'short');s.advanceTo(3600);
  const recovered=ids.map(id=>h.party.rests.apply(h.party.rests.finish(id).recovery).event);
  const book=h.party.actors[2].tome.conjure(recovered[2],data.tomeChoices);npc.gift.bookId=book.bookId;
  // Handwritten names are four actual own actions. The fixed world dusk does
  // not wait for this prelude, so any longer preparation misses the entry.
  for(const id of ids){own(id);const q=s.quotes(id,{adapterId:'steading-write-name'})[0];s.start(q);}
  s.advanceTo(3606);
  for(const id of ids){own(id);const q=s.quotes(id,{adapterId:'inventory:stow',itemId:id+'-pen'})[0];s.start(q);}
  s.advanceTo(s.now+6);
  // Prepared spell and same physical pouch, no assumed starting Mage Armor.
  execute('wizard',{adapterId:'self-mage-armor'});
  execute('rogue',{adapterId:'inventory:hold',itemId:'rogue-shortbow'});
  need(s.now<=EPOCH,'preparation overran the fixed enemy clock');if(s.now<EPOCH)s.advanceTo(EPOCH);preludeMode=false;return {at:s.now,bookId:book.bookId};
 }
 function enter(){need(source==='verified'&&s.now===EPOCH,'unapproved or missed fixed entry');return s.startNative({zone:'world',npcOperationId:'steading'});}
 function wait(to){need(Number.isSafeInteger(to)&&to>=s.now&&to<=EPOCH+14400,'invalid horizon');need(s.nativeActive||to===s.now,'cannot freeze ongoing scene after stopping');
  for(let i=0;i<100000;i++){if(!s.nativeActive||s.now===to)return s.now;const next=s.nextEventAt();s.advanceTo(Math.min(to,next??to));}throw Error('Steading clock did not converge');}
 function result(){const state=npc.status();if(!state.stopReason&&s.nativeActive&&s.now>=EPOCH+10800){state.stopReason='observation-cutoff';state.material.push({reason:'The declared observation window ended while continuation remained unresolved; this is not character defeat or preserved-object proof',sourceRef:REF});}return {at:s.now,state,objectives:{forces:state.forces,locator:state.mapReceipt},actors:h.party.actors.map(m=>({id:m.id,io:m.io.snapshot()})),inventory:stock.inventory.history(),score:null,
  coverage:{rankEligible:false,complete:false,localResolved:state.done,material:state.material,executionFaults:s.assessment().executionFaults,
   limits:['Local selected path only. No whole Steading clearance or complete character/candidate census.','Fixed public clocks are longest bounds; actual per-member spatial crossings permanently fail this local interception.','All remaining printed inhabitants retain source identities in the roster; affected unbound routes/reactions stop with a material gap, not safe frozen substitutes.','Ordinary extra gear is finite and source-start authorized, with recorded values and explicit masses where absent. Prior magical loot remains unreconstructed, not zero.','Interior corridor metrics, giant door Large-clearance treatment, finite lights, hearing distance, clearing and liaison are explicit project conditions.','No success rates, new formal scores, weights or DPR.'],resourceCoverage:h.party.actors.map(executionCoverageFor),candidateGaps:['Legal EB object targeting / bridge damage and collapse effects','Command and other current prepared effect handlers listed in resourceCoverage','Source hall/cloud response, other rooms and encounter initiative/surprise transitions','Source checkpoint Short Rests with continuing dispatch, capture/transport, and broader paths','Selected Mask of Many Faces effect; complete origin/subclass/other feat acquisition','Mundane projectile recovery needs its actual minute and battlefield receipts']}};}
 return {player:Object.freeze({ids,prepare,enter,wait,now:()=>s.now,active:()=>s.nativeActive,view:id=>s.view(id),order(id,q){need(ids.includes(id)&&Object.keys(q).every(k=>['main','goal','releaseConcentration','challenge'].includes(k))&&(['releaseConcentration','challenge'].every(k=>q[k]===undefined||typeof q[k]==='boolean'))&&(!q.main||['auto','wait','dodge','pattern'].includes(q.main))&&(!q.goal||['intercept','explore','return','hold'].includes(q.goal)),'unbound declaration');Object.assign(orders[id],q);}}),result,session:s,party:h.party,day:h.day,referee:{registry:npc,stock,orders}};
}
export function playSteading(t,{until=EPOCH+10800,explore=true}={}){t.player.prepare();t.player.enter();let declared=false;
 while(t.player.active()&&t.player.now()<until){t.player.wait(Math.min(until,t.player.now()+6));if(explore&&!declared&&t.player.view('wizard').observation.visible.local.knowledge.haltedForces.length===2){declared=true;for(const id of ['wizard'])t.player.order(id,{goal:'explore'});}}
 return t.result();}
