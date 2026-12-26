// VEoR 10. The host owns setup, dice and scheduling; a player gets only seat().
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {kasEncounter} from './reseal_encounter.mjs';

const rules=JSON.parse(readFileSync(new URL('./reseal-rules.json',import.meta.url)));
const ref=k=>rules[k].ref.sourceId, project='P2:4E19-conditional-pandesmos';
const edition='reseal-19-v1', testRefs=['tests/adventure_reseal.mjs'];
const ids=['Fighter','Rogue','Cleric','Wizard'];
const horizon=14400; // Project observation bound, not a chapter deadline or release of Miska.
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const reading=(subject,field,value)=>({kind:'observed',subject,field,value});
const accept=(payload=null,effects=[])=>({ok:true,apply:true,payload,effects});
const refuse=reason=>({ok:false,reason});
const action=(duration=6,extra={})=>({channel:'main',duration,payment:null,...extra});
const strict=(d,...fields)=>need(Object.keys(d).every(k=>['adapterId',...fields].includes(k)), 'unbound declaration field');
const cave='Cave of Shattered Reflection';
const zones={Ridge:'ridge',Approach:'tower',X1:'X1',X2:'X2',Beach:'ridge','Y7-door':'Y7',Y7:'Y7',F2:'F2',F3:'F3'};
// Project walkable paths, in feet. The F2–F3 staircase is the printed 200 ft.
const roads=[['Ridge','Approach',2640],['Approach','X1',30],['X1','X2',30],['Approach','X2',60],['Approach','Beach',800],
  ['Beach','Y7-door',60],['Y7-door','Y7',15],['Beach','F2',1200],['F2','F3',200]];
const edges=roads.flatMap(([a,b,ft])=>[[a,b],[b,a]].map(([from,to])=>({id:`${from}>${to}`,from,to,ft,sourceRef:ref(zones[to])})));
const tower=id=>id==='X1'||id==='X2';
const webIds=['SW1','SW2','SE1','SE2','NW','NE'];
const anchorRoom=id=>webIds.indexOf(id)<4?'X1':'X2';

export function openReseal(options={}) {
  need(Object.keys(options).every(k=>['seed','mundaneWeapons','noHearing'].includes(k)),'unreviewed setup (no outcome inputs)');
  const {seed=1,mundaneWeapons=false,noHearing=[]}=options;
  need(Number.isSafeInteger(seed)&&typeof mundaneWeapons==='boolean'&&Array.isArray(noHearing)&&noHearing.every(id=>ids.includes(id)),'invalid project setup');
  const dice=new Dice(seed), notes=[], adapters=[], operators=new Set(), pending=[], ticks=new Set(), walking=new Map();
  const anchorHP=new Map(webIds.map((id,i)=>[id,i<4?60:40]));
  let session,party,resolver,permit=null,collapseDue=null,impactAt=null,sealedAt=null,approach=null,doorwayOpen=false,glyph=true;
  const clock=()=>session?.now??0, position=id=>session?.position(id).at??'Ridge';
  const member=id=>party.actors.find(m=>m.id===id), able=id=>!member(id).io.snapshot().state.incapacitated;
  const stationary=id=>!walking.has(id), local=(id,z)=>position(id)===z&&stationary(id);
  const note=(kind,data)=>notes.push({kind,at:clock(),...data});
  const schedule=(at,adapterId,args={},sourceRef=project)=>{if(at<horizon)pending.push({at,adapterId,...args,sourceRef});};
  function add(id,key,methods){
    adapters.push({id,sourceRef:ref(key),testRefs,edition,propose:()=>[],begin:()=>({ok:true}),...methods});
    if(methods.precheck)operators.add(id);
  }
  const inventory=createCastingInventory({clock,locate:position,withinReach:()=>false,accepts:()=>false,
    actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:project})),
    items:[...ids.flatMap(id=>[{id:`pouch:${id}`,holder:id,kind:'component-pouch',sourceRef:project},
      {id:`goggles:${id}`,holder:id,kind:'plain',uid:'Goggles of Night|XDMG',worn:true,sourceRef:ref('goggles')}]),
      ...['Fighter','Rogue'].map(id=>({id:`rapier:${id}`,kind:'plain',held:true,holder:id,
        uid:mundaneWeapons?'Rapier|XPHB':'+3 Rapier|XDMG',sourceRef:ref(mundaneWeapons?'rapier':'magic-weapon')}))]});
  const weapon=id=>inventory.inspect(`rapier:${id}`);
  const canSee=(id,feet)=>{const g=inventory.inspect(`goggles:${id}`);return g.holder===id&&g.worn&&feet<=60;};
  const hearing=id=>able(id)&&stationary(id)&&!noHearing.includes(id);
  const canTell=(from,to)=>stationary(from)&&able(from)&&hearing(to)&&position(from)===position(to)&&
    inventory.forActor(from).read().canSpeak&&canSee(from,5);
  const facts=id=>resolver.projectDecision(id).facts;
  const lookup=(id,subject,predicate)=>facts(id).find(f=>f.subject===subject&&f.predicate===predicate);
  function withReceipt(receipt,run){permit=receipt;try{return run();}finally{permit=null;}}
  function observe(id,key,observations){
    withReceipt({id,key,observations},()=>{
      const event=resolver.resolve({actor:id,opportunity:'notice',args:{}});
      need(event.status==='resolved','observation not delivered: '+event.status);
    });
  }
  function reportTo(id,to,key,fact){
    // A completed face-to-face exchange with a visible companion establishes
    // the recipient's identity for the sender. Quoting never adds knowledge.
    if(!lookup(id,to,'identity'))observe(id,key,[{subject:to,predicate:'identity',value:true,sense:'sight'}]);
    withReceipt({id,to,key},()=>{
      const event=resolver.resolve({actor:id,opportunity:'report',args:{to,factIds:[fact.id]}});
      const receipt=event.status==='resolved'?resolver.receive(event):null;
      need(receipt?.status==='received'&&receipt.facts.length===1,
        'report not delivered: '+JSON.stringify({status:event.status,reason:event.reason,gap:event.gap,receipt}));
    });
  }
  party=openParty({clock,dice,members:ids.map(id=>({id,pick:`${id}:19:0:0:0:0`,inventory:inventory.forActor(id),lastLongRestFinished:null})),
    currentTurn:a=>kas.current(a.p.adventureActorId),
    createInformationState,bindInformation:state=>resolver=createInformationResolver({state,
      opportunities:[{id:'notice',method:'observe',label:'Local perception'},{id:'report',method:'report',label:'Share a fact',targets:ids}],
      adapters:{now:clock,quote:r=>({ok:permit?.id===r.actor,token:{id:permit?.key??''}}),
        // Receipts for already executed perception or speech. No slot, charge,
        // check or action is bought through the information resolver.
        pay:({request,token,reservation})=>({ok:permit?.id===request.actor&&permit.key===token.id&&reservation.id===token.id,costs:[]}),
        time:(_r,charge)=>permit&&charge({id:permit.key})?{status:'completed'}:{status:'denied'},
        geometry:({actor,op,recipient})=>({ok:permit?.id===actor&&((op==='observe'&&!!permit.observations)||
          (op==='speech'&&permit.to===recipient&&canTell(actor,recipient))),scope:project,senses:['sight','hearing']}),
        perceive:()=>({observations:permit.observations}),
        communication:({actor,recipient,op})=>({ok:op==='executeSpeech'&&permit?.id===actor&&permit.to===recipient&&canTell(actor,recipient)})}})});
  // Conditional starting balances after an unplayed skirmish. Not a replay or
  // a fabricated expenditure. Arcane Recovery has already been used today.
  const fighter=member('Fighter').actor, wizard=member('Wizard').actor;
  fighter.wind-=2;wizard.slots[0]--;wizard.used.add('recovery');
  const snapshot=()=>Object.fromEntries(ids.map(id=>[id,{at:position(id),...member(id).io.snapshot().state}]));
  const initial=snapshot();
  const rod=()=>session.position('rod');
  const damagePC=(id,amount,type,sourceRef)=>{
    const a=member(id).actor,before=a.hp;
    a.hit(amount,dice);
    note('damage',{id,before,after:a.hp,amount,type,sourceRef});
    if(before>0&&a.hp===0){
      if(rod().holder===id)schedule(clock(),'drop-rod',{id},sourceRef);
      if(!kas.active(id)&&!a.dead)schedule(clock()+6,'aftermath-save',{id},ref('death-save'));
    }
  };
  const deathSave=id=>{
    const a=member(id).actor;a.deathSave(dice);
    note('death-save',{id,hp:a.hp,dead:a.dead,stable:a.stable,sourceRef:ref('death-save')});
    if(a.stable){const hours=dice.die(4);schedule(clock()+hours*3600,'wake-stable',{id},ref('stabilizing'));}
  };
  add('wake-stable','stabilizing',{world:()=>accept(),apply(ctx){
    const {id}=ctx.attempt,a=member(id).actor;
    if(a.stable&&!a.dead&&a.hp===0){a.hp=1;a.stable=false;a.failures=0;a.successes=0;note('stabilized-awakening',{id,sourceRef:ref('stabilizing')});}
  }});
  add('drop-rod','rod',{world(ctx){const id=ctx.attempt.id;return {ok:true,effects:rod().holder!==id?[]:[
    {kind:'custody',entityId:'rod',at:position(id),fromHolder:id,toHolder:null}]};}});
  const kas=kasEncounter({rules,ids,clock,dice,member,able,position:id=>stationary(id)?position(id):null,damagePC,deathSave,schedule,add,ref,
    reading,accept,refuse,need,note,weapon,canSee,
    hearSecret:(id,z,dist)=>hearing(id)&&local(id,z)&&dist<=30,
    receiveSecret(ctx,listeners){
      for(const id of listeners)observe(id,ctx.actionId,[{subject:'Kas',predicate:'ritual-location',value:cave,sense:'hearing'}]);
      note('Kas-spoke',{listeners,location:cave,sourceRef:ref('secret')});
    }});
  add('initial-state','portal',{observes:['binding','contact','condition','knowledge'],world:()=>({ok:true,effects:[
    reading('Miska','binding','portal-open'),reading('Kas','contact','not-yet-located'),
    reading('Kas','condition','not-yet-weakened'),reading('party','knowledge','ritual-location-unknown')]})});
  const setApproach=(at,to,why)=>{
    approach={at,to,why};schedule(at,'Kas-arrives',approach,ref(why));
    note('Kas-investigates',{arrival:at,destination:to,sourceRef:ref(why)});
  };
  add('see-Kas','fight',{observes:['contact'],world(){const observers=ids.filter(kas.saw);
    return accept(observers,observers.length?[reading('Kas','contact','located')]:[]);
  },apply(ctx,{payload}){for(const id of payload){
    if(!lookup(id,'Kas','identity'))observe(id,ctx.actionId,[{subject:'Kas',predicate:'identity',value:'Kas the Betrayer',sense:'sight'}]);
    kas.enter(id);
  }}});
  add('Kas-arrives','fight',{world(ctx){const {at,to,why}=ctx.attempt;
    if(!approach||at!==approach.at||to!==approach.to||why!==approach.why||kas.state().active||kas.state().yielded||kas.state().hp===0)return {ok:true};
    return {...accept({to,why}),interruptActors:ids.filter(id=>local(id,to)),reason:'initiative'};
  },apply(_ctx,{payload:{to,why}}){
    approach=null;kas.relocate(to);note('Kas-arrived',{to,sourceRef:ref(why)});
    if(ids.some(kas.saw))schedule(clock(),'see-Kas',{},ref('fight'));
    if(to==='X2'&&sealedAt!==null)schedule(clock()+180,'Kas-follow-up',{},ref('seal-notice'));
  }});

  const modest=(id,z)=>local(id,z)&&!kas.active(id);
  function routes(id){return edges.filter(({from,to})=>from===position(id)&&
    (!(from==='Beach'&&to==='F2')||lookup(id,'Vaeve','redoubt'))&&
    (!(from==='Y7-door'&&to==='Y7')||doorwayOpen)&&
    (!(to==='X1'||from==='X1'&&to==='X2')||impactAt===null)&&
    (!(from==='Approach'&&to==='X2'||from==='X2'&&to==='Approach')||impactAt!==null));}
  add('walk','ridge',{precheck(o,d){strict(d,'to');const id=o.actorId;
    need(stationary(id)&&!kas.active(id),'cannot take an exploration walk from current encounter');
    const edge=routes(id).find(e=>e.to===d.to);need(edge,'route unknown or not open');
    const a=member(id).actor,speed=a.p.speed-5*a.exhaust;need(speed>0,'no remaining Speed');
    return action(Math.ceil(6*edge.ft/speed),{channel:'exclusive',from:edge.from,to:edge.to,edge:edge.id,onInterrupt:true});
  },begin:()=>accept(),interrupt:()=>accept(),resolve(ctx){
    const {actorId:id,plan:{from,to,edge}}=ctx;
    if(!routes(id).some(e=>e.id===edge))return refuse('route changed before arrival');
    return accept({to},[{kind:'transfer',mode:'movement',edgeId:edge,from,to,ids:[id],capacity:1,loads:[{id,units:1}]}]);
  },apply(ctx,{payload}){
    const id=ctx.actorId;
    if(ctx.phase==='begin'){walking.set(id,ctx.plan.to);return;}
    walking.delete(id);
    if(ctx.phase==='resolve'&&payload.to===kas.zone())schedule(clock(),'see-Kas',{},ref('fight'));
  }});
  add('ask-Vaeve','vaeve',{precheck(o,d){strict(d);need(modest(o.actorId,'Ridge')&&hearing(o.actorId),'no intelligible conversation at this position');return action(30,{channel:'exclusive'});},
    resolve:()=>accept(),apply(ctx){
      const audience=ids.filter(id=>local(id,'Ridge')&&hearing(id));
      for(const id of audience)observe(id,ctx.actionId,[
        {subject:'Vaeve',predicate:'redoubt',value:'Vampire uses the cliffside redoubt; lower entrance off the beach.',sense:'hearing'},
        {subject:'Vaeve',predicate:'anchors',value:'The tower leans over the citadel, held by the webbing at its base.',sense:'hearing'},
        {subject:'Vaeve',predicate:'citadel',value:'Miska is at the citadel by the sea (Vaeve thinks he is free).',sense:'hearing'}]);
      note('Vaeve-briefed',{audience,sourceRef:ref('vaeve')});
    }});
  add('tell','speak',{precheck(o,d){strict(d,'to','factId');const id=o.actorId;
    need(ids.includes(d.to)&&d.to!==id&&canTell(id,d.to)&&facts(id).some(x=>x.id===d.factId)&&!kas.active(id),'no known fact or clear place to speak');
    return action(6,{channel:'exclusive'});
  },resolve(ctx){const f=facts(ctx.actorId).find(x=>x.id===ctx.attempt.factId);
    return f&&canTell(ctx.actorId,ctx.attempt.to)?accept(f):refuse('listener or source fact unavailable');
  },apply(ctx,{payload}){reportTo(ctx.actorId,ctx.attempt.to,ctx.actionId,payload);note('told',{from:ctx.actorId,to:ctx.attempt.to,factId:payload.id,sourceRef:ref('speak')});}});

  function ability(id,skill,dc,tactics=false){
    const m=member(id),a=m.actor;
    const modifier=a.p.mod[skill],floor=a.p.floor[skill],rolls=[dice.die(20)], fear=kas.frightened(id);
    const mode=(a.p.adv[skill]?1:0)-(fear?1:0);
    if(mode)rolls.push(dice.die(20));
    need(Number.isFinite(modifier)&&Number.isInteger(floor),'unknown profile skill');
    const natural=mode<0?Math.min(...rolls):Math.max(...rolls),penalty=2*a.exhaust;
    const base=Math.max(floor,natural)+modifier-penalty;
    const extra=base<dc&&tactics&&a.wind>0?dice.die(10):0,total=base+extra;
    return {id,skill,dc,rolls,natural,floor,modifier,penalty,base,extra,total,spent:Number(extra>0&&total>=dc),success:total>=dc,
      profileRef:m.selection,sourceRefs:['checks',skill,'proficiency','expertise',...(floor>1?['reliable-talent']:[]),...(extra?['tactical-mind','second-wind']:[])].map(ref)};
  }
  add('inspect-vents','vents',{precheck(o,d){strict(d);need(modest(o.actorId,'F2'),'inspect actual cliffside from outside');return action(6);},
    resolve:ctx=>accept(ability(ctx.actorId,'Investigation',20)),apply(ctx,{payload:r}){
      note('check',{...r,sourceRef:ref('vents')});
      if(r.success)observe(ctx.actorId,ctx.actionId,[{subject:'F3',predicate:'vent',value:'Ventilation tubes, narrower than half an inch.',sense:'sight'}]);
    }});

  add('short-rest','short-rest',{precheck(o,d){strict(d);const id=o.actorId,a=member(id).actor,z=position(id);
    need(stationary(id)&&!kas.active(id)&&(kas.zone()!==z||kas.state().yielded||kas.state().hp===0)&&
      (z==='Ridge'||tower(z)&&impactAt===null||z==='Y7'&&sealedAt!==null),'no bound quiet space at this position');
    need((id==='Fighter'||a.hp>=a.p.hp-2)&&!a.con&&!a.summon&&!a.cannon&&!a.bodies.length&&
      (id!=='Wizard'||a.used.has('recovery')),'unbound optional recovery or effect lifetime');
    return action(3600,{channel:'exclusive',onInterrupt:true});
  },begin:()=>accept(),interrupt:()=>accept(),resolve:()=>accept(),apply(ctx){const id=ctx.actorId;
    if(ctx.phase==='begin')party.rests.begin(id,'short');
    else if(ctx.phase==='interrupt'){
      if(ctx.reason==='initiative'||ctx.reason==='damage')party.rests.interrupt(id,{kind:ctx.reason,damage:1,sourceRef:ref(ctx.reason==='initiative'?'fight':'fall')});
      else party.rests.activity(id,'exertion');
    }else{
      const period=party.rests.finish(id);
      need(period.status==='finished'&&party.rests.apply(period.recovery).status==='applied','rest recovery denied');
    }
  }});
  add('second-wind','second-wind',{precheck(o,d){strict(d);need(o.actorId==='Fighter'&&kas.active('Fighter')&&
    member('Fighter').martial.enumerate().length,'no live Second Wind on this turn');return action(0,{channel:'bonus',occupancy:1});},
    resolve:()=>accept(),apply(){const m=member('Fighter'),quote=m.martial.enumerate()[0],r=quote&&m.martial.commit(quote);
      need(r,'Second Wind did not execute');note('second-wind',r);}});

  add('cut-anchor','breaking-objects',{precheck(o,d){strict(d,'anchor');const id=o.actorId;
    need(webIds.includes(d.anchor)&&anchorHP.get(d.anchor)>0&&modest(id,anchorRoom(d.anchor))&&impactAt===null&&weapon(id)?.held,
      'no in-reach intact anchor and held piercing weapon');return action(6);
  },resolve(ctx){return anchorHP.get(ctx.attempt.anchor)>0&&impactAt===null?accept():refuse('anchor already gone');},
  apply(ctx){const id=ctx.actorId,a=member(id).actor,{anchor}=ctx.attempt;
    const bonus=weapon(id).uid==='+3 Rapier|XDMG'?Number(rules['magic-weapon'].row.inherits.bonusWeapon):0;
    for(let i=0;i<(id==='Fighter'?3:1)&&anchorHP.get(anchor)>0&&able(id);i++){
      const roll=dice.die(20),total=roll+a.p.stat[1]+a.p.pb+bonus-2*a.exhaust;
      const hit=roll!==1&&(roll===20||total>=12),amount=hit?dice.sum(roll===20?2:1,8)+a.p.stat[1]+bonus:0;
      const before=anchorHP.get(anchor);anchorHP.set(anchor,Math.max(0,before-amount));
      note('anchor-strike',{id,anchor,roll,total,amount,before,after:anchorHP.get(anchor),sourceRef:ref(anchorRoom(anchor))});
      if(hit&&anchorRoom(anchor)==='X2')damagePC(id,dice.sum(4,8),'psychic',ref('X2'));
    }
    if(collapseDue===null&&[...anchorHP.values()].every(hp=>hp===0)){
      collapseDue=clock()+60;schedule(collapseDue,'tower-impact',{},ref('fall'));
      note('tower-falling',{impactAt:collapseDue,sourceRef:ref('fall')});
    }
  }});
  add('tower-impact','fall',{world(){const inside=ids.filter(id=>tower(position(id)));
    return {...accept(inside),interruptActors:inside,reason:'damage'};
  },apply(_ctx,{payload}){
    impactAt=clock();
    for(const id of payload)damagePC(id,dice.sum(20,6),'bludgeoning',ref('fall'));
    note('tower-hit-citadel',{destroyed:['Y3','Y4','Y5','Y6'],affected:'Y1 defenders slain; Y7 rod loosened, not removed',sourceRefs:[ref('impact'),ref('fall')]});
    if(!kas.state().active&&!kas.state().yielded&&kas.state().hp>0)setApproach(clock()+180,'X2','tower-notice');
  }});
  add('dispel-glyph','dispel',{precheck(o,d){strict(d);const id=o.actorId,m=member(id);
    need(modest(id,'Y7-door')&&!doorwayOpen&&glyph,'no bound glyph at this location');
    // The chapter specifically names Dispel Magic for the invisible glyph;
    // choose the door as an object, not an unseen magical effect as a target.
    for(const g of m.access().grants.filter(g=>g.resource==='Dispel Magic'&&g.acquisition!=='eligible'))try{
      return {...m.io.plan(o,{spell:'Dispel Magic',rank:3,route:'slot',grantId:g.id}),channel:'exclusive'};
    }catch(e){if(e.message!=='no current casting path')throw e;}
    need(false,'no real prepared Dispel Magic payment');
  },resolve:ctx=>ctx.paid&&glyph?accept():refuse('glyph already removed or no payment'),apply(ctx){glyph=false;note('dispelled-glyph',{id:ctx.actorId,sourceRefs:[ref('Y7'),ref('dispel')]});}});
  add('open-Y7','Y7',{precheck(o,d){strict(d);need(modest(o.actorId,'Y7-door')&&!doorwayOpen,'not at a closed Y7 door');return action(6);},
    resolve(ctx){if(doorwayOpen)return refuse('another character opened it');if(!glyph)return accept();
      const a=member(ctx.actorId).actor,roll=dice.die(20),total=roll+a.p.save[4]-2*a.exhaust,raw=dice.sum(6,6);
      return accept({roll,total,raw,dc:18,damage:total>=18?Math.floor(raw/2):raw});
    },apply(ctx,{payload}){doorwayOpen=true;if(payload){note('Y7-glyph',{id:ctx.actorId,...payload,sourceRef:ref('Y7')});
      damagePC(ctx.actorId,payload.damage,'psychic',ref('Y7'));}
    }});
  add('pull-rod','pull',{observes:['binding'],precheck(o,d){strict(d,'tacticalMind');const id=o.actorId;
    need((d.tacticalMind===undefined||typeof d.tacticalMind==='boolean')&&(!d.tacticalMind||id==='Fighter'),'invalid Tactical Mind choice');
    need(local(id,'Y7')&&rod().holder===null&&sealedAt===null&&o.own.state.inventory.freeHand,'not in reach of the wedged rod with a free hand');
    need(!kas.active(id)||kas.current(id),'not this actor’s turn against Kas');
    return action(kas.active(id)?0:6,kas.active(id)?{occupancy:1}:{});
  },resolve(ctx){if(sealedAt!==null||!local(ctx.actorId,'Y7'))return refuse('rod is no longer wedged within reach');
    if(kas.active(ctx.actorId)&&!kas.current(ctx.actorId))return refuse('initiative changed the available action');
    const r=ability(ctx.actorId,'Athletics',impactAt===null?25:10,ctx.attempt.tacticalMind===true);
    return accept(r,r.success?[{kind:'custody',entityId:'rod',at:'Y7',fromHolder:null,toHolder:ctx.actorId},reading('Miska','binding','resealed')]:[]);
  },apply(ctx,{payload:r}){
    const a=member(ctx.actorId).actor;a.wind-=r.spent;note('check',{...r,sourceRef:ref('pull')});
    if(!r.success){
      // The bounded Miska response from the magical opening; Web is not bound.
      const roll=dice.die(20),total=roll+a.p.save[4]-2*a.exhaust,amount=total<20?dice.sum(2,12):0;
      note('Miska-Howl',{id:ctx.actorId,roll,total,dc:20,amount,sourceRefs:[ref('intervenes'),ref('Miska')+'/legendary/0']});
      if(amount)damagePC(ctx.actorId,amount,'psychic',ref('Miska'));
      return;
    }
    sealedAt=clock();note('portal-closed',{holder:ctx.actorId,sourceRef:ref('removal')});
    // If Kas is already en route to X2, that actual visit triggers the follow-up.
    if(!kas.state().active&&!kas.state().yielded&&kas.state().hp>0&&approach?.to!=='X2')
      setApproach(clock()+(impactAt===null?3606:180),'Y7','seal-notice');
  }});
  add('Kas-follow-up','seal-notice',{world:()=>accept(),apply(){if(!kas.state().active&&!kas.state().yielded&&kas.state().hp>0)setApproach(clock(),'Y7','seal-notice');}});
  session=new AdventureSession({actors:party.actors.map(({id,identity,io})=>({id,identity,io,zone:'Ridge'})),
    sourceSnapshot:party.sourceSnapshot,entities:[{id:'rod',kind:'item',zone:'Y7'}],
    zones:Object.keys(zones).map(id=>({id,sourceRef:ref(zones[id])})),edges,adapters,verification:{sourceRef:project},
    deadline:{at:horizon,sourceRef:project},worldEvents:[{at:0,adapterId:'initial-state',sourceRef:ref('portal')}],
    briefing:'You tracked Kas to Carapace Ridge. Seek the vampire and the stolen rod. The entry skirmishes precede this slice.',
    knowledgeView:facts,geometry:{sense:({actorId:id})=>{
      const z=position(id),inTransit=walking.get(id)??null;
      return {zone:z,inTransit,exits:inTransit?[]:routes(id).map(e=>e.to),nearby:inTransit?[]:ids.filter(other=>other!==id&&local(other,z)),
        vaeve:z==='Ridge'&&!inTransit,anchors:tower(z)&&!inTransit?webIds.filter(k=>anchorRoom(k)===z&&anchorHP.get(k)>0):[],
        falling:tower(z)&&collapseDue!==null&&impactAt===null,rubble:z==='X2'&&impactAt!==null,
        openDoor:z==='Y7-door'&&doorwayOpen,portal:z==='Y7'&&!inTransit?(sealedAt===null?'wedged open':'closed'):null,
        ...kas.view(id)};
    }}});
  inventory.bindSession(session);session.advanceTo(0);
  const flush=()=>{for(const w of pending.splice(0)){ticks.add(w.at);session.schedule(w);}};
  function advance(to){
    need(Number.isSafeInteger(to)&&to>=clock()&&to<=horizon,'invalid chapter time');flush();
    do{
      const t=Math.min(to,...ticks);ticks.delete(t);session.advanceTo(t);flush();
      const {executionFaults}=session.assessment();need(!executionFaults.length,'chapter execution fault '+JSON.stringify(executionFaults));
    }while(clock()<to||ticks.has(clock()));
    return clock();
  }
  const seats=new Map(ids.map(id=>{
    const owned=new WeakSet();
    return [id,Object.freeze({view:()=>session.view(id).observation,quote(d){
      need(operators.has(d?.adapterId),'unbound chapter declaration');
      const [q]=session.quotes(id,d);need(q,'no real current payment path');owned.add(q);return q;
    },start(q){need(owned.has(q),'foreign or serialized quote');
      const key=session.start(q);owned.delete(q);const due=clock()+q.duration;ticks.add(due);advance(clock());return {key,due};
    },stopRest(){need(party.rests.state(id).active,'not resting');session.interrupt(id,'left restful activity',ref('short-rest'));}})];
  }));
  return Object.freeze({party,seat:id=>{need(seats.has(id),'unknown seat');return seats.get(id);},advance,now:clock,finish:()=>advance(horizon),
    ownsIO:(id,io)=>session.ownsActorIO(id,io),audit:()=>session.audit(),
    report:()=>structuredClone({condition:project,initial,now:clock(),horizon,party:snapshot(),rests:party.rests.history(),notes,
      tower:{anchorHP:Object.fromEntries(anchorHP),collapseDue,impactAt},prison:{apertureFt:sealedAt===null?5:0,sealedAt,rod:rod()},
      Kas:kas.state(),objectives:evaluateObjectives(session,cardContract('4E',19)),resourceGaps:[...party.gaps],
      unbound:['chapter 9 continuity, battlefield skirmishes, Naxa/loot and reinforcements',
        'alternate sabotage and full ruined-citadel routes/casualties, return to Sigil with Miska unsealed',
        'Y7 guard fight, Miska Web and other spell turns, optional Hit Dice and re-preparation',
        'Kas full tactical AI, Bite, mist retreat, specters and Chime of Exile banishment; Power of Secrets expenditure',
        'weapon masteries, additional spells/features and transport, artifact use and level-20 handoff'],rankEligible:false})});
}
