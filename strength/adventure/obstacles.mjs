// Authority module. Controllers get only view(actorId) and submit declarations.
// One rectangular target patch per obstacle, lengths in feet. `sites` describes
// the relationship of that patch to each observer zone, not the observer's
// guesses about what's behind it. Each passage has its own physical interior.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {AdventureSession} from './session.mjs';
import {proposals, studyOptions} from './obstacle_policy.mjs';

const check=(ok,msg)=>{if(!ok)throw new Error(msg);};
const equal=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b));
const canon=x=>Array.isArray(x)?x.map(canon):x && typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
const positive=x=>Number.isFinite(x) && x>0;
const named=x=>typeof x==='string' && x.length>0;
const hash=b=>createHash('sha256').update(b).digest('hex');
const effectOf=new Map([['Knock','release'],['Passwall','bore'],['Stone Shape','reshape']]);
const small=['Tiny','Small','Medium'];
const dims=['width','height','depth'];
const keys=(o,ks)=>o && equal(Object.keys(o).sort(),[...ks].sort());
const testRefs=['tests/adventure-obstacle-rules.test.mjs','tests/test_adventure_obstacles.py'];
const no=reason=>({ok:false,reason});
const unsupported=gap=>({ok:false,gap});
const active=(lock,now)=>lock.engaged && !(lock.until>now);

export function validDesign(effect,d) {
  if(effect==='release')return d===undefined;
  if(effect==='reshape' && d?.kind==='coffer')return keys(d,['kind','hinges','latch']) &&
    Number.isInteger(d.hinges) && d.hinges>=0 && d.hinges<=2 && typeof d.latch==='boolean';
  return ['bore','reshape'].includes(effect) && keys(d,['kind',...dims]) && d.kind==='passage' &&
    dims.every((k,i)=>positive(d[k]) && d[k]<=(effect==='bore'?[5,8,20][i]:5));
}

function knock(b,now){
  if(b.form==='section'||b.open)return no('no held-shut object');
  const held=b.locks.filter(l=>active(l,now));
  const arcane=held.filter(l=>l.kind==='arcane');
  if(arcane.length>1)return unsupported('multiple independent active Arcane Lock instances');
  // One mundane lock UNLOCKS. Suppression is not unlocking. Stuck/barred
  // are properties of this target, not extra locks counting against the one.
  const mundane=held.find(l=>l.kind==='mundane');
  if(!mundane && !arcane.length && !held.some(l=>['stuck','barred'].includes(l.kind)))return no('no responsive restraint');
  return {ok:true,patch:{locks:b.locks.map(l=>l===arcane[0]?{...l,until:now+600}:
    l===mundane || held.includes(l) && ['stuck','barred'].includes(l.kind)?{...l,engaged:false}:l)}};
}

/** Pure authority decision, NOT a way to acquire or cast a spell. The adapter
 * calls it at resolution, after payment. Returned patches are installed once.
 * A passage may be a blind recess; `through` is geometry, not delivery. */
export function resolveObstacle({effect,b,site,design,now,actionId,duration}) {
  check(validDesign(effect,design),'design outside reviewed RAW');
  if(!site || (effect==='reshape'?!site.touch:!site.seen || site.feet>(effect==='release'?60:30)))return no('target no longer in reach');
  if(b.restrictions.some(r=>r.spells.includes(effect) && r.from<=now && now<r.until))return no('no effect on target');
  if(effect==='release')return knock(b,now);
  if(effect==='bore'?!['wood','plaster','stone'].includes(b.material):b.material!=='stone')return no('no effect on target');
  if(b.opening)return unsupported('overlapping or successive excavation at the same patch');
  if(design.kind==='coffer'){
    if(b.form==='section'||!small.includes(b.size))return no('not a stone object of Medium size or smaller');
    if(b.locks.length)return unsupported('reshaping a composite locked object');
    return {ok:true,patch:{form:'coffer',shape:{...design}}};
  }
  const dimensions=Object.fromEntries(dims.map(k=>[k,Math.min(b[k],design[k])]));
  return {ok:true,patch:{opening:{...dimensions,through:dimensions.depth===b.depth,origin:b.front,
    actionId,expires:effect==='bore'?now+duration:null}}};
}

// At disappearance eject each actual root and all its held objects. Authored
// safe spaces are ordered by distance to the CAST surface, not the far end.
const edgeId=(...parts)=>JSON.stringify(parts);
function loadsOf(id,positions){
  const byId=new Map(positions.map(p=>[p.id,p]));
  const root=p=>{while(p.holder!==null)p=byId.get(p.holder);return p.id;};
  return positions.filter(p=>root(p)===id).map(p=>({id:p.id,units:1}));
}
export function eject(b,positions) {
  const occupants=positions.filter(p=>p.at===b.interior);
  const empty=b.landings.filter(s=>!positions.some(p=>p.at===s.zone)).sort((a,c)=>a.feet-c.feet);
  const roots=occupants.filter(p=>p.holder===null);
  check(empty.length>=roots.length,'unsupported: missing unoccupied safe landing geometry');
  return roots.map(({id},i)=>{
    const loads=loadsOf(id,occupants),to=empty[i].zone;
    return {kind:'transfer',mode:'movement',edgeId:edgeId(b.id,b.interior,to),from:b.interior,to,
      ids:[id],loads,capacity:loads.length};
  });
}

// Same silhouettes and identifiers can front different locks/material/depth.
export function exampleScene(){
  const scene='authored:obstacle-workshop-v1';
  const surface=(id,form,material,depth)=>({id,form,material,depth,width:8,height:9,size:'Large',sourceRef:scene+'#'+id,
    front:'gallery',back:'court',interior:id+'-inside',open:false,locks:[],restrictions:[],
    sites:{gallery:{feet:1,seen:true,touch:true,known:[]}},hearing:{gallery:1,court:25},
    landings:[{zone:'landing-A',feet:1},{zone:'landing-B',feet:2},{zone:'landing-C',feet:3}]});
  const door=surface('leaf','door','wood',1),wall=surface('panel','section','stone',4);
  door.locks=[{id:'bolt-A',kind:'mundane',engaged:true},{id:'enchantment-B',kind:'arcane',engaged:true}];
  return {sourceRef:scene,zones:['gallery','court','landing-A','landing-B','landing-C',door.interior,wall.interior],
    barriers:[door,wall],events:[],entities:[]};
}

function geometry(scene){
  const barriers=new Map(),interiors=new Set(),lockIds=new Set(),edges=new Map();
  const zone=z=>scene.zones.includes(z);
  for(const b of scene.barriers){
    check(named(b.id)&&named(b.sourceRef)&&!barriers.has(b.id)&&!interiors.has(b.interior),'duplicate/invalid obstacle or interior');
    check([b.front,b.back,b.interior].every(zone)&&new Set([b.front,b.back,b.interior]).size===3 && dims.every(k=>positive(b[k])) &&
      ['section','door','object','coffer'].includes(b.form)&&named(b.material)&&[...small,'Large','Huge','Gargantuan'].includes(b.size),'invalid obstacle geometry');
    check(Object.entries(b.sites).every(([z,s])=>zone(z)&&Number.isFinite(s.feet)&&s.feet>=0 && typeof s.seen==='boolean' && typeof s.touch==='boolean' &&
      s.known.every(k=>['material','depth','size','height','width','restraints'].includes(k))),'invalid observed properties');
    // A scenario restriction applies at this patch, to these effects, during
    // this interval. It is not a new RAW spell immunity or an access rule.
    check(b.restrictions.every(r=>named(r.sourceRef)&&r.spells.every(e=>[...effectOf.values()].includes(e))&&
      Number.isSafeInteger(r.from)&&Number.isSafeInteger(r.until)&&r.from>=0&&r.from<r.until),'unattributed restriction');
    for(const l of b.locks){check(named(l.id)&&!lockIds.has(l.id)&&['mundane','arcane','stuck','barred','other'].includes(l.kind)&&typeof l.engaged==='boolean','invalid restraint');lockIds.add(l.id);}
    check(b.landings.length && new Set(b.landings.map(s=>s.zone)).size===b.landings.length && b.landings.every(s=>zone(s.zone)&&s.zone!==b.interior&&s.feet>=0&&Number.isFinite(s.feet)),'invalid safe landing spaces');
    barriers.set(b.id,b);interiors.add(b.interior);
    for(const z of [b.front,b.back,...b.landings.map(l=>l.zone)])for(const [from,to] of [[z,b.interior],[b.interior,z]]){
      const id=edgeId(b.id,from,to);edges.set(id,{id,from,to,sourceRef:b.sourceRef});
    }
  }
  function sense({actorId,positions,now}){
    const at=positions.find(p=>p.id===actorId).at,visible=[];
    for(const b of barriers.values()){
      const s=b.sites[at];if(!s?.seen && !s?.touch && at!==b.interior)continue;
      const opening=b.opening;
      visible.push({id:b.id,sourceRef:b.sourceRef,seen:s?.seen??false,touch:s?.touch??false,feet:s?.feet??0,form:b.form,
        open:b.open,...Object.fromEntries((s?.known??[]).map(k=>[k,k==='restraints'?b.locks.map(l=>({kind:l.kind,active:active(l,now)})):b[k]])),
        // The worked opening/straight tunnel is plainly perceptible at the
        // front and inside in this map. Hidden locks/expiry are not.
        opening:opening?Object.fromEntries(['width','height','depth','through'].map(k=>[k,opening[k]])):null,
        exits:opening?(at===b.interior?[b.front,...(opening.through?[b.back]:[])]:at===b.front?[b.interior]:[]):[]});
    }
    return {at,barriers:visible};
  }
  return {barriers,edges:[...edges.values()],sense};
}

let loaded;
async function dependency(){
  if(loaded)return loaded;
  const root=new URL('./',import.meta.url),read=p=>readFileSync(new URL(p,root));
  const manifest=read('manifest.json'),edition=hash(manifest);
  check(basename(fileURLToPath(root))===edition,'changed obstacle address');
  for(const [p,h] of Object.entries(JSON.parse(manifest)))check(hash(read(p))===h,'changed obstacle edition: '+p);
  const {native,picks,prints}=JSON.parse(read('obstacle.json'));
  check(/^[a-f0-9]{64}$/.test(native),'invalid party address');
  const lib=n=>import(new URL(`../${native}/adventure/${n}.mjs`,root));
  const [{loadEdition},{openParty},{Actor,Dice},{createInformationState,createInformationResolver}]=await Promise.all(['native_source','party_source','native','information'].map(lib));
  const E=loadEdition();check(E.address===native,'different party dependency');
  for(const [n,p] of Object.entries(prints))check(equal(E.index.print(n),p.ref),'different native printing: '+n);
  return loaded={edition,native,picks,prints,openParty,Actor,Dice,createInformationState,createInformationResolver};
}

// Prepare initial gear rows and component/readability queries, not a parallel
// inventory ledger. After construction, all holder checks read Session custody.
export function obstacleEquipment(members,session){
  const equipment=[], inventories=new Map();
  for(const m of members){
    const items=[];
    for(const form of [...m.materials??[],...(m.book?['spellbook']:[])]){
      const lot={id:JSON.stringify(['gear',m.id,items.length]),kind:'item',holder:m.id};
      equipment.push(lot);items.push({...lot,form});
    }
    function read(){const s=session(),held=items.filter(l=>(s?s.position(l.id).holder:l.holder)===m.id).map(({id,form})=>({id,form}));
      return {revision:JSON.stringify(held),held,canSpeak:m.canSpeak??true,freeHand:m.freeHand??true,
        ...(m.wearingArmor!==undefined && {wearingArmor:m.wearingArmor,usingShield:false})};}
    inventories.set(m.id,{read,readableBook:()=>read().held.some(l=>l.form==='spellbook'),allows:(_n,c)=>{
      const inv=read();return (!c.verbal||inv.canSpeak)&&(!c.somatic||inv.freeHand)&&c.materials.every(r=>inv.freeHand && !r.consumed && !r.minCp &&
        inv.held.some(l=>l.form===r.text || r.focusOrPouchAllowed && l.form==='component pouch'));}});
  }
  return {equipment,inventories};
}

// The asynchronous step verifies the sibling and parent; the returned binder
// can run synchronously before the caller constructs the one Session.
export async function loadObstacleBinding(){
  const dep=await dependency();
  return options=>bindObstacles(dep,options);
}

function bindObstacles({edition,native,prints,Actor},{party,scene,members,inventories}){
  check(party?.edition===native && party.actors.length===members.length && party.actors.every((m,i)=>
    m.actor instanceof Actor && m.id===members[i].id && m.actor.p.adventureActorId===m.id && inventories.has(m.id)),
    'need the bound native obstacle party');
  scene=structuredClone(scene);
  const geo=geometry(scene),get=id=>geo.barriers.get(id);
  const actors=new Map(party.actors.map(a=>[a.id,a]));
  const method=(id,sourceRef,methods)=>({id,sourceRef,edition,testRefs,propose:()=>[],begin:()=>({ok:true}),...methods});
  const rows=a=>a.sourceInventory.filter(r=>r.grantId && effectOf.has(r.resource) && r.families?.length && equal(r.printRef,prints[r.resource].ref));
  const owned=new Map(party.actors.map(a=>[a.id,rows(a)]));
  const acquiredBookRow=(access,b)=>b.basis==='spellbook' && access.longBook.includes(b.resource) &&
    access.grants.some(g=>g.id===b.grantId && g.resource===b.resource && g.acquisition==='acquired');
  const hasAcquiredBook=(a,spell)=>{
    const access=a.access();
    return a.sourceInventory.some(b=>b.resource===spell && b.grantId &&
      equal(b.printRef,prints[spell].ref) && acquiredBookRow(access,b));
  };
  // Augment observations privately for proposal logic only. The Session always
  // keeps the original IO, so version, commitment and native enrolment agree.
  function discovery(o,{prices=false}={}){
    const id=o.actorId,a=actors.get(id),s=a.io.snapshot(),paths=[],study=[],access=a.access();
    for(const b of owned.get(id)){
      const spell=b.resource,grantId=b.grantId,effect=effectOf.get(spell);
      // Prospective copying grants describe possible future acquisition. A
      // rest can study only the current, actually acquired book contents.
      const inBook=acquiredBookRow(access,b) && inventories.get(id).readableBook();
      if(!access.prepared.includes(spell) && (b.basis==='class-list' || inBook))study.push({spell,effect,basis:b.basis});
      if(prices)for(const {cost:c} of a.io.enumerate({actorId:id,claim:{spell,grantId}},s)){
        if(c.duration===6 && c.channel==='main' && !(s.state.slotTurn && c.slotRank!==null))
          paths.push({spell,grantId,effect,route:c.route,rank:c.rank});
      }
    }
    return {...o,own:{state:{...o.own.state,paths,study}}};
  }
  const study=o=>studyOptions(discovery(o));
  function spells(n){
    const print=prints[n],sourceRef=print.ref.sourceId,effect=effectOf.get(n),id='obstacle:'+n;
    const propose=o=>proposals(discovery(o,{prices:true}),n);
    return method(id,sourceRef,{propose,precheck(o,d){
      check(d.spell===n && validDesign(effect,d.design) && propose(o).some(p=>p.target===d.target && p.grantId===d.grantId && p.route===d.route && p.rank===d.rank && p.design?.kind===d.design?.kind),'no observed compatible target or legal payment/design');
      return actors.get(o.actorId).io.plan(o,d);},
      resolve(ctx){const b=get(ctx.attempt.target),site=b.sites[ctx.positions.find(p=>p.id===ctx.actorId).at];
        check(ctx.paid,'obstacle spell without native payment');
        const d=resolveObstacle({effect,b,site,design:ctx.attempt.design,now:ctx.now,actionId:ctx.actionId,
          duration:effect==='bore'?print.row.duration[0].duration.amount*3600:null});
        // A missing mechanism is NOT a ResolutionRefused. Session retains the
        // accepted start payment and invalidates assessment through #fault.
        if(d.gap)throw new Error(`unsupported obstacle interaction (${b.sourceRef}, ${b.id}): ${d.gap}`);
        const information=[];
        if(effect==='release' && site?.seen && site.feet<=60)information.push({kind:'knock',origin:b.id,feet:300,sourceRef,
          heardBy:ctx.positions.filter(p=>p.kind==='actor' && (b.hearing[p.at]??Infinity)<=300).map(p=>p.id)});
        return {...d,apply:d.ok,information};},
      apply(ctx,d){Object.assign(get(ctx.attempt.target),structuredClone(d.patch));},
      world(ctx){const b=get(ctx.attempt.target),p=b.opening;
        if(effect==='bore' && p?.actionId===ctx.attempt.cast && p.expires===ctx.now)return {ok:true,apply:true,patch:{opening:null},effects:eject(b,ctx.positions)};
        if(effect==='release' && b.locks.some(l=>l.until===ctx.now))return {ok:true,apply:true,patch:{locks:b.locks.map(l=>l.until===ctx.now?{...l,until:0}:l)}};
        return {ok:true};}});
  }
  const shut=method('shut',scene.sourceRef,{world:()=>({ok:true,apply:true}),apply:ctx=>{get(ctx.attempt.target).open=false;}});
  const operate=method('open-object',scene.sourceRef,{
    propose:o=>o.visible.barriers.filter(b=>b.form==='door' && !b.open && b.touch).map(b=>({target:b.id})),
    precheck(o,d){check(this.propose(o).some(p=>p.target===d.target),'no closed reachable door');return {channel:'main',duration:6,payment:null};},
    resolve(ctx){const b=get(ctx.attempt.target);
      return b.sites[ctx.positions.find(p=>p.id===ctx.actorId).at]?.touch && !b.locks.some(l=>active(l,ctx.now))?{ok:true,apply:true}:no('door does not open');},
    apply:ctx=>{get(ctx.attempt.target).open=true;}});
  const walk=method('walk-passage',scene.sourceRef,{
    propose:o=>o.visible.barriers.flatMap(b=>b.exits.map(to=>({target:b.id,to}))),
    precheck(o,d){check(this.propose(o).some(p=>p.target===d.target && p.to===d.to),'no visible passage leg');return {channel:'movement',duration:6,payment:null};},
    resolve(ctx){const b=get(ctx.attempt.target),p=b.opening,m=members.find(a=>a.id===ctx.actorId),from=ctx.positions.find(x=>x.id===m.id).at,to=ctx.attempt.to;
      if(!p || !(from===b.front && to===b.interior || from===b.interior && (to===b.front || p.through && to===b.back)))return no('route closed');
      // Reviewed map: one straight leg no longer than the passage plus the
      // surface approach. Explicit unsqueezed travel envelope incl. hand gear.
      if((m.width??3)>p.width || (m.height??5)>p.height || p.depth+(b.sites[b.front]?.feet??0)>ctx.own.state.speed)return no('does not fit or reach');
      const loads=loadsOf(m.id,ctx.positions);
      return {ok:true,effects:[{kind:'transfer',mode:'movement',edgeId:edgeId(b.id,from,to),from,to,ids:[m.id],loads,capacity:loads.length}]};}});
  const worldEvents=scene.events.map(e=>{check(e.kind==='shut' && get(e.target)?.form==='door' && named(e.sourceRef),'unsupported closing event');return {...e,adapterId:shut.id};});
  function scheduleExpiry(session,d,cast,end,deadline=Infinity){
    if(d.adapterId!=='obstacle:'+d.spell || !effectOf.has(d.spell))return;
    const delay=d.spell==='Passwall'?prints.Passwall.row.duration[0].duration.amount*3600:d.spell==='Knock'?600:null;
    if(delay && end+delay<deadline)session.schedule({at:end+delay,adapterId:d.adapterId,sourceRef:prints[d.spell].ref.sourceId,target:d.target,cast});
  }
  // Keep the initial elective-source diagnostic as history. A later real book
  // grant satisfies current acquisition, without certifying the old elective
  // source or making physical access to a dropped book available.
  const acquisitionNeeds=new Map(),initialAcquisitionDiagnostics=[];
  for(const a of party.actors){for(const r of a.sourceInventory){if(a.identity==='Wizard' && effectOf.has(r.resource) && r.basis==='elective'){
    const message=`${a.id}: elective ${r.resource} is not represented acquisition`;
    acquisitionNeeds.set(JSON.stringify([a.id,r.resource]),{actor:a,spell:r.resource,message});
    if(!hasAcquiredBook(a,r.resource))initialAcquisitionDiagnostics.push({kind:'initial-unverified-elective',
      at:party.clock(),actorId:a.id,resource:r.resource,sourceRef:structuredClone(r.sourceRef),grantId:r.grantId??null,message});
  }}}
  return Object.freeze({adapters:[...effectOf.keys()].map(spells).concat([shut,operate,walk]),edges:geo.edges,
    sense:geo.sense,worldEvents,scheduleExpiry,study,barrier:id=>structuredClone(get(id)),
    gaps:()=>[...acquisitionNeeds.values()].filter(r=>!hasAcquiredBook(r.actor,r.spell)).map(r=>r.message),
    acquisitionHistory:()=>structuredClone(initialAcquisitionDiagnostics),
    facts:(session,id)=>session.audit().filter(e=>['completion','failure'].includes(e.type)).flatMap(e=>
      e.information.filter(i=>i.heardBy?.includes(id)).map(({heardBy,...f})=>({...f,at:e.at})))});
}

/** Standalone workshop API. Only its Session-specific rest callback needs a
 * forwarding IO. Composed bindings leave both rest and turns to their owner. */
export async function openObstacles({scene=exampleScene(),members,seed=924}={}){
  const dep=await dependency(),{edition,picks,openParty,Dice,createInformationState,createInformationResolver}=dep;
  members=structuredClone(members??picks.map((pick,i)=>({id:'member-'+(i+1),pick,zone:scene.zones[0],materials:['soft clay','a pinch of sesame seeds'],book:true})));
  let session;
  const clock=()=>session?.now??0,restEvents=new Map(),{equipment,inventories}=obstacleEquipment(members,()=>session);
  const party=openParty({members:members.map(m=>({...m,inventory:inventories.get(m.id),lastLongRestFinished:m.lastLongRestFinished??null})),clock,dice:new Dice(seed),
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const binding=bindObstacles(dep,{party,scene,members,inventories});
  const canRest=id=>{const state=party.rests.state(id);return !state.active && !state.paused && (state.lastLongRestFinished??-Infinity)+57600<=clock();};
  const rest={id:'rest',sourceRef:'r1/variantrule/XPHB/Long%20Rest',edition,testRefs,
    propose:o=>binding.study(o).length && canRest(o.actorId)?[{kind:'long'}]:[],
    precheck(o,d){check(d.kind==='long' && canRest(o.actorId),'no reviewed rest window');
      return {channel:'exclusive',duration:28800,rest:'long',onInterrupt:true,payment:null};},begin:()=>({ok:true,apply:true}),
    resolve:()=>({ok:true}),interrupt:()=>({ok:true,apply:true}),apply(ctx){if(ctx.phase==='begin')party.rests.begin(ctx.actorId,'long');else party.rests.abandon(ctx.actorId);}};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(a=>({id:a.id,identity:a.identity,
    zone:members.find(m=>m.id===a.id).zone,io:{...a.io,finishRest(req){
      check(req.actorId===a.id && req.expectedVersion===a.io.snapshot().version,'stale rest');
      const r=party.rests.apply(party.rests.finish(a.id).recovery);check(r.status==='applied','no actual recovery');restEvents.set(req.actionId,r.event);
      return {ok:true,recovery:r.event.recoveryEvidence,completionEvent:r.event};}}})),
    entities:[...equipment,...scene.entities],zones:scene.zones.map(id=>({id,sourceRef:scene.sourceRef})),edges:binding.edges,
    worldEvents:binding.worldEvents,adapters:[...binding.adapters,rest],geometry:{sense:binding.sense},knowledgeView:id=>binding.facts(session,id)});
  function start(id,d){
    const [q]=session.quotes(id,d);check(q,'no legal path');const cast=session.start(q),end=session.now+q.duration;
    binding.scheduleExpiry(session,d,cast,end);
    return {actionId:cast,end};
  }
  function prepare(id,restAction,occupations){const e=restEvents.get(restAction);check(session.preparationToken(restAction)?.id===e?.id && e?.actorId===id,'not a completed rest');party.actors.find(m=>m.id===id).prepare(e,occupations);}
  return Object.freeze({view:id=>session.view(id),study:id=>binding.study(session.view(id).observation),start,prepare,
    advanceTo:t=>session.advanceTo(t),interrupt:(id,reason)=>session.interrupt(id,reason,scene.sourceRef),
    // The following inspection surface (including raw quotes) is authority only.
    quotes:(id,d)=>session.quotes(id,d),party,now:clock,position:id=>session.position(id),barrier:binding.barrier,
    acquisitionHistory:()=>binding.acquisitionHistory(),
    audit:()=>session.audit(),assessment:()=>session.assessment(),gaps:()=>[...binding.gaps(),...party.gaps,...session.assessment().executionFaults.map(f=>f.reason)]});
}
