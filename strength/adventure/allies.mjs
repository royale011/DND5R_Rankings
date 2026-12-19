// Import openAlliesTransit as scene authority. Give a strategy just one control(id).
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState} from './information.mjs';
import {AdventureSession} from './session.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {check} from './live_actor.mjs';
import {V4,BED,MOUTH,NOTES,COMPONENTS,ritualBinding,transfer,noteInformation,notesBinding} from './allies_transit.mjs';

const edition=JSON.parse(readFileSync(new URL('./allies.json',import.meta.url)));
const {rules,picks}=edition,ref=k=>rules[k].ref.sourceId;
const pcs=picks.map(p=>p.split(':')[0].toLowerCase());
const names=rules.mages.row.entries.filter(x=>x.name).map(x=>x.name);
const setting='project:bounded-AUD-transit';
const edge=(from,to)=>`${from}:${to}`;
const seconds=n=>Number.isSafeInteger(n)&&n>=0;
// Local Interior grid only (Root's 5 ft/grid scale), not a route from the V4 table.
const approach=Object.freeze({v4DoorContact:0,unlockedDoor:1,v5eBedContact:2,feetPerGrid:5});
const walkFeet=(approach.v5eBedContact-approach.v4DoorContact)*approach.feetPerGrid;

export function openAlliesTransit({route='ritual',seed=2026,agreement=true,readyAt=0,startZones={},deadline=null,events=[],unreadable=[]}={}){
  check(['ritual','notes'].includes(route)&&Number.isSafeInteger(seed)&&typeof agreement==='boolean'&&seconds(readyAt)&&
    unreadable.every(id=>pcs.includes(id))&&(deadline===null||seconds(deadline)&&deadline>0),'unsupported episode');
  check(Object.entries(startZones).every(([id,z])=>pcs.includes(id)&&[V4,BED].includes(z)),'unexpected initial position');
  // Validate and copy the complete world operation before accepting the episode.
  check(Array.isArray(events),'invalid NPC events');
  const external=Array.from(events,e=>{
    check(e&&Object.keys(e).length===4&&['at','target','damage','incapacitate'].every(k=>Object.hasOwn(e,k)),'incomplete NPC event');
    const {at,target,damage,incapacitate}=e;
    check(seconds(at)&&names.includes(target)&&seconds(damage)&&typeof incapacitate==='boolean','invalid NPC event');
    return {at,target,damage,incapacitate};
  });
  const live=route==='ritual',dice=new Dice(seed),initial=Object.fromEntries(pcs.map(id=>[id,startZones[id]??V4]));
  let session,party,door=false;
  const clock=()=>session?.now??0,at=id=>session?session.position(id).at:initial[id]??V4;
  const member=id=>party.actors.find(m=>m.id===id);
  const magi=names.map(id=>{
    const hp=rules.archmage.row.hp.average,body={hp:live?hp:0,dead:!live,incapacitated:false};
    const io=Object.freeze({snapshot:()=>({version:JSON.stringify(body),state:{...body,maxHp:hp}}),enumerate:()=>[],commit:()=>false});
    return {id,identity:{name:id,profile:ref('archmage'),individual:ref('mages')},body,io,role:'npc',zone:V4};
  });
  const body=id=>member(id)?.actor??magi.find(n=>n.id===id)?.body;
  // Fixed physical instance: ordinary unconscious-at-zero, no independent sleep effect.
  const aware=id=>{const a=body(id);return a?.hp>0&&!a.dead;};
  const able=id=>{const a=body(id);return aware(id)&&!a.incapacitated&&!a.special?.incapacitated&&!a.away;};
  const items=[...pcs.map(id=>({id:id+'-pack',kind:'plain',holder:id,sourceRef:setting})),
    {id:'wizard-book',owner:'wizard',kind:'spellbook',holder:'wizard',sourceRef:setting},
    ...(!live?[NOTES,COMPONENTS].map(id=>({id,kind:'plain',zone:BED,sourceRef:ref('bed')})):[])];
  const inventory=createCastingInventory({clock,locate:at,withinReach:({actorId,at:zone})=>at(actorId)===zone,accepts:()=>true,
    actors:pcs.map(id=>({id,hands:2,canSpeak:true,sourceRef:setting})),items});
  const knowledge=noteInformation({clock,at,able,aware,pcs});
  party=openParty({members:pcs.map((id,i)=>({id,pick:picks[i],zone:at(id),lastLongRestFinished:null,inventory:inventory.forActor(id),
    ...(id==='warlock'?{cunningHistory:{usedSinceLastLongRest:true,sourceRef:setting}}:{}),
    ...(id==='cleric'?{interventionHistory:{remainingLongRests:1,evidence:setting}}:{})})),clock,dice,
    currentTurn:a=>session?.currentTurn(a.p.adventureActorId)??null,createInformationState,bindInformation:knowledge.bind});
  for(const r of Object.values(rules))party.catalog.verifySource(r.ref);
  const make=(id,k,methods)=>({id,sourceRef:ref(k),edition:party.edition,testRefs:['tests/adventure_allies.mjs'],propose:()=>[],...methods});
  const turn=registerOwnTurns(party),current=id=>session?.currentTurn(id);
  const ritual=ritualBinding({rules,make,pcs,npcs:names,clock,at,able,host:()=>session,agreement:live&&agreement,readyAt,live});
  const notes=notesBinding({rules,make,pcs,at,able,aware,host:()=>session,member,inventory,dice,knowledge,dead:()=>!live&&magi.every(n=>n.body.dead),readable:id=>!unreadable.includes(id),setting});
  const moved=new WeakMap(),interacted=new WeakSet();
  const budget=id=>body(id).p.speed-5*body(id).exhaust-(moved.get(current(id))??0);
  const walk=make('walk','tower',{
    propose:o=>pcs.includes(o.actorId)&&[V4,BED].includes(o.visible.zone)&&current(o.actorId)&&budget(o.actorId)>=walkFeet&&
      (door||inventory.forActor(o.actorId).read().freeHand&&!interacted.has(current(o.actorId)))?[{to:o.visible.zone===V4?BED:V4}]:[],
    precheck(o,d){check(this.propose(o).some(x=>x.to===d.to),'no current door approach');return {channel:'movement',duration:0,payment:null};},begin:()=>({ok:true}),
    resolve:ctx=>({ok:true,apply:true,effects:[transfer([ctx.actorId],at(ctx.actorId),ctx.attempt.to,edge(at(ctx.actorId),ctx.attempt.to))],
      information:[{sourceRef:ref('tower'),distanceFt:walkFeet,opened:!door}]}),
    apply(ctx){const t=current(ctx.actorId);if(!door)interacted.add(t);door=true;moved.set(t,(moved.get(t)??0)+walkFeet);
      if(ritual.state().phase==='working')ritual.mark('participant left V4');}
  });
  const objects=inventory.adapters({edition:party.edition,sourceRef:edition.turns.rules.yourTurn.sourceId,testRefs:['tests/adventure_allies.mjs'],
    timing:({actorId})=>({channel:moved.has(current(actorId))&&!interacted.has(current(actorId))?'free':'main',duration:0})}).map(a=>({...a,
      propose:o=>current(o.actorId)?a.propose(o):[],apply(ctx,d){a.apply(ctx,d);interacted.add(current(ctx.actorId));}}));
  const world=make('external','archmage',{
    world(ctx){const {target,damage,incapacitate}=ctx.attempt;check(names.includes(target)&&seconds(damage)&&typeof incapacitate==='boolean','unbound external change');
      return {ok:true,apply:true,interruptActors:incapacitate||damage>=body(target).hp?[target]:[]};},
    apply(ctx){const {target,damage,incapacitate}=ctx.attempt,a=body(target);a.hp=Math.max(0,a.hp-damage);if(!a.hp)a.dead=true;if(incapacitate)a.incapacitated=true;}
  });
  const saves=make('life-turn','zeroHp',{
    world(){const ids=pcs.filter(id=>{const a=body(id);return !a.hp&&!a.dead&&!a.stable;});return {ok:true,apply:!!ids.length,payload:ids};},
    apply(ctx,d){for(const id of d.payload){const a=body(id);check(a.exhaust===0,'unbound modified death save');a.deathSave(dice);
      if(aware(id))knowledge.identities(ctx.actionId,[id]);}}
  });
  const windows=[0,6,12,18,24,30,36].filter(t=>deadline===null||t<deadline);
  const adapters=[...ritual.adapters,...notes.adapters,...objects,walk,world,saves];
  const rows=[...party.actors.map(m=>({id:m.id,identity:m.identity,zone:at(m.id),io:m.io})),...magi];
  session=new AdventureSession({actors:rows,zones:[V4,BED,MOUTH].map(id=>({id,sourceRef:ref(id===MOUTH?'ritual':'tower')})),
    edges:[[V4,BED],[BED,V4]].map(([from,to])=>({id:edge(from,to),from,to,sourceRef:ref('tower')})),
    sourceSnapshot:party.sourceSnapshot,adapters,turnAuthority:turn,verification:{sourceRef:setting},
    knowledgeView:id=>party.information.projectDecision(id).facts,geometry:{sense({actorId}){
      if(!aware(actorId))return {zone:null,people:[],objects:[]};
      const zone=at(actorId);return {zone,people:[...pcs,...names].filter(id=>at(id)===zone),
      objects:items.map(x=>inventory.inspect(x.id)).filter(x=>x.alive&&(x.holder===actorId||x.holder===null&&x.zone===zone)).map(x=>x.id),
      ...([V4,BED].includes(zone)?{doorOpen:door}:{})};}},deadline:deadline===null?null:{at:deadline,sourceRef:setting},
    worldEvents:[...external.map(e=>({...e,adapterId:world.id,sourceRef:setting})),...(!live?windows.filter(t=>t>0).map(at=>({at,adapterId:saves.id,sourceRef:saves.sourceRef})):[])]});
  inventory.bindSession(session);notes.attach(party);
  for(const t of windows)for(const actorId of pcs)session.scheduleOwnTurn({actorId,at:t,sourceRef:edition.turns.rules.yourTurn.sourceId});
  session.advanceTo(0);knowledge.identities('entry');
  const tickets=new WeakMap();
  // Actual installed transfers, including both legs of a same-turn return.
  const contact=id=>session.audit().findLast(e=>e.changes?.some(c=>c.id===id&&c.from!==c.at))?.id??null;
  const itemStamp=d=>(['study','follow-notes'].includes(d.adapterId)?[NOTES,COMPONENTS]:d.itemId?[d.itemId]:[])
    .map(key=>inventory.inspect(key)?.stateRevision??0).join(':');
  function advance(to){check(seconds(to)&&to>=clock(),'nonmonotonic time');
    check(live||to<=42,'gap: beyond authored notes encounter');
    check(live||!windows.some(t=>t>clock()&&t<=to)||!pcs.some(id=>{const a=body(id);return !a.hp&&!a.dead&&!a.stable&&a.exhaust>0;}),'gap: next modified death save');
    session.advanceTo(to);ritual.reconcile();return {at:clock()};}
  function control(id){check(pcs.includes(id),'not an enrolled PC');return Object.freeze({
    view:()=>session.view(id).observation,
    candidates(){const out=[],place=contact(id);for(const d of session.view(id).attempts){for(const q of session.quotes(id,d)){
      const handle=Object.freeze({...d});tickets.set(handle,{q,id,place,items:itemStamp(d)});out.push(handle);}}return out;},
    execute(h){const entry=tickets.get(h);check(entry?.id===id,'foreign, copied or used declaration');tickets.delete(h);
      check(entry.place===contact(id)&&entry.items===itemStamp(h),'stale location or custody');
      const actionId=session.start(entry.q);advance(clock());
      const result=session.audit().findLast(e=>e.actionId===actionId);
      if(result.type==='completion'){
        if(result.adapterId==='request-ritual')ritual.beginWork();
        if(result.adapterId==='follow-notes')notes.finish(result);
        if(['walk','follow-notes'].includes(result.adapterId))knowledge.identities(actionId);
      }
      return {status:result.type,reason:result.reason??null,...(result.adapterId==='study'&&result.type==='completion'?{identified:result.information[0].roll.success}:{})};},advance
  });}
  return Object.freeze({control,authority:Object.freeze({party,inventory,session,magi,ritual:ritual.state,notes:notes.history}),rankEligible:false});
}
