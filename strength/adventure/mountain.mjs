// TftYP-TFoF 1E: a bounded, source-qualified front-door/west-hall round trip.
// The referee is intentionally separate from the frozen player projection.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {openPartyBattle} from './party_battle.mjs';
import {binding,REF,TEST,ref,need,able,health,zones,links} from './mountain_turns.mjs';
const root=new URL('../',import.meta.url),edition=basename(fileURLToPath(root)),read=p=>readFileSync(new URL(p,root));
const sha=b=>createHash('sha256').update(b).digest('hex'),manifest=read('manifest.json');
need(sha(manifest)===edition,'wrong Mountain Door address');
for(const [p,d] of Object.entries(JSON.parse(manifest)))need(sha(read(p))===d,'changed Mountain Door edition member '+p);
export const ids=Object.freeze(['wizard','cleric','warlock','rogue']);
export const limits=Object.freeze([
  'Only the front ledge, dwarf door and illuminated western Rift Hall round trip are executed. The waypoint is 10 feet inside the entrance, before the bridge. This does not clear the eastern cavern, prisoners, rest of the Mountain Door or Forge of Fury.',
  'Daylight approach and covered exterior staging; no unnoticed casting inside the guard zone. Authored corridor distances: exterior bend 20, sentries 60, stone door 90, west-hall waypoint 100, bridge 110-140, east ledge 145, area 5 at 170 feet. These are a P2 geometry condition, not measurements claimed from the printed map. Standing Medium bodies are six-foot-high five-foot-square blockers, prone bodies one foot high, and intervening bodies grant Half Cover. Endpoints are roomy staging areas; the eight-foot-wide, 9.5-foot-high doorway is a single traversable bottleneck. Total wall occlusion is checked in both directions against the full body boxes; unresolved partial aperture cover stops attack-roll adjudication as a gap.',
  'The public withdrawal route is at most 90 feet: waypoint 100 to exterior 20 plus actual lane convergence at the eight-foot doorway (centered from x87.5 to92.5, with gathering/spreading segments outside that throat). Thirty-foot-wide ledge and hall staging lanes keep the four bodies separate. Three ordinary 30-foot movement windows cover an unobstructed route. Dash and Cunning Action can shorten it. Native turn instants are quantized within six-second rounds; three movement windows are not an imposed eighteen-second hold.',
  'Book alarm rounds 1/2/3/4/5/8/12 are intended orders, not automatic events. Each messenger, closer, cutter and reinforcement is an actual persistent source NPC; dead or delayed messengers do not teleport an alarm. Eastern guards need an actual sentry warning on the sender turn within the declared unobstructed 60-foot darkvision/speech line. Merely sharing the global clock is not receipt; direct sight of intruders still permits their printed javelin defense.',
  'The card variant places area-14 reinforcements on a declared 60-foot staging route, instead of the book-comparison 120-foot route, and forbids their final entry before four rounds after the first actual PC door crossing. Alarm delivery, their turns and travel still govern actual arrival. The initial printed door is already open; first crossing is the declared project trigger. The declared 45-foot inner corridor/stair route for the closer ends at the inside-adjacent point 95; its actual Dash/main action and occupied spaces govern when it can bar the door. The book-comparison variant retains the original alarm timetable as earliest orders.',
  'Area-11 reserve route is 240 feet and Ulfe route 320 feet, matching eight movement windows after the actual relay. These are authored elapsed-route conditions. Reserves gather in area 5 as printed; any potential ranged counterattack on a remaining local PC is a material gap, including after the bridge is cut. The local NPC inventory condition provides each archer twenty arrows and other guards four Javelins, with actual per-shot debits; further supply or a new attack route on exhaustion is a gap. These quantities are authored stock, not extra treasure printed in the book. The two eastern guards follow the declared bridge-defense tactic of targeting intruders in the Rift Hall; they are not declared physically blind to all exterior targets.',
  'All four are original level-3 XPHB base-class source selections with unchanged paid spell choices and explicit cantrip choices. Subclass/origin/full invocation history and unbound resource effects remain coverage gaps, not weak or absent choices. No complete character, P1/P2, success rate or rank is certified.',
  'The Human/Skilled mundane-defense projection and expedition equipment loans are explicit local conditions. Archers behind undiscovered slits are treated as unseen until their first attack reveals them, and an unilluminated eastern guard remains unseen; those attacks use Advantage, and Dodge requires sight. Dodge lasts to the next actual owner turn, not six wall-clock seconds. This binding reads lose these benefits as terminating that Dodge on incapacitation or current Speed 0; healing or restoring Speed does not revive it. Arrival knowledge is per observer: own experience or actual sight at the waypoint; unseen companions expose no current coordinates, injuries or death. Controller phase uses that knowledge, while the objective evaluator retains the private actual arrivals. Daylight and the printed western-hall braziers illuminate the entire currently reachable PC route, independently of the carried Light spell. No automatic Mage Armor, free healing, preparation changes, rests, concentration effects or private target HP is used by the route policy. The policy declines optional reactions and alternate unbound spell effects; those are not declared unavailable.',
  'Chimney, orc tunnel, underwater entrance, disguise, stealth past slits, negotiation, bridge crossing and PC transport of incapacitated companions are source-backed candidate gaps. A living 0-HP member is not dead and is not delivered; missing carrying and recovery routes must not become a zero score.',
]);

export function openMountain({seed=1,variant='card',source='verified',pace='ordinary',...extra}={}){
  need(!Object.keys(extra).length&&Number.isSafeInteger(seed)&&seed>=0&&['card','book'].includes(variant)&&['verified','unseen'].includes(source)&&['ordinary','fast'].includes(pace),'unbound Mountain Door options');
  let h,s,npc,light=0,prepared=false,finishedAt=null,serial=0;
  const entities=[],loans=[],kit=new Map(),hands=new Map(ids.map(id=>[id,new Set()])),loose=new Map();
  const stock={arrows:20},orders=Object.fromEntries(ids.map(id=>[id,{goal:null,pace,main:'auto'}]));
  function loan(id,name,key=id+'-'+name){const q=binding.gear[name];entities.push({id:key,kind:'item',holder:id});loans.push({id:key,name,holder:id,...q});return key;}
  for(const [i,pick] of binding.picks.entries()){
    const p=binding.qualified[pick],id=ids[i],k={};
    if(p.armor)k.armor=loan(id,p.armor);
    if(p.shield)k.shield=loan(id,'Shield');
    if(i<=1)k.pouch=loan(id,'Component Pouch');
    if(i===0)entities.push({id:'spellbook',kind:'item',holder:id});
    if(i===3){k.bow=loan(id,'Shortbow','Shortbow');k.rapier=loan(id,'Rapier','Rapier');k.arrows=loan(id,'Arrows (20)','Arrows');k.quiver=loan(id,'Quiver','Quiver');hands.get(id).add(k.bow);}
    kit.set(id,k);
  }
  const place=id=>s?.position(id)??{...entities.find(p=>p.id===id),at:'outside'};
  const held=id=>place(id)?.holder;
  const owner=id=>{let h=held(id);while(h!==null&&!ids.includes(h)&&h!==undefined)h=held(h);return h;};
  const free=id=>2-hands.get(id).size-Number(!!kit.get(id).shield&&held(kit.get(id).shield)===id);
  const at=id=>s?.position(id).at??'outside';
  function items(id){return entities.filter(p=>p.kind==='item'&&owner(p.id)===id).map(p=>p.id);}
  function weaponReady(id,name,x,z){const p=place(name);return p&&((p.holder===id)||p.holder===null&&p.at===z&&loose.get(name)?.zone===z&&Math.abs(loose.get(name).point-x)<=5);}
  const gear={
    drop(id,x,z){const dropped=[...hands.get(id)],effects=dropped.map(item=>({kind:'custody',entityId:item,fromHolder:id,toHolder:null,at:z}));
      return {effects,detail:{action:'drop-held',id,items:dropped,point:x,zone:z,sourceRef:ref('Unconscious')},apply(){for(const item of dropped){hands.get(id).delete(item);loose.set(item,{point:x,zone:z});}}};},
    weapons(id,x,z){return ['Shortbow','Rapier'].filter(n=>weaponReady(id,n,x,z)&&(n!=='Shortbow'||stock.arrows>0&&owner('Arrows')===id&&held('Quiver')===id));},
    equip(id,name,x,z,interaction){
      if(!weaponReady(id,name,x,z))return null;
      const p=place(name),others=[...hands.get(id)].filter(n=>n!==name);
      if(others.length>1||others.length&&!interaction)return null;
      if(name==='Shortbow'&&kit.get(id).shield)return null;
      const effects=p.holder===null?[{kind:'custody',entityId:name,fromHolder:null,toHolder:id,at:z}]:[];
      return {effects,interaction:others.length>0,detail:{action:'equip-weapon',id,name,point:x,zone:z,freeInteraction:others.length,attackEquip:1,sourceRef:ref('Attack')},
        apply(){for(const n of others)hands.get(id).delete(n);hands.get(id).add(name);loose.delete(name);}};
    },
    arrow(id){if(stock.arrows<=0||owner('Arrows')!==id||held('Quiver')!==id)return false;stock.arrows--;return true;}
  };
  const members=binding.picks.map((pick,i)=>{const id=ids[i],k=kit.get(id),has=key=>!!k[key]&&held(k[key])===id;
    return {id,pick,zone:'outside',lastLongRestFinished:null,inventory:{read(){const inv={canSpeak:true,freeHand:free(id)>0,freeHands:free(id),wearingArmor:has('armor'),usingShield:has('shield'),componentPouch:has('pouch'),held:[...hands.get(id)],carried:items(id),arrows:owner('Arrows')===id&&held('Quiver')===id?stock.arrows:0,ammunitionStorage:owner('Arrows')===id&&held('Quiver')===id?{item:'Arrows',container:'Quiver',count:stock.arrows}:null};
      return {revision:JSON.stringify(inv),...inv};},readableBook:()=>i===0&&held('spellbook')===id,armorHistory:()=>({actorId:id,donCount:0}),
      allows:(_n,c)=>(!c.somatic||free(id)>0)&&(!c.materials.length||free(id)>0)&&c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&has('pouch'))}};
  });
  const pending=new Set(),meta={edition,sourceRef:REF,testRefs:TEST,propose:()=>[]};
  const adapters=[{...meta,id:'mountain-life',world(ctx){need(pending.delete(ctx.attempt.key),'foreign mountain recovery');return {ok:true,apply:true};},apply:ctx=>npc.recover(ctx.now)},
    {...meta,id:'mountain-light',sourceRef:ref('Light'),propose:o=>!prepared&&o.actorId==='cleric'?[{}]:[],
      precheck(o){const m=h.party.actors[1];
        for(const g of m.sourceInventory.filter(g=>g.resource==='Light'&&g.families?.includes('cantrip'))){
          const claim={spell:'Light',route:'cantrip',grantId:g.grantId},[q]=m.io.enumerate({actorId:o.actorId,claim},m.io.snapshot());
          if(q)return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim:{...claim,rank:q.cost.rank}}};
        }throw Error('unavailable paid Light');},
      begin:()=>({ok:true}),resolve:ctx=>({ok:ctx.paid,apply:ctx.paid}),apply:ctx=>{light=ctx.now+3600;prepared=true;}}];
  const edges=links.flatMap(([a,b])=>[[a,b],[b,a]]).map(([from,to])=>({id:from+'>'+to,from,to,feet:1,sourceRef:REF}));
  h=openPartyBattle({members,seed,mountain:{edition,sourceStatus:()=>source==='verified',variant,gear,orders,lightUntil:()=>light,clock:()=>s?.now??0},bindScene({npcRegistry}){
    npc=npcRegistry;return {scene:{zones:zones.map(id=>({id,sourceRef:REF})),edges,entities,adapters,verification:{sourceRef:REF,times:{}},
      briefing:{request:'四人各自通过正门到达西厅，然后护送同一批四人退到外侧。',map:'公开外部地形；西厅10尺内局部穿行变体。',
        costs:'明列借用装备预算，无免费魔法准备或治疗。',comparison:{cardReinforcementRounds:4,cardWithdrawalOrdinaryRounds:3,bookAlarmRounds:[1,2,3,4,5,8,12]}},
      geometry:{sense:({actorId})=>({at:at(actorId),local:npc.read(actorId)})}}};
  }});
  s=h.session;
  function flush(){const due=npc.recoveryDue();if(Number.isFinite(due)&&!pending.has('life-'+due)){
    const key='life-'+due;pending.add(key);s.schedule({adapterId:'mountain-life',at:due,key,sourceRef:ref('life')});}}
  function wait(to){need(Number.isSafeInteger(to)&&to>=s.now&&to<=24*3600,'invalid Mountain Door time');
    for(let n=0;n<20000;n++){flush();const next=s.nextEventAt();
      if(s.now===to&&(next===null||next>to))return s.now;
      s.advanceTo(Math.min(to,next??to));
    }throw Error('mountain clock did not converge');}
  function startLight(){need(!s.nativeActive&&!npc.status().started,'no setup after encountering the guard zone');
    const d=s.view('cleric').attempts.find(a=>a.adapterId==='mountain-light');if(!d)return false;
    const at=s.nextOwnTurnAt('cleric');s.scheduleOwnTurn({actorId:'cleric',at,sourceRef:REF});wait(at);
    const [q]=s.quotes('cleric',d);if(!q)return false;return {actionId:s.start(q),duration:q.duration};
  }
  function prepare(){const q=startLight();if(!q)return false;wait(s.now+q.duration);return true;}
  function enter(){need(source==='verified','unapproved adventure source');const now=Math.max(s.now,...ids.map(id=>s.nextOwnTurnAt(id)));wait(now);
    return s.startNative({zone:'outside',npcOperationId:'front-door'});}
  function result(){const state=npc.status(),material=[...state.material];
    if(source!=='verified')material.push({reason:'Mountain Door source not approved',sourceRef:ref('sentries')});
    const reached=ids.every(id=>Object.hasOwn(state.reached,id)),allOutside=ids.every(id=>at(id)==='outside'&&Object.hasOwn(state.departed,id)&&!h.party.actors.find(m=>m.id===id).actor.dead);
    const faults=s.assessment().executionFaults;
    if(state.started&&!s.nativeActive&&!state.finished&&!state.material.length&&!faults.length)material.push({reason:state.lastRound>=80?'Native 80-round observation horizon reached; continuing actions are unbound':'Native observation ended without a completed objective; continuation is unbound',sourceRef:REF});
    if(state.started&&!allOutside&&h.party.actors.some(m=>!m.actor.dead&&m.actor.hp===0))material.push({reason:'Living incapacitated member remains: carrying/dragging route and actual body load are unbound',sourceRef:ref('Carrying Capacity')});
    if(state.stopReason==='party-no-longer-active'&&!allOutside)material.push({reason:'The native scene stopped when no active party member remained; later enemy custody, transport and recovery routes are unbound',sourceRef:ref('door')});
    if(allOutside)finishedAt??=s.now;
    const qualified=source==='verified'&&!material.length&&!faults.length;
    return {at:s.now,finishedAt,runState:state.stopReason??(s.nativeActive?'in-progress':state.started?'observation-ended':'not-started'),state,actors:h.party.actors.map(m=>({id:m.id,at:at(m.id),point:npc.point(m.id),physicalPoint:npc.positions().find(p=>p.id===m.id).point,...health(m.actor),io:m.io.snapshot()})),
      objectives:{entrance:{met:qualified?reached:null,originalActors:[...ids],arrivals:state.reached},withdrawal:{met:qualified?reached&&allOutside:null,arrivals:state.departed,last:allOutside?Math.max(...Object.values(state.departed)):null}},
      score:null,ammunitionStorage:{item:'Arrows',container:'Quiver',carrier:held('Quiver'),remaining:stock.arrows},loans:{provider:'declared prepaid expedition loans',items:structuredClone(loans),replacementCp:loans.reduce((n,x)=>n+x.cp,0),
        carried:ids.map((id,i)=>({id,lb:loans.filter(q=>owner(q.id)===id).reduce((n,q)=>n+q.lb,0)+(held('spellbook')===id?3:0),capacity:binding.qualified[binding.picks[i]].strength*15})),
        spellbook:{holder:held('spellbook'),lb:3,sourceRef:binding.qualified[binding.picks[0]].bookRef}},
      coverage:{complete:false,rankEligible:false,routeVerified:qualified&&reached&&allOutside,sourceSnapshot:h.enrollment.sourceSnapshot,material,executionFaults:faults,limits,
        candidateGaps:['chimney descent/rope anchors','orc tunnel to Glitterhame','underwater entrance','disguise and opposed Deception','stealth past arrow slits','negotiation','bridge crossing and falling recovery','nonambulatory party transport','Eldritch Blast object attacks / door destruction','Command control options','item handoff and general manipulation','inter-PC progress messages with actual communication receipts','Disengage / Cunning Action Disengage choice binding',
          ...h.party.actors.flatMap(m=>m.sourceInventory.filter(g=>g.resource&&!['Light','Healing Word','Magic Missile','Sacred Flame','Eldritch Blast','Ray of Frost'].includes(g.resource)).map(g=>m.id+': '+g.resource))],
        characterGaps:[...h.party.gaps].map(s=>JSON.parse(s))}};
  }
  return Object.freeze({player:Object.freeze({ids,now:()=>s.now,view:id=>{need(ids.includes(id),'unknown PC');return s.view(id);},prepare,startLight,enter,wait,inCombat:()=>s.nativeActive,
    order(id,order){need(ids.includes(id)&&Object.keys(order).every(k=>['goal','pace','main'].includes(k))&&
      (order.goal===undefined||order.goal===null||['enter','withdraw','hold','doorway'].includes(order.goal))&&
      (order.pace===undefined||['ordinary','fast'].includes(order.pace))&&(order.main===undefined||['auto','wait','dodge'].includes(order.main)),'unbound own policy declaration');
      Object.assign(orders[id],order);}}),result,session:s,party:h.party,day:h.day,referee:{registry:npc,stock,hands,loose}});
}

export function playMountain(t,{prepare=true,until=480}={}){
  if(prepare)t.player.prepare();t.player.enter();
  while(t.player.inCombat()&&t.player.now()<until)t.player.wait(t.player.now()+1);
  return t.result();
}
