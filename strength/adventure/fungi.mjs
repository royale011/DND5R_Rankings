// Addressed 1B referee and bounded example route. Conditional results only.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {Dice} from './native.mjs';
import {healAmount} from './native-battle.mjs';
import {openPartyBattle} from './party_battle.mjs';
import {able,need,obs,picks,ref,selected,loanItem,REF,TEST,transfer} from './fungi_turns.mjs';
import {seagrowResult} from './fungi_goals.mjs';
import {bindMorel} from './fungi_gift.mjs';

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
  'Book waking gift and one strong whack are distinct from the deferred offer and two-action project fixtures. Midnight closes only the same-day window.',
  'Shared loan weapons/tools are initially in accessible carrying places; only the Rogue initially wields the Rapier. A worn shield occupies a hand and is not automatically doffed on unconsciousness. Noncombat handling occurs in declared assembly positions; native handling uses the actual B6 points.',
  'Ordinary free object interaction and Utilize are separate budgets. Shortbow attacks require two hands, with one weapon equip/unequip bound to the actual Attack. Shield doffing, contested taking, other focus/invocation grants and opportunity-attack movement need additional bindings.',
  'Non-ambulatory evacuation, further attempts after a 24-round incomplete observation and brewing after Tarak accepts the morel require additional bindings.',
  'Prone persists after HP recovery. Native own turns stand using half Speed; local travel can stand and walk, or crawl at doubled movement cost. Extended overland crawling needs a separate pace binding.',
]);

export function openFungi({level=1,seed=1,geometry='near',policy='sweep',source='verified',command='none',
  blockage='book',gift='book',longRest='available',pursuit='hold',observeUntil=null,...extra}={}){
  need(['hold','active'].includes(pursuit)&&!Object.keys(extra).length&&[1,2].includes(level)&&['near','deep'].includes(geometry)&&
    ['none','Halt','Drop'].includes(command)&&['sweep','rush'].includes(policy)&&['verified','unseen'].includes(source)&&
    ['book','project'].includes(blockage)&&['book','deferred'].includes(gift)&&['available','unavailable'].includes(longRest),'unbound Seagrow options');
  // A finite observation horizon is optional and never the supply deadline.
  need(observeUntil===null||Number.isSafeInteger(observeUntil)&&observeUntil>DAWN,'observation must include first dawn');
  const ventFeet=geometry==='near'?35:65,stock={arrows:20},poison=new Set(),gaps=[],overnight=[];
  let h,s,registry,openedAt=null,tarakAt=null,missedAt=null,nextTide=0;
  const rests=new Map(),restRisks=new Map(),report=new Map(ids.map(i=>[i,[]])),link=new Map();
  const at=id=>s.position(id).at, actor=id=>h.party.actors.find(m=>m.id===id).actor;
  const clock=()=>s.now, group=z=>ids.every(id=>at(id)===z), nowAble=id=>able(actor(id));
  const rest=id=>h.party.rests.state(id);
  const restAllowed=(id,kind)=>{
    need(kind!=='long'||longRest==='available','no lawful long-rest opportunity in this project condition');
    const z=at(id);
    need(['threshold','camp','dragons-rest'].includes(z)||z==='b5'&&openedAt!==null,'rest location is outside the bound route');
  };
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
  const rawPosition=id=>s?s.position(id):{...entities.find(e=>e.id===id),at:'threshold'};
  const place=id=>s?.nativeActive?registry?.position(id)??rawPosition(id):rawPosition(id);
  const held=id=>place(id)?.holder;
  const staging={wizard:[0,-5],cleric:[5,0],warlock:[5,-5],rogue:[0,0]};
  const hands=new Map(ids.map(id=>[id,new Set(id==='rogue'?['Rapier']:[])])),ground=new Map(),travelActions=new Map();
  const moving=id=>{const actionId=travelActions.get(id);if(!actionId)return false;
    if(s.audit().some(e=>e.actionId===actionId&&['completion','failure','interruption'].includes(e.type))){travelActions.delete(id);return false;}return true;};
  const movable=new Map([['crowbar',{type:'tool',strongWhack:true}],['Rapier',{type:'weapon',strongWhack:true}],
    ['Shortbow',{type:'weapon',strongWhack:true}],['Arrows (20)',{type:'ammunition',strongWhack:false}],['Component Pouch',{type:'component-pouch',strongWhack:false}],
    ['spellbook',{type:'book',strongWhack:false}],['supplies',{type:'supply',strongWhack:false}]]);
  const point=id=>['b6','vent'].includes(place(id)?.at)&&registry?registry.point(id):[...staging[id]];
  const freeHands=id=>2-hands.get(id).size-Number(!!gearBy.get(id).shield&&held(gearBy.get(id).shield)===id);
  const samePlace=(a,b)=>a===b||['b6','vent'].includes(a)&&['b6','vent'].includes(b);
  const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
  function itemPoint(id){const p=place(id);return p.holder?point(p.holder):ground.get(id)?.point;}
  function itemsFor(id){
    const z=place(id).at;
    return [...movable].filter(([name])=>{const p=place(name);return p&&samePlace(p.at,z)&&(!p.holder||ids.includes(p.holder))&&(!p.holder||p.holder===id||!moving(p.holder))&&itemPoint(name);})
      .map(([name,meta])=>{const p=place(name);return {id:name,name,...meta,holder:p.holder,at:p.at,point:[...itemPoint(name)],
        placement:p.holder?(hands.get(p.holder).has(name)?'held':'stowed'):'ground',accessible:true};});
  }
  function itemEffects(item,from,to){
    const p=place(item),a=p.at,b=place(to).at;
    if(a===b)return [give(item,from,to,a)];
    need(samePlace(a,b),'unbound cross-site object handling');
    // B6/vent are landmarks, not a ban on physically handing across a 5-ft
    // boundary. Move only this object over the existing local edge, then hold.
    return [...(from===null?[]:[give(item,from,null,a)]),
      {kind:'transfer',mode:'movement',from:a,to:b,edgeId:`${a}>${b}`,ids:[item],capacity:0,loads:[{id:item,units:0}]},give(item,null,to,b)];
  }
  function manipulate(id,kind,item,to=null){
    need(movable.has(item),'unbound item or armor/shield handling');
    const p=place(item),own=place(id),meta=movable.get(item),inHand=hands.get(id).has(item);
    let effects=[],receiver=id;
    if(kind==='stow')need(p.holder===id&&inHand,'item not in own hand');
    else if(kind==='draw')need(p.holder===id&&!inHand&&freeHands(id)>0,'no own accessible item or free hand');
    else if(kind==='give'){
      need(p.holder===id&&inHand&&ids.includes(to)&&to!==id&&nowAble(to)&&!moving(to)&&freeHands(to)>0&&
        samePlace(own.at,place(to).at)&&dist(point(id),point(to))<=5+1e-8,'handoff needs an adjacent able receiver and an empty hand');
      receiver=to;effects=itemEffects(item,id,to);
    }else if(kind==='take'){
      need(p.holder!==id&&(!p.holder||!moving(p.holder))&&freeHands(id)>0&&samePlace(own.at,p.at)&&dist(point(id),itemPoint(item))<=5+1e-8&&
        (p.holder===null||ids.includes(p.holder)&&!hands.get(p.holder).has(item)),'item not locally reachable and accessible; taking a held item requires its giver');
      if(p.holder===null)need(ground.get(item)?.zone===p.at,'unbound dropped-item position');
      effects=itemEffects(item,p.holder,id);
    }else throw Error('unbound manipulation');
    return {effects,detail:{action:kind+'-item',actorId:id,item,to:kind==='give'?to:null,fromHolder:p.holder,
      sourceRef:ref('interaction'),reach:kind==='give'?dist(point(id),point(to)):kind==='take'?dist(point(id),itemPoint(item)):0},
      apply(){
        if(kind==='stow')hands.get(id).delete(item);
        else {if(p.holder)hands.get(p.holder).delete(item);hands.get(receiver).add(item);}
      }};
  }
  const equipment={position:place,point,items:itemsFor,freeHands,hands:id=>[...hands.get(id)],
    canWhack:(id,item)=>movable.get(item)?.strongWhack&&held(item)===id&&hands.get(id).has(item),
    manipulate,
    drop(id){
      const z=place(id).at,xy=point(id),items=[...hands.get(id)];
      for(const name of items){need(held(name)===id,'unbound held-item custody');ground.set(name,{zone:z,point:[...xy]});}
      hands.get(id).clear();
      return {effects:items.map(name=>give(name,id,null,z)),detail:{action:'drop-held-items',actorId:id,items,point:xy,sourceRef:ref('unconscious')}};
    }};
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
  const objectUses=new Map();
  const availableHandling=o=>!['b6','vent'].includes(o.visible.at)||o.visible.leaveB6;
  function handlingOffers(o){
    if(!availableHandling(o))return [];
    const offers=[];
    for(const item of o.visible.items){
      if(item.holder===o.actorId){
        if(item.placement==='held'){
          offers.push({kind:'stow',item:item.id});
          for(const to of ids.filter(id=>id!==o.actorId&&s&&samePlace(at(id),o.visible.at)&&nowAble(id)&&!moving(id)&&freeHands(id)>0&&dist(point(id),point(o.actorId))<=5+1e-8))offers.push({kind:'give',item:item.id,to});
        }else if(o.visible.freeHands>0)offers.push({kind:'draw',item:item.id});
      }else if(item.placement!=='held'&&o.visible.freeHands>0&&dist(o.visible.point,item.point)<=5+1e-8)offers.push({kind:'take',item:item.id});
    }
    const turn=s.currentTurn(o.actorId),free=!turn||objectUses.get(o.actorId)!==turn.id;
    return offers.flatMap(a=>[...(free?[{...a,channel:'object'}]:[]),{...a,channel:'main'}]);
  }
  adapters.push({...meta('handle-item','interaction'),propose:handlingOffers,precheck(o,d){const {adapterId,...a}=d;
    need(handlingOffers(o).some(x=>equal(x,a)),'not an observed local object interaction');
    return {channel:d.channel==='object'?'free':'main',duration:d.channel==='object'?0:6,payment:null};
  },begin:()=>({ok:true}),resolve(ctx){
    const turn=s.currentTurn(ctx.actorId);
    if(!turn||ctx.attempt.channel==='object'&&objectUses.get(ctx.actorId)===turn.id)return refused('no unused own-turn object interaction');
    const {adapterId,...wanted}=ctx.attempt;
    if(!handlingOffers(s.view(ctx.actorId).observation).some(x=>equal(x,wanted)))return refused('local handling conditions changed');
    const op=manipulate(ctx.actorId,ctx.attempt.kind,ctx.attempt.item,ctx.attempt.to);
    return apply(op.effects,{turn:turn.id},[op.detail]);
  },apply(ctx,{payload}){
    manipulate(ctx.actorId,ctx.attempt.kind,ctx.attempt.item,ctx.attempt.to).apply();
    if(ctx.attempt.channel==='object')objectUses.set(ctx.actorId,payload.turn);
  }});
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
  // In the cleared room only, the stable party can wait together. Measuring
  // from confirmed combat end is conservative. No rest or treatment is assumed.
  const wakes=new Map(),recoveries=[];
  const clearRoom=()=>!s.nativeActive&&openedAt!==null&&registry.state().verifiedFinish&&!registry.state().active.length;
  world('stable-return','stable return',(ctx,{id,hours,origin})=>{
    const a=actor(id);
    need(wakes.get(id)===ctx.now&&ctx.now===origin+hours*HOUR,'unbound stable interval');
    if(!clearRoom()||!['b6','vent'].includes(at(id))||a.dead||!a.stable||a.hp!==0)return accepted();
    return apply([],{id,hours},[{subject:id,sourceRef:ref('stable return'),hours,from:0,to:1}]);
  },(ctx,{payload:{id,hours}})=>{
    const a=actor(id);
    need(healAmount(a,1)===1,'stable recovery without missing HP');
    recoveries.push({id,hours,at:ctx.now,hp:a.hp,prone:a.prone});
  });
  function waitForStable(){
    if(!clearRoom())return false;
    const pending=ids.filter(id=>!actor(id).dead&&actor(id).hp===0);
    if(!pending.length||!pending.every(id=>actor(id).stable&&['b6','vent'].includes(at(id))))return false;
    for(const id of pending)if(!wakes.has(id)){
      const hours=new Dice(seed^0x35b2ce7f^Math.imul(ids.indexOf(id)+1,0x6e624eb7)).die(4);
      const when=clock()+hours*HOUR;
      wakes.set(id,when);
      schedule('stable-return',when,'stable return',{id,hours,origin:clock()});
    }
    const next=Math.min(...pending.map(id=>wakes.get(id)));
    if(next<=clock())return false;
    wait(next);return true;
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
    if(!f||from===to||at(from)!==at(to)||at(from)!=='threshold'||!nowAble(to)||rest(to).active)
      return refused('recipient cannot hear this report');
    const facts=record(to,from,[[f.subject,f.predicate,f.value]],f.sourceRef,ctx);
    return apply([],{to,facts},facts);
  },{onApply:addFacts});

  const morel=bindMorel({deferred:gift==='deferred',ids,at,held,hands,nowAble,moving,freeHands,rest,
    unoccupied:id=>s.permitsRest(id),ref,obs,give,yes,apply,accepted,refused,world,action,gap});
  const localWalks=o=>edges.filter(e=>o.own.state.speed>0&&e.from===o.visible.at&&e.id!=='b6>vent'&&
    (e.to!=='b6'||e.from==='vent'||!o.visible.b6Visited&&(o.visible.canFollowOdor||o.facts.some(f=>f.subject==='odor')))&&
    (e.to!=='b5'||o.visible.cooperation==='friendly')&&
    (e.sourceRef!==ref('tide')||o.visible.tide==='low')&&
    (!['vent','b6'].includes(e.from)||o.visible.leaveB6)).flatMap(e=>[{to:e.to},
      ...(o.own.state.prone&&e.sourceRef!==ref('travel')?[{to:e.to,posture:'crawl'}]:[])]);
  const walkFeet=(e,id)=>e.id==='vent>b6'?registry.exitFeet(id):e.feet+(e.id==='b6>threshold'?registry.exitFeet(id):0);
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
    if(gift==='book'&&to==='b5'&&morel.awakeAt!==null&&morel.giftAt===null){
      return apply(effects,{...payload,late:true},[...details,{sourceRef:ref('ending'),receipt:'late-receipt-unbound',awakeAt:morel.awakeAt}]);
    }
    return standing||payload.b6Entrance?apply(effects,payload,details):accepted(effects,details);
  },{channel:'exclusive',duration:(o,d)=>travelTime(edges.find(e=>e.from===o.visible.at&&e.to===d.to),o.actorId,o.own.state.speed,d.posture),
    onApply(ctx,{payload}){
      if(payload.standing)actor(ctx.actorId).prone=false;
      if(payload.b6Entrance)registry.returnToEntrance(ctx.actorId);
      if(payload.late)morel.lateArrival();
    }});

  world('tide-shift','tide',ctx=>accepted([obs('B1','tide',tide(ctx.now))]),undefined,['tide']);
  world('supply-window-closes','ending',ctx=>{
    need(ctx.now===WINDOW,'wrong original same-day window');
    return apply([obs('supplies','same-day',morel.giftAt!==null&&morel.giftAt<WINDOW?'received':'missed')]);
  },ctx=>{if(morel.giftAt===null||morel.giftAt>=WINDOW)missedAt=ctx.now;},['same-day']);
  world('overnight-check','overnight-check',ctx=>{
    const footLane=tide(ctx.now)==='low'?'open':'flooded';
    const recovered=h.party.rests.history().filter(e=>e.type==='recovery-applied'&&e.event.kind==='long-rest'&&e.at>ctx.now-DAY)
      .map(e=>({actorId:e.actorId,restId:e.event.id,at:e.at}));
    const detail={sourceRef:ref('overnight-check'),tideRef:ref('tide'),restRef:ref('rest'),at:ctx.now,footLane,longRest,recovered,
      inProgress:ids.filter(id=>rest(id).active?.kind==='long')};
    return apply([obs('B1','foot-lane',footLane)],detail,[detail]);
  },(_,{payload})=>overnight.push(payload),['foot-lane']);
  morel.bind(now=>openedAt!==null&&dawn(openedAt)===now);
  action('deliver-morel','ending',o=>yes(o.visible.at==='dragons-rest'&&o.visible.morel==='in-hand'),ctx=>{
    if(at(ctx.actorId)!=='dragons-rest'||held('supplies')!==ctx.actorId||at('Tarak')!=='dragons-rest')return refused('no morel at Tarak');
    return apply([give('supplies',ctx.actorId,'Tarak','dragons-rest')]);
  },{onApply:ctx=>{tarakAt=ctx.now;hands.get(ctx.actorId).delete('supplies');}});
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
    const inventory=()=>({carried:entities.filter(e=>e.kind==='item'&&held(e.id)===id).map(e=>e.id),held:[...hands.get(id)],freeHands:freeHands(id),canSpeak:true,freeHand:freeHands(id)>0,
      wearingArmor:has('armor'),usingShield:has('shield'),componentPouch:held('Component Pouch')===id,
      ...(i===3&&{arrows:held('Arrows (20)')===id?stock.arrows:0})});
    const focusGrants=new Set(selected(pick).wizardFocusGrants);
    const ownWizardSpell=(spell,g)=>{
      if(id!=='wizard'||g?.resource!==spell||typeof g.id!=='string')return false;
      let key;try{key=JSON.parse(g.id);}catch{return false;}
      return Array.isArray(key)&&key.length===3&&key[0]===id&&key[1]===selected(pick).profileRef&&focusGrants.has(key[2]);
    };
    const components=(spell,c,g)=>{
      const free=freeHands(id)>0;
      const focus=ownWizardSpell(spell,g)&&held('spellbook')===id&&hands.get(id).has('spellbook');
      const material=c.materials.length>0&&c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&
        (focus||held('Component Pouch')===id&&free));
      // A focus hand can perform S with that spell's M. S-only still needs a
      // free hand, and a carried book is not an in-hand spellcasting focus.
      return (!c.materials.length||material)&&(!c.somatic||free||material&&focus);
    };
    return {id,pick,zone:'threshold',lastLongRestFinished:null,inventory:{read:()=>{
      const pack=inventory();return {revision:JSON.stringify(pack),...pack};},
      readableBook:()=>id==='wizard'&&held('spellbook')===id,armorHistory:()=>({actorId:id,donCount:0}),
      allows:components}};
  });
  h=openPartyBattle({members,seed,fungi:{edition,ventFeet,poison,pursuit,policy,command,stock,equipment,blockage,restAllowed,
    sourceStatus:()=>source==='verified',onClear:t=>{openedAt=t;}},
    bindScene({npcRegistry}){
      registry=npcRegistry;
      return {scene:{zones,edges,entities,adapters,verification:{sourceRef:REF,times},
        deadline:observeUntil===null?null:{at:observeUntil,sourceRef:REF},
        briefing:{request:'Tarak asked about rare fungi; the party reached the escorted cave threshold at noon.',
          route:'Dry stairs/low-tide foot lane; prior B1/B2 clearance and escort are outside this run.',
          prior:{lowTideEveryHours:12,highTideAfterHours:6,firstDawn:DAWN,daySeconds:DAY,longRest,longRestRef:ref('rest-opportunity'),
            sharedKit:'party members consent to taking accessible stowed expedition loans; held items require their giver'}},
        geometry:{sense({actorId,now,positions}){
          const z=positions.find(x=>x.id===actorId).at,interior=!['camp','dragons-rest'].includes(z),inB6=z==='b6'||z==='vent';
          const local=inB6&&registry.started()&&source==='verified'?registry.read(actorId):null;
          return {at:z,point:point(actorId),items:itemsFor(actorId),hands:[...hands.get(actorId)],freeHands:freeHands(actorId),tide:tide(now),light:local?.light??(interior?'dim-fungi':'day-dependent'),poisoned:poison.has(actorId),
            ...(z==='threshold'&&{canFollowOdor:true,b6Visited:registry.started(),cooperation:openedAt===null?'escorted':'friendly'}),
            contacts:z==='threshold'?contact.filter(peer=>connected(actorId,peer,now)):[],
            companions:ids.filter(id=>positions.some(p=>p.id===id&&p.at===z)),
            morel:held('supplies')===actorId?(hands.get(actorId).has('supplies')?'in-hand':'carried'):null,
            ...(z==='b5'&&morel.visible(actorId)),
            ...(local&&{b6:local,leaveB6:registry.state().verifiedFinish&&registry.state().active.length===0})};
        }}},facts:id=>report.get(id)};
    }});
  s=h.session;
  schedule('rapport-spores',6,'adult');schedule('supply-window-closes',WINDOW,'ending');
  // Player.wait is the scene clock broker (Session/Day underneath): queue
  // every tide and dawn boundary before traversing it, even during rest.
  function wait(to){
    need(Number.isSafeInteger(to)&&to>=clock(),'invalid Seagrow wait');
    while(nextTide<=to&&(observeUntil===null||nextTide<observeUntil)){
      schedule('tide-shift',nextTide,'tide');
      if(nextTide>=DAWN&&(nextTide-DAWN)%DAY===0){
        schedule('overnight-check',nextTide,'overnight-check');
        schedule('sinensa-wakes',nextTide,'ending');
      }
      nextTide+=SIX;
    }
    return s.advanceTo(to);
  }
  const view=id=>{need(ids.includes(id),'only party decision observations');const v=s.view(id);
    return {...v,attempts:s.nativeActive||rest(id).active?[]:v.attempts};};
  function start(id,d){
    need(view(id).attempts.some(a=>equal(a,d)),'not an observed Seagrow declaration');
    if(d.adapterId==='walk'&&d.to==='b6'&&at(id)==='threshold'){
      const enterAt=Math.max(s.now,...ids.map(who=>s.nextOwnTurnAt(who)));if(enterAt>s.now)wait(enterAt);
    }
    if(!['walk','stand','receive-morel'].includes(d.adapterId)&&!s.currentTurn(id)){
      const at=s.nextOwnTurnAt(id);s.scheduleOwnTurn({actorId:id,at,sourceRef:ref('interaction')});wait(at);
    }
    const [q]=s.quotes(id,d);const actionId=s.start(need(q,'no Seagrow action quote'));if(d.adapterId==='walk')travelActions.set(id,actionId);return q.duration;
  }
  function enterB6(){
    need(group('b6'),'team not at crystal cave');
    const at=Math.max(s.now,...ids.map(id=>s.nextOwnTurnAt(id)));if(at>s.now)wait(at);
    return s.startNative({zone:'b6',npcOperationId:'seagrow-b6'});
  }
  function restStart(id,kind){
    need(ids.includes(id),'only party rest actors');
    restAllowed(id,kind);
    const place=at(id);
    // The expedition puts handheld gear back in its accessible carrying
    // places before rest, paying real interactions and elapsed own windows.
    for(const item of [...hands.get(id)]){
      const d=view(id).attempts.find(a=>a.adapterId==='handle-item'&&a.kind==='stow'&&a.item===item&&a.channel==='object')??
        view(id).attempts.find(a=>a.adapterId==='handle-item'&&a.kind==='stow'&&a.item===item);
      need(d,'rest gear handling is unbound');const duration=start(id,d);wait(clock()+duration);
    }
    const ready=s.nextOwnTurnAt(id);if(ready>s.now)wait(ready);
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
    const b=registry.state(),missing=[...gaps,...morel.pendingGaps()],assessment=s.assessment();
    if(!b.started)missing.push({reason:'No verified B6 initiative',sourceRef:ref('B6')});
    else if(!s.nativeActive&&!b.verifiedFinish)missing.push({reason:'B6 stopped before authored observation resolved',sourceRef:ref('B6')});
    else if(b.verifiedFinish&&openedAt!==null&&ids.some(i=>!nowAble(i)))missing.push({reason:'Non-ambulatory evacuation not bound',sourceRef:REF});
    const living=ids.filter(i=>!actor(i).dead);
    const safeReturn=tarakAt!==null&&clearRoom()&&living.length>0&&living.every(i=>nowAble(i)&&at(i)==='dragons-rest')
      &&held('supplies')==='Tarak'&&assessment.scorable&&!registry.coverage().testingOnly
      &&missing.every(g=>g.reason==='Non-ambulatory evacuation not bound');
    const {awakeAt,giftAt,giftStatus}=morel;
    const goals=seagrowResult(s,{gift,awakeAt,giftAt,giftStatus,tarakAt,window:WINDOW,battle:b,
      open:openedAt,testing:registry.coverage().testingOnly,gaps:missing});
    return {at:clock(),pursuit,goals,battle:b,survivorDelivery:safeReturn,recoveries:structuredClone(recoveries),
      dead:ids.filter(id=>actor(id).dead),openedAt,awakeAt,giftAt,giftStatus,tarakAt,morel:s.position('supplies'),poisoned:[...poison],loans:loans(),
      overnight:structuredClone(overnight),sameDay:{window:WINDOW,received:giftAt!==null&&giftAt<WINDOW,missed:missedAt!==null,missedAt},
      coverage:{...registry.coverage(),rankEligible:false,complete:false,routeVerified:tarakAt!==null&&b.verifiedFinish&&!missing.length&&assessment.scorable&&!registry.coverage().testingOnly,
        executionFaults:assessment.executionFaults,material:missing,sourceSnapshot:h.enrollment.sourceSnapshot,limits,bounds:REF}};
  }
  wait(0);
  return Object.freeze({player:Object.freeze({ids,now:clock,inCombat:()=>s.nativeActive,view,start,wait,enterB6,restStart,restFinish,waitForStable}),
    result,session:s,day:h.day,party:h.party,referee:Object.freeze({registry})});
}

export function playFungi(trial,{camp=true,attend=true,armor=false,departure='whole'}={}){
  need(['whole','ambulatory','stable'].includes(departure),'unreviewed departure');
  let traveling=null;
  const p=trial.player;
  const opt=(id,adapterId,match=()=>true)=>p.view(id).attempts.find(a=>a.adapterId===adapterId&&match(a));
  const act=(id,a)=>a?p.start(id,a):0;
  const doOne=(id,a)=>p.wait(p.now()+act(id,a));
  const groupWalk=(to,which=traveling??p.ids)=>{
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
  while(p.inCombat())p.wait(p.now()+1);
  if(departure==='stable')while(p.waitForStable()){ /* observe actual awakenings only */ }
  traveling=departure==='whole'?p.ids:p.ids.filter(id=>!p.view(id).observation.own.state.dead);
  if(!traveling.length||!traveling.every(id=>p.view(id).observation.own.state.hp>0))return trial.result();
  const leader=traveling[0];
  if(p.view(leader).observation.visible.b6?.crystal!=='shattered'||!p.view(leader).observation.visible.leaveB6)return trial.result();
  const atVent=traveling.filter(id=>p.view(id).observation.visible.at==='vent');
  if(atVent.length&&!groupWalk('b6',atVent)||!groupWalk('threshold'))return trial.result();
  const prior=p.view(leader).observation.briefing.prior;
  if(camp){
    if(!groupWalk('camp'))return trial.result();
    if(prior.longRest==='available'){
      for(const id of traveling)p.restStart(id,'long');
      p.wait(p.now()+8*HOUR);
      for(const id of traveling)p.restFinish(id);
    }
    if(p.view(leader).observation.visible.tide==='high')p.wait((Math.floor(p.now()/(6*HOUR))+1)*6*HOUR);
    if(attend&&!groupWalk('threshold'))return trial.result();
  }
  const rise=prior.firstDawn+prior.daySeconds*Math.ceil((p.now()-prior.firstDawn)/prior.daySeconds);
  if(attend===true&&!groupWalk('b5'))return trial.result();
  p.wait(Math.max(p.now(),rise));
  if(!attend)return trial.result();
  if(attend==='late'&&!groupWalk('b5'))return trial.result();
  const receiver=traveling.find(id=>opt(id,'receive-morel'));
  if(receiver)doOne(receiver,opt(receiver,'receive-morel'));
  if(!groupWalk('threshold'))return trial.result();
  if(p.view(leader).observation.visible.tide==='high')p.wait((Math.floor(p.now()/(6*HOUR))+1)*6*HOUR);
  if(!groupWalk('camp')||!groupWalk('dragons-rest'))return trial.result();
  const carrier=traveling.find(id=>opt(id,'deliver-morel'));
  if(carrier)doOne(carrier,opt(carrier,'deliver-morel'));
  return trial.result();
}
