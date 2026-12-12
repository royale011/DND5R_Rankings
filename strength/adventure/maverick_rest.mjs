// This edition ends at preparation. The scheduler owns elapsed time; only
// RestAuthority may deliver the native Actor's current recovery event.
import {readFileSync} from 'node:fs';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {Actor, Dice, prepareProfiles} from './native.mjs';
import {check, digest} from './live_actor.mjs';
import {RestAuthority} from './rest.mjs';
import {bindCastingActor, hasCastingInventory} from './casting_inventory.mjs';

const identity='Artificer/Maverick/ExploringEberron24';
const edition='adventure-maverick-preparation-v1';
const root=new URL('../',import.meta.url);
const hash=b=>createHash('sha256').update(b).digest('hex');
const read=path=>readFileSync(new URL(path,root));
const freeze=value=>{
  if (value && typeof value==='object' && !Object.isFrozen(value)) {
    Object.values(value).forEach(freeze); Object.freeze(value);
  }
  return value;
};
function load(){
  const manifest=read('manifest.json'), address=hash(manifest);
  check(basename(fileURLToPath(root))===address,'wrong exercise address');
  for (const [file,sha] of Object.entries(JSON.parse(manifest)))
    check(hash(read(file))===sha,'changed exercise member: '+file);
  const data=JSON.parse(read('packet.json'));
  check(data.edition===edition,'wrong preparation edition');
  return freeze({...data,address});
}

export function openMaverickPreparation({pick,actorId,clock,lastLongRestFinished,seed,inventory=null}) {
  const data=load(), {rules,menu}=data, sel=data.selections[pick];
  check(sel?.identity===identity && typeof actorId==='string' && actorId && Number.isSafeInteger(seed),
    'expected an explicit current Maverick card, actor and seed');
  check(inventory===null || hasCastingInventory(inventory),'expected physical inventory authority');
  const {level,access}=sel, world=structuredClone(sel.world), dice=new Dice(seed);
  const {cantrips}=access.selectedBuild;
  // Use the chosen chassis and the actual projected occupations. Do not run
  // legacy publication hooks (e.g. configured prototypes as cast offers).
  const [p]=prepareProfiles([{...sel.profile,adventureActorId:actorId,publication:null}],world);
  check(p.cls==='Artificer' && p.level===level && p.short===sel.profile.short,'native chassis differs from source selection');
  let lanes=freeze(structuredClone(sel.prepared)), change=null, current=null, revision=0;
  const fixed=freeze([...access.planner.alwaysPrepared]);
  const prepared=()=>[...lanes.base,...lanes.bonus,...fixed];
  function rememberPrepared(){
    world.adventurePrepared[actorId]={prepared:prepared(),arcanum:[]};
    p.known=new Set([...prepared(),...cantrips]);
    p.releasable=new Set([...lanes.base,...lanes.bonus]);
  }
  world.adventurePrepared=Object.create(null);
  rememberPrepared();
  const actor=new Actor(p,world,0,0,'original');
  if (inventory) bindCastingActor(inventory,actor);
  const able=()=>actor.hp>0&&!actor.dead&&!actor.incapacitated&&!actor.special?.incapacitated;
  function focus(){
    const tool=inventory?.artificerFocus(actorId);
    return {held:tool?.held===true, usable:able()&&tool?.held===true, permission:'not bound for casting'};
  }
  function snapshot(){
    const state={hp:actor.hp,dead:actor.dead,incapacitated:!able(),hd:actor.hd,slots:[...actor.slots],
      shortCount:actor.shortCount,prepared:[...actor.prepared],base:[...lanes.base],bonus:[...lanes.bonus],
      cantrips:[...cantrips],focus:focus()};
    return freeze({state,version:digest([actorId,sel.sourceId,revision,inventory?.read().revision??null,state])});
  }
  // The same Actor is updated; no reconstruction of the card on a short rest
  // and no permission or effect inferred from recovery or tool custody.
  const rests=new RestAuthority({clock, actors:[{id:actorId,lastLongRestFinished}],
    health:()=>({hp:actor.hp,dead:actor.dead}),revision:()=>snapshot().version,
    recover(req){
      check(req.actorId===actorId && req.expectedRevision===snapshot().version,'foreign native recovery');
      actor.rest(req.kind==='long',dice); revision++;
      check(prepared().length===actor.prepared.size && prepared().every(n=>actor.prepared.has(n)),
        'native recovery changed current preparations');
      return {ok:true,evidence:{method:'Actor.rest',period:req.period.id,profileRef:sel.sourceId}};
    }});
  function finish(){
    const result=rests.finish(actorId);
    if (!result.recovery) return result;
    const applied=rests.apply(result.recovery);
    current=applied.event?.origin==='physical-period'?applied.event:null;
    return applied;
  }
  function window(event){
    check(event && event===current && event.actorId===actorId && event.at===rests.now() && !rests.state(actorId).active,
      'not the current completed rest for this actor');
    if (event.kind==='short-rest') {
      check(level>=rules.shortRest.level,'Work in Progress is not unlocked');
      return {short:true,max:1,ref:rules.shortRest.ref};
    }
    return {short:false,max:lanes.base.length+lanes.bonus.length,ref:rules.longChange};
  }
  const candidate=(name,lane,short)=>{
    if (typeof name!=='string' || !Object.hasOwn(menu,name)) return false;
    const opt=menu[name];
    return opt.rank>0 && sel.ranks.includes(opt.rank) && !prepared().includes(name) &&
      ((short || lane==='bonus') || opt.lists.some(row=>row.owner==='Artificer'));
  };
  function options(event){
    const {short,max,ref}=window(event);
    const list=Object.keys(menu);
    return freeze({max,ref,base:list.filter(n=>candidate(n,'base',short)),bonus:list.filter(n=>candidate(n,'bonus',short))});
  }
  function prepare(event,edits){
    const {short,max,ref}=window(event);
    check(Array.isArray(edits) && edits.length>0 && edits.length<=max,'wrong number of preparation changes');
    const next=structuredClone(lanes), dropped=new Set(), added=new Set(), changes=[];
    for (const {from,to} of edits) {
      const lane=lanes.base.includes(from)?'base':'bonus', i=lanes[lane].indexOf(from);
      check(i!==-1 && !dropped.has(from) && !added.has(to) && candidate(to,lane,short),
        'not a legal replacement in the current preparation position');
      const opt=menu[to];
      const list=short||lane==='bonus'?opt.lists[0]:opt.lists.find(row=>row.owner==='Artificer');
      const grant=short?ref:lane==='bonus'?rules.spells.ref:ref;
      changes.push({lane,from,to,grant,print:opt.print,membership:list.ref});
      next[lane][i]=to; dropped.add(from); added.add(to);
    }
    rests.consume(event,'preparation'); current=null;
    lanes=freeze(next); rememberPrepared(); actor.prepared=new Set(prepared()); revision++;
    change=freeze({eventId:event.id,at:event.at,actorId,ruleRef:ref,changes});
    return change;
  }
  // No payment or combat surface through Session IO, even with a held focus.
  const io=Object.freeze({snapshot,enumerate:()=>[],commit:()=>false});
  return Object.freeze({actor,io,edition:data.address,identity,selection:sel.sourceId,
    sourceRules:rules, options,prepare, get change(){return change;},
    limits:freeze({base:access.maverickPreparations?.baseLimit??access.occupancy.rulePreparationLimit,
      bonus:access.maverickPreparations?.bonusLimit??0, extraCantrip:level>=rules.spells.level?{count:1,selected:null}:null,
      prototypeSwap:level>=rules.finalBreakthrough.level?{scope:'prototype-only',executed:false}:null,
      casting:'unbound publication payment',rankingEligible:false}),
    rest:Object.freeze({
      begin(kind){rests.begin(actorId,kind); current=null;},
      finish,
      interrupt(trigger){const handle=rests.interrupt(actorId,trigger); current=null; return handle?rests.apply(handle):null;},
      resume(){rests.resume(actorId); current=null;},
      abandon(){rests.abandon(actorId); current=null;},
      state:()=>rests.state(actorId),history:()=>rests.history(),
    })});
}

// A deliberately small example policy: respond to a conveyed request for a
// preparation, not a hidden scene identifier or an assumed spell effect.
export function proposePreparation({facts, base, bonus, options}) {
  const requests=[...new Set(facts.filter(f=>f.predicate==='requestedPreparation').map(f=>f.value))];
  if (requests.length!==1) return [];
  const [to]=requests;
  if (options.bonus.includes(to) && bonus.length) return [{from:bonus[0],to}];
  if (options.base.includes(to) && base.length) return [{from:base[0],to}];
  return [];
}
