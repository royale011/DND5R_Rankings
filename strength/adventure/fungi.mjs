// Addressed 1B referee and bounded example route. No card score.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {openPartyBattle} from './party_battle.mjs';
import {able,need,obs,picks,ref,selected,loanItem,REF,TEST,transfer} from './fungi_turns.mjs';

const root=new URL('../',import.meta.url),edition=basename(fileURLToPath(root));
const read=n=>readFileSync(new URL(n,root)),sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=read('manifest.json');
need(sha(manifest)===edition,'wrong Seagrow address');
for(const [path,digest] of Object.entries(JSON.parse(manifest)))need(sha(read(path))===digest,'changed Seagrow member '+path);

const HOUR=3600, SIX=6*HOUR, DAY=24*HOUR; // Session zero is local noon.
const WINDOW=12*HOUR, DAWN=18*HOUR;
const tide=t=>Math.floor(t/SIX)%2===0?'low':'high';
const tideBoundary=t=>(Math.floor(t/SIX)+1)*SIX;
const dawn=t=>DAWN+DAY*(Math.floor((t-DAWN)/DAY)+1);
export const times=Object.freeze({'supply-window':WINDOW,'first-dawn':DAWN});
const ids=Object.freeze(['wizard','cleric','warlock','rogue']);
const accepted=(effects=[],information=[])=>({ok:true,effects,information});
const apply=(effects=[],payload=null,information=[])=>({ok:true,effects,apply:true,payload,information});
const refused=reason=>({ok:false,reason});
const give=(entityId,fromHolder,toHolder,at)=>({kind:'custody',entityId,fromHolder,toHolder,at});
const yes=value=>value?[{}]:[];
const holds=(id,holder)=>({id,kind:'item',holder});
const person=(id,zone)=>({id,kind:'passenger',zone});
const known={
  Molen:[['Sinensa','condition','ill'],['caves','odor','foul']],
  Hipsiz:[['odor','origin','crystal cave'],['Sinensa','condition','fell ill after entering the crystal cave'],
    ['crystal cave','vent','western end; sunlight is normally unpleasant to myconids']],
};
const contact=Object.keys(known);
const limits=Object.freeze([
  'Starts at the escorted inland cave threshold at local noon. B1/B2 are already secured; octopus, fungi, stirges, obtaining escort and outbound travel are outside this run. No full-chapter, population or rating claim.',
  'Authored flat B6 geometry, lightly obscured combat lines, 5-ft tool reach, short sheltered links and a dry exterior camp. DoSI fixes chamber contents and crystal effects, not these mapped distances. Depth variant changes physical distance alone.',
  'Low-tide foot lane only. High-tide rowing/swimming, alternate entrances and interruptions beyond the sheltered sites are unbound. Friendly B5 is an additional sheltered rest site in this binding.',
  'NPC average HP; 2 initial Drakes at level 1, 3 + 2 hatch reinforcements at level 2; MM (2014) Fire Snake. Surface cone/area, bounded movement, attacks, recharge, mixed damage, death burst, Heated Body and source defenses. No vertical/reaction play or full class options.',
  'Exact base level-1/2 projections, 1B mundane loan kit and no additional passive or ongoing damage defenses. Human/Skilled is the scenario damage qualifier, not a full species/origin simulation or change to the selected profile. Owned native spell payments with no free defense or slot substitution.',
  'One RAW strong whack, not the ordinary two-action project variant. Authored midnight closes only the same-day window. Source warrants a gift on presence at waking; late receipt or receipt implicating sleep, capacity or ongoing rest is unbound.',
  'Non-ambulatory evacuation, further attempts after a 24-round incomplete observation and brewing after Tarak accepts the morel require additional bindings.',
  'Prone persists after HP recovery. Native own turns stand using half Speed; local travel can stand and walk, or crawl at doubled movement cost. Extended overland crawling needs a separate pace binding.',
]);

export function openFungi({level=1,seed=1,geometry='near',policy='sweep',source='verified',...extra}={}){
  need(!Object.keys(extra).length&&[1,2].includes(level)&&['near','deep'].includes(geometry)&&
    ['sweep','rush'].includes(policy)&&['verified','unseen'].includes(source),'unbound Seagrow options');
  const ventFeet=geometry==='near'?35:65,stock={arrows:20},poison=new Set(),gaps=[];
  let h,s,registry,openedAt=null,awakeAt=null,giftAt=null,tarakAt=null,missedAt=null,nextTide=0,giftStatus='pending';
  const rests=new Map(),restRisks=new Map(),report=new Map(ids.map(i=>[i,[]])),link=new Map();
  const at=id=>s.position(id).at, actor=id=>h.party.actors.find(m=>m.id===id).actor;
  const clock=()=>s.now, group=z=>ids.every(id=>at(id)===z), nowAble=id=>able(actor(id));
  const path=[['threshold','b6',10,'B6'],['b6','threshold',10,'B6'],['vent','b6',ventFeet-5,'B6'],
    ['threshold','camp',90,'tide'],['camp','threshold',90,'tide'],
    ['threshold','b5',45,'B5'],['b5','threshold',45,'B5'],['camp','dragons-rest',7*5280,'travel'],
    ['dragons-rest','camp',7*5280,'travel']];
  const edges=path.map(([from,to,feet,k])=>({id:`${from}>${to}`,from,to,feet,sourceRef:ref(k)}));
  edges.push({id:'b6>vent',from:'b6',to:'vent',feet:ventFeet-5,sourceRef:REF});
  const zones=[...new Set(edges.flatMap(e=>[e.from,e.to]))].map(id=>({id,sourceRef:REF}));
  const entities=[person('Hipsiz','threshold'),person('Molen','threshold'),person('Sinensa','b5'),person('Tarak','dragons-rest'),holds('supplies','Sinensa')];
  // Authored expedition loan, not a build slot or a cash refund. Wizard's
  // source spellbook is a separate custody item, not additional purchases.
  const gearBy=new Map(),loanRows=[];
  function lend(id,name,entityId=name,quantity=1){
    const item=loanItem(name);
    entities.push(holds(entityId,id));
    loanRows.push({entityId,loanedTo:id,name,quantity,sourceRef:item.sourceRef,replacementCp:item.cp});
    return entityId;
  }
  for(const [i,pick] of picks[level].entries()){
    const id=ids[i],q=selected(pick),kit={};
    if(q.armor)kit.armor=lend(id,q.armor,`${id}-armor`);
    if(q.shield)kit.shield=lend(id,'Shield');
    if(i===0){kit.pouch=lend(id,'Component Pouch');entities.push(holds('spellbook',id));}
    if(i===3)for(const name of ['crowbar','Rapier','Shortbow','Arrows (20)'])lend(id,name,name,name==='Arrows (20)'?20:1);
    gearBy.set(id,kit);
  }
  const held=id=>s?s.position(id).holder:entities.find(e=>e.id===id)?.holder;
  const loans=()=>({provider:'Tarak (authored expedition loan)',sourceRef:REF,items:structuredClone(loanRows),
    budgetCp:loanRows.reduce((n,x)=>n+x.replacementCp,0),
    spellbook:{holder:held('spellbook'),sourceRef:selected(picks[level][0]).bookRef}});
  const gap=(reason,sourceRef=REF)=>{if(!gaps.some(g=>g.reason===reason))gaps.push({reason,sourceRef});};
  const adapters=[];
  const meta=(id,k,observes=[])=>({id,edition,sourceRef:ref(k),testRefs:TEST,observes,propose:()=>[]});
  function action(id,k,propose,resolve,{duration=()=>6,channel='main',onApply,observes}={}){
    adapters.push({...meta(id,k,observes),propose,precheck(o,d){const {adapterId,...args}=d;
      need(propose(o).some(x=>equal(x,args)),'Seagrow action unavailable from personal observations');
      return {channel,duration:duration(o,args),payment:null};},begin:()=>({ok:true}),resolve,...(onApply&&{apply:onApply})});
  }
  let serial=0;
  const scheduled=new Map();
  function schedule(id,t,k,payload={}){
    const key=`seagrow-${++serial}-${id}-${t}`;
    scheduled.set(key,{id,t,payload});
    s.schedule({adapterId:id,at:t,sourceRef:ref(k),key});
  }
  function world(id,k,resolve,onApply,observes=[]){
    adapters.push({...meta(id,k,observes),world(ctx){
      const row=scheduled.get(ctx.attempt.key);
      need(row&&row.id===id&&row.t===ctx.now&&scheduled.delete(ctx.attempt.key),'unbound Seagrow world occurrence');
      return resolve(ctx,row.payload);
    },...(onApply&&{apply:onApply})});
  }
  function record(to,by,rows,sourceRef,ctx){
    return rows.map(([subject,predicate,value])=>({subject,predicate,value,sourceRef,at:ctx.now,observedBy:[to],
      provenance:{from:by,recipient:to,method:contact.includes(by)?'rapport-spores':'spoken-report'}}));
  }
  function addFacts(ctx,{payload}){
    report.get(payload.to).push(...payload.facts.map(f=>({...f,sourceEvent:ctx.actionId})));
  }
  // Hipsiz is the prior escort. The 15-ft contact alcove contains Molen;
  // the adult's own Rapport pulse reaches both at +6s, not at enrollment.
  const connected=(id,peer,t)=>t<(link.get(id)??0)&&t<(link.get(peer)??0)&&at(id)==='threshold'&&at(peer)==='threshold';
  world('rapport-spores','adult',ctx=>{
    need(at('Hipsiz')==='threshold','Hipsiz not at the contact point');
    const linked=['Hipsiz','Molen',...ids.filter(id=>at(id)==='threshold')];
    return apply([obs('Hipsiz','rapport','spores-released')],{linked,until:ctx.now+HOUR},
      [{sourceRef:ref('adult'),radius:20,linkRange:30,targets:linked,expires:ctx.now+HOUR}]);
  },(_,{payload})=>{for(const id of payload.linked)link.set(id,payload.until);},['rapport']);
  action('ask-myconid','social',o=>o.visible.contacts.flatMap(name=>[{name,mention:'Tarak'},{name,mention:null}]),ctx=>{
    const {name}=ctx.attempt,id=ctx.actorId;
    if(!contact.includes(name)||!connected(id,name,ctx.now))return refused('Rapport out of range or expired');
    const detail={sourceRef:ref('social'),speaker:name,recipient:id,priorEscort:true};
    const facts=record(id,name,known[name],ref('social'),ctx);
    return apply([], {to:id,facts},[detail,...facts]);
  },{onApply:addFacts});
  action('share-report','social',o=>{
    const fact=o.facts.find(f=>f.subject==='odor'&&f.predicate==='origin');
    return fact?o.visible.companions.filter(to=>to!==o.actorId).map(to=>({to,topic:'odor'})):[];
  },ctx=>{
    const {to,topic}=ctx.attempt,from=ctx.actorId;
    const f=report.get(from).find(x=>x.subject===topic&&x.predicate==='origin');
    if(!f||from===to||at(from)!==at(to)||at(from)!=='threshold'||!nowAble(to)||h.party.rests.state(to).active)
      return refused('recipient cannot hear this report');
    const facts=record(to,from,[[f.subject,f.predicate,f.value]],f.sourceRef,ctx);
    return apply([],{to,facts},facts);
  },{onApply:addFacts});

  const localWalks=o=>edges.filter(e=>o.own.state.speed>0&&e.from===o.visible.at&&e.id!=='b6>vent'&&
    (e.to!=='b6'||e.from==='vent'||!o.visible.b6Visited&&(o.visible.canFollowOdor||o.facts.some(f=>f.subject==='odor')))&&
    (e.to!=='b5'||o.visible.cooperation==='friendly')&&
    (e.sourceRef!==ref('tide')||o.visible.tide==='low')&&
    (!['vent','b6'].includes(e.from)||o.visible.leaveB6)).flatMap(e=>[{to:e.to},
      ...(o.own.state.prone&&e.sourceRef!==ref('travel')?[{to:e.to,posture:'crawl'}]:[])]);
  const walkFeet=(e,id)=>e.feet+(e.id==='b6>threshold'?registry.exitFeet(id):0);
  const standCost=(id,speed)=>actor(id).prone?Math.floor(speed/2):0;
  const travelTime=(e,id,speed,posture)=>{
    const cost=posture==='crawl'?0:standCost(id,speed);
    return e.sourceRef===ref('travel')?2*HOUR+20*60+Math.ceil(6*cost/speed):
      Math.max(1,Math.ceil(6*(walkFeet(e,id)*(posture==='crawl'?2:1)+cost)/speed));
  };
  action('stand','prone',o=>yes(o.own.state.prone&&o.own.state.speed>0),ctx=>apply([],null,
    [{sourceRef:ref('prone'),movementSpent:standCost(ctx.actorId,ctx.own.state.speed),speed:ctx.own.state.speed}]),
    {channel:'movement',duration:o=>Math.ceil(6*standCost(o.actorId,o.own.state.speed)/o.own.state.speed),
      onApply:ctx=>{actor(ctx.actorId).prone=false;}});
  action('walk','travel',ctx=>localWalks(ctx),ctx=>{
    const id=ctx.actorId,from=at(id),to=ctx.attempt.to,edge=edges.find(e=>e.from===from&&e.to===to);
    const crawl=ctx.attempt.posture==='crawl',standing=!crawl&&actor(id).prone;
    if(!edge||ctx.now-ctx.startedAt!==travelTime(edge,id,ctx.own.state.speed,ctx.attempt.posture))return refused('route changed before arrival');
    if(edge.sourceRef===ref('tide')&&(tide(ctx.startedAt)!=='low'||ctx.now>=tideBoundary(ctx.startedAt)))return refused('low-tide lane flooded in transit');
    if(to==='b5'&&openedAt===null)return refused('unbound hostile sanctum entry');
    const effects=[transfer(from,to,id,ctx.positions)],details=[{sourceRef:edge.sourceRef,from,to,feet:walkFeet(edge,id),
      movementSpent:walkFeet(edge,id)*(crawl?2:1)+(standing?standCost(id,ctx.own.state.speed):0),
      posture:crawl?'crawl':'walk',standingCost:standing?standCost(id,ctx.own.state.speed):0,
      ...(crawl||standing?{postureSourceRef:ref(crawl?'crawl':'prone')}:{})}];
    const payload={standing,b6Entrance:from==='vent'&&to==='b6'};
    if(to==='b5'&&awakeAt!==null&&giftAt===null){
      return apply(effects,{...payload,late:true},[...details,{sourceRef:ref('ending'),receipt:'late-receipt-unbound',awakeAt}]);
    }
    return standing||payload.b6Entrance?apply(effects,payload,details):accepted(effects,details);
  },{channel:'exclusive',duration:(o,d)=>travelTime(edges.find(e=>e.from===o.visible.at&&e.to===d.to),o.actorId,o.own.state.speed,d.posture),
    onApply(ctx,{payload}){
      if(payload.standing)actor(ctx.actorId).prone=false;
      if(payload.b6Entrance)registry.returnToEntrance(ctx.actorId);
      if(payload.late){giftStatus='late-receipt-unbound';gap('Late receipt of Sinensa’s gift is not adjudicated by the waking event',ref('ending'));}
    }});

  world('tide-shift','tide',ctx=>accepted([obs('B1','tide',tide(ctx.now))]),undefined,['tide']);
  world('supply-window-closes','ending',ctx=>{
    need(ctx.now===WINDOW,'wrong original same-day window');
    return apply([obs('supplies','same-day',giftAt!==null&&giftAt<WINDOW?'received':'missed')]);
  },ctx=>{if(giftAt===null||giftAt>=WINDOW)missedAt=ctx.now;},['same-day']);
  world('sinensa-wakes','ending',ctx=>{
    if(openedAt===null||awakeAt!==null||dawn(openedAt)!==ctx.now)return accepted();
    const present=ids.filter(id=>at(id)==='b5');
    // Presence and ability to execute this specific custody transfer are not
    // the same predicate. Do not silently wake a sleeper or interrupt rest.
    const receiver=present.find(id=>nowAble(id)&&!h.party.rests.state(id).active)??null;
    const effects=[obs('Sinensa','consciousness','awake')];
    if(receiver){need(held('supplies')==='Sinensa','missing Sinensa morel custody');effects.push(give('supplies','Sinensa',receiver,'b5'));}
    const status=receiver?'received':present.length?'present-receipt-unbound':'absent-at-waking';
    return apply(effects,{receiver,status},[{sourceRef:ref('ending'),item:'ruby morel',present,receiver,status}]);
  },(ctx,{payload})=>{
    awakeAt=ctx.now;giftStatus=payload.status;
    if(payload.receiver)giftAt=ctx.now;
    if(payload.status==='present-receipt-unbound')gap('Present at waking; receipt involving sleep, an active rest or incapacitation needs adjudication',ref('ending'));
  },['consciousness']);
  action('deliver-morel','ending',o=>yes(o.visible.at==='dragons-rest'&&o.visible.morel==='in-hand'),ctx=>{
    if(at(ctx.actorId)!=='dragons-rest'||held('supplies')!==ctx.actorId||at('Tarak')!=='dragons-rest')return refused('no morel at Tarak');
    return apply([give('supplies',ctx.actorId,'Tarak','dragons-rest')]);
  },{onApply:ctx=>{tarakAt=ctx.now;}});
  world('cave-rest-exposure','features',(ctx,payload)=>{
    const {id,place,event}=payload;
    need(restRisks.delete(event.id)&&at(id)===place&&event.at===ctx.now&&event.actorId===id&&event.kind==='long-rest',
      'environmental rest boundary did not match the completed period');
    if(place==='threshold'&&(openedAt===null||openedAt>=ctx.now)){
      const face=h.day.r.die(20),modifier=actor(id).p.save[2],dc=13,passed=face+modifier>=dc,condition=!passed||poison.has(id);
      return apply([obs(id,'poisoned',condition?'yes':'no')],{id,condition},[{sourceRef:ref('features'),restId:event.id,actorId:id,dc,face,modifier,passed}]);
    }
    return apply([obs(id,'poisoned','no')],{id,condition:false},[{sourceRef:ref('features'),restId:event.id,actorId:id,freshAir:true}]);
  },(_,{payload})=>{if(payload.condition)poison.add(payload.id);else poison.delete(payload.id);},['poisoned']);

  const members=picks[level].map((pick,i)=>{const id=ids[i],kit=gearBy.get(id),has=k=>!!kit[k]&&held(kit[k])===id;
    const inventory=()=>({held:entities.filter(e=>e.kind==='item'&&held(e.id)===id).map(e=>e.id),canSpeak:true,freeHand:true,
      wearingArmor:has('armor'),usingShield:has('shield'),componentPouch:has('pouch'),
      ...(i===3&&{arrows:held('Arrows (20)')===id?stock.arrows:0})});
    return {id,pick,zone:'threshold',lastLongRestFinished:null,inventory:{read:()=>{
      const pack=inventory();return {revision:JSON.stringify(pack),...pack};},
      readableBook:()=>id==='wizard'&&held('spellbook')===id,armorHistory:()=>({actorId:id,donCount:0}),
      allows:(_n,c)=>i!==3&&c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&has('pouch'))}};
  });
  h=openPartyBattle({members,seed,fungi:{edition,ventFeet,poison,policy,stock,sourceStatus:()=>source==='verified',onClear:t=>{openedAt=t;}},
    bindScene({npcRegistry}){
      registry=npcRegistry;
      return {scene:{zones,edges,entities,adapters,verification:{sourceRef:REF,times},
        briefing:{request:'Tarak asked about rare fungi; the party reached the escorted cave threshold at noon.',
          route:'Dry stairs/low-tide foot lane; prior B1/B2 clearance and escort are outside this run.'},
        geometry:{sense({actorId,now,positions}){
          const z=positions.find(x=>x.id===actorId).at,interior=!['camp','dragons-rest'].includes(z),inB6=z==='b6'||z==='vent';
          const local=inB6&&registry.started()&&source==='verified'?registry.read(actorId):null;
          return {at:z,tide:tide(now),light:local?.light??(interior?'dim-fungi':'day-dependent'),poisoned:poison.has(actorId),
            ...(z==='threshold'&&{canFollowOdor:true,b6Visited:registry.started(),cooperation:openedAt===null?'escorted':'friendly'}),
            contacts:z==='threshold'?contact.filter(peer=>connected(actorId,peer,now)):[],
            companions:ids.filter(id=>positions.some(p=>p.id===id&&p.at===z)),
            morel:held('supplies')===actorId?'in-hand':null,
            ...(z==='b5'&&{sinensa:awakeAt===null?'unconscious':'awake'}),
            ...(local&&{b6:local,leaveB6:registry.state().verifiedFinish&&registry.state().active.length===0})};
        }}},facts:id=>report.get(id)};
    }});
  s=h.session;
  schedule('rapport-spores',6,'adult');schedule('supply-window-closes',WINDOW,'ending');
  // Player.wait is the scene clock broker (Session/Day underneath): queue
  // every tide and dawn boundary before traversing it, even during rest.
  function wait(to){
    need(Number.isSafeInteger(to)&&to>=clock(),'invalid Seagrow wait');
    while(nextTide<=to){
      schedule('tide-shift',nextTide,'tide');
      if(nextTide>=DAWN&&(nextTide-DAWN)%DAY===0)schedule('sinensa-wakes',nextTide,'ending');
      nextTide+=SIX;
    }
    return s.advanceTo(to);
  }
  const view=id=>{need(ids.includes(id),'only party decision observations');const v=s.view(id);
    return {...v,attempts:s.nativeActive||h.party.rests.state(id).active?[]:v.attempts};};
  function start(id,d){
    need(view(id).attempts.some(a=>equal(a,d)),'not an observed Seagrow declaration');
    const [q]=s.quotes(id,d);s.start(need(q,'no Seagrow action quote'));return q.duration;
  }
  function enterB6(){
    need(group('b6'),'team not at crystal cave');
    return s.startNative({zone:'b6',npcOperationId:'seagrow-b6'});
  }
  function restStart(id,kind){
    need(ids.includes(id),'only party rest actors');
    const place=at(id);
    need(['threshold','camp','dragons-rest'].includes(place)||place==='b5'&&openedAt!==null,'rest location is outside the bound route');
    h.party.rests.begin(id,kind);rests.set(id,place);
  }
  function restFinish(id){
    const place=rests.get(id);need(place&&at(id)===place,'no rest at this site');
    const r=h.party.rests.finish(id);
    if(r.status!=='finished')return r;
    rests.delete(id);const result=h.party.rests.apply(r.recovery);
    if(result.status==='applied'&&result.event.kind==='long-rest'){
      restRisks.set(result.event.id,result.event);
      schedule('cave-rest-exposure',clock(),'features',{id,place,event:result.event});wait(clock());
    }
    return result;
  }
  function result(){
    const b=registry.state(),missing=[...gaps],assessment=s.assessment();
    if(!b.started)missing.push({reason:'No verified B6 initiative',sourceRef:ref('B6')});
    else if(!s.nativeActive&&!b.verifiedFinish)missing.push({reason:'B6 stopped before authored observation resolved',sourceRef:ref('B6')});
    else if(b.verifiedFinish&&openedAt!==null&&ids.some(i=>!nowAble(i)))missing.push({reason:'Non-ambulatory evacuation not bound',sourceRef:REF});
    return {at:clock(),battle:b,openedAt,awakeAt,giftAt,giftStatus,tarakAt,morel:s.position('supplies'),poisoned:[...poison],loans:loans(),
      sameDay:{window:WINDOW,received:giftAt!==null&&giftAt<WINDOW,missed:missedAt!==null,missedAt},
      coverage:{rankEligible:false,complete:false,routeVerified:tarakAt!==null&&b.verifiedFinish&&!missing.length&&assessment.scorable,
        executionFaults:assessment.executionFaults,material:missing,sourceSnapshot:h.enrollment.sourceSnapshot,limits,bounds:REF}};
  }
  wait(0);
  return Object.freeze({player:Object.freeze({ids,now:clock,view,start,wait,enterB6,restStart,restFinish}),
    result,session:s,day:h.day,party:h.party});
}

export function playFungi(trial,{camp=true,attend=true,armor=false}={}){
  const p=trial.player;
  const opt=(id,adapterId,match=()=>true)=>p.view(id).attempts.find(a=>a.adapterId===adapterId&&match(a));
  const act=(id,a)=>a?p.start(id,a):0;
  const doOne=(id,a)=>p.wait(p.now()+act(id,a));
  const groupWalk=(to,which=p.ids)=>{
    const actions=which.map(id=>opt(id,'walk',a=>a.to===to));
    if(!actions.every(Boolean))return false;
    p.wait(p.now()+Math.max(...which.map((id,i)=>act(id,actions[i]))));
    return which.every(id=>p.view(id).observation.visible.at===to);
  };
  const [w,,k]=p.ids;
  p.wait(p.now()+6);
  doOne(k,opt(k,'ask-myconid',a=>a.name==='Hipsiz'&&a.mention==='Tarak'));
  doOne(k,opt(k,'share-report',a=>a.to===w));
  if(armor)doOne(w,opt(w,'self-mage-armor'));
  if(!groupWalk('b6')||!p.enterB6())return trial.result();
  while(trial.session.nativeActive)p.wait(p.now()+1);
  if(!p.ids.every(id=>p.view(id).observation.own.state.hp>0)||trial.result().openedAt===null)return trial.result();
  const atVent=p.ids.filter(id=>p.view(id).observation.visible.at==='vent');
  if(atVent.length&&!groupWalk('b6',atVent)||!groupWalk('threshold'))return trial.result();
  if(camp){
    if(!groupWalk('camp'))return trial.result();
    for(const id of p.ids)p.restStart(id,'long');
    p.wait(p.now()+8*HOUR);
    for(const id of p.ids)p.restFinish(id);
    if(tide(p.now())==='high')p.wait(tideBoundary(p.now()));
    if(attend&&!groupWalk('threshold'))return trial.result();
  }
  const rise=dawn(trial.result().openedAt);
  if(attend&&!groupWalk('b5'))return trial.result();
  p.wait(Math.max(p.now(),rise));
  if(!attend)return trial.result();
  if(!groupWalk('threshold'))return trial.result();
  if(tide(p.now())==='high')p.wait(tideBoundary(p.now()));
  if(!groupWalk('camp')||!groupWalk('dragons-rest'))return trial.result();
  const carrier=p.ids.find(id=>opt(id,'deliver-morel'));
  if(carrier)doOne(carrier,opt(carrier,'deliver-morel'));
  return trial.result();
}
