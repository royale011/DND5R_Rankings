// Intrinsic TftYP gate/key authority. Custody and coordinates come exclusively
// from the enclosing real Session; serialized key descriptions prove neither.
// No character item-attunement slots or short-rest key activation are invented.
const need=(v,m)=>{if(!v)throw Error(m);};
const clone=x=>structuredClone(x);
export function bindKeyedGates({keys,white,black,places,world,refs,clock,portalReading='endpoint-union'}){
  need(['endpoint-union','origin-area-only'].includes(portalReading),'unknown portal reading');
  const stock=new Map(keys.map(k=>[k.id,{...clone(k),zones:new Set(k.zones),destroyed:false}]));
  const gates=new Map([...white.map(g=>({...clone(g),kind:'white'})),...black.map(g=>({...clone(g),kind:'black',disrupted:false}))].map(g=>[g.id,g]));
  const applied=new Map(),portals=new Map(),lastEntry=new Map(),dispels=new Map(),events=[];
  let revision=0,serial=0;
  const place=id=>world.position(id).at;
  const location=id=>places[place(id)];
  const key=id=>{const k=stock.get(id);need(k,'unknown glyph key');return k;};
  const gate=id=>{const g=gates.get(id);need(g,'unknown gate');return g;};
  const live=id=>stock.has(id)&&!stock.get(id).destroyed;
  const onPerson=(id,actor)=>live(id)&&world.onPerson(id,actor);
  const held=(id,actor)=>onPerson(id,actor)&&world.held(id,actor);
  const owned=(actor,zone)=>[...stock.values()].filter(k=>onPerson(k.id,actor)&&(!zone||k.zones.has(zone)));
  const roomOf=id=>location(id)?.area;
  const atRim=(actor,g)=>g.rims.includes(place(actor));
  function applicationLive(kid,gid){
    if(!live(kid))return false;
    const g=gate(gid),p=world.position(kid);
    if(p.holder===null)return p.at===g.field;
    return world.held(kid,p.holder)&&atRim(p.holder,g);
  }
  function portalLive(p){
    const area=roomOf(p.creator);
    return !p.closed&&(portalReading==='endpoint-union'?[p.fromArea,p.toArea].includes(area):area===p.fromArea);
  }
  const incoming=gid=>[...portals.values()].filter(p=>p.to===gid&&portalLive(p));
  function fieldActive(id){return ![...applied].some(([kid,gid])=>gid===id&&applicationLive(kid,gid))&&!incoming(id).length;}
  const log=(kind,data)=>{const row={id:'gate-event-'+(++serial),at:clock(),kind,...clone(data)};events.push(row);revision++;return row;};
  const canApply=(actor,kid,gid)=>{
    const g=gate(gid);return world.able(actor)&&held(kid,actor)&&atRim(actor,g)&&
      (g.kind==='black'||g.zones.some(z=>key(kid).zones.has(z)));
  };
  function sync(){
    const changes=[];
    for(const [kid,gid] of applied)if(!applicationLive(kid,gid)){applied.delete(kid);changes.push(log('application-ended',{key:kid,gate:gid}));}
    for(const p of portals.values())if(!p.closed&&!portalLive(p)){p.closed=true;changes.push(log('portal-closed',{portal:p.id,creator:p.creator,area:roomOf(p.creator),reading:portalReading}));}
    return changes;
  }
  function applyKey(actor,kid,gid){
    need(canApply(actor,kid,gid),'key not actually held at a matching gate');
    applied.set(kid,gid);return log('key-applied',{actor,key:kid,gate:gid});
  }
  function preparePortal(actor,kid,from,to){
    const a=gate(from),b=gate(to);
    need(a.kind==='black'&&b.kind==='black'&&a.id!==b.id,'two different black gates required');
    need(canApply(actor,kid,from),'no actual source gate/key contact');
    need(key(kid).zones.has(b.zone),'no destination-zone attunement');
    // Concurrent portals through the SAME aperture are not silently combined
    // or forbidden as a RAW rule. The caller must treat this branch as a gap.
    if([...portals.values()].some(p=>portalLive(p)&&(p.from===from||p.to===from)))return {gap:'overlapping portal aperture needs a scene binding'};
    return {actor,kid,from,to,fromArea:a.area,toArea:b.area};
  }
  function openPortal(ticket){
    const q=preparePortal(ticket.actor,ticket.kid,ticket.from,ticket.to);need(!q.gap,'portal aperture changed');
    applyKey(q.actor,q.kid,q.from);
    const p={id:'portal-'+(++serial),creator:q.actor,from:q.from,to:q.to,fromArea:q.fromArea,toArea:q.toArea,createdAt:clock(),closed:false};
    portals.set(p.id,p);log('portal-opened',p);return clone(p);
  }
  function crossing(actor,pid,from){
    const p=portals.get(pid);need(p&&portalLive(p),'portal is no longer maintained by its original opener');
    need([p.from,p.to].includes(from)&&atRim(actor,gate(from))&&world.able(actor),'no current portal approach');
    const to=from===p.from?p.to:p.from;
    if(fieldActive(from))return {blocked:'active-source-field',gate:from};
    const arrivalKey=owned(actor).find(k=>held(k.id,actor));
    if(fieldActive(to)&&!arrivalKey)return {blocked:'active-destination-field',gate:to};
    // A carried, actually held key can be applied at the destination contact
    // in this same crossing. The Session must install that real arrival first;
    // no keyless traveller receives an implicit destination suppression.
    return {portal:pid,from,to,landing:gate(to).rims[0],applyOnArrival:fieldActive(to)?arrivalKey.id:null};
  }
  function whiteCrossing(actor,gid){
    const g=gate(gid);need(g.kind==='white'&&atRim(actor,g)&&world.able(actor),'no white gate approach');
    if(fieldActive(gid))return {blocked:'active-field',gate:gid};
    return {from:place(actor),landing:g.rims.find(p=>p!==place(actor)),gate:gid};
  }
  function contactGrant(receipt){
    // The comms authority consumes a genuine, current receiver receipt; a
    // copied JSON message cannot provide this authorization.
    const q=world.consumeContact(receipt);need(q,'foreign/stale contact-stone receipt');
    need(q.zone&&Array.isArray(q.keys)&&q.keys.length,'missing received attunement request');
    for(const id of q.keys){need(live(id),'contact target key destroyed');key(id).zones.add(q.zone);}
    return log('contact-attunement',{request:q.id,actor:q.actor,receiver:q.receiver,zone:q.zone,keys:q.keys});
  }
  function canCopy(actor,source,target,zone){
    if(source===target||!live(target)||!held(source,actor)||!key(source).zones.has(zone)||!world.able(actor))return false;
    const other=world.position(target).holder;
    // Only the originating holder acts. The other creature may be unable to
    // act while still alive and actually holding the touching target key.
    return !!other&&other!==actor&&world.livingCreature(other)&&held(target,other)&&world.keysTouch(source,target);
  }
  function copyEligibility(actor,source,target,zone){
    need(canCopy(actor,source,target,zone),'source/target holder, living creature or key contact mismatch');
    return world.position(target).holder;
  }
  function copyAttunement(actor,source,target,zone,proof){
    const recipient=copyEligibility(actor,source,target,zone);
    const roll=world.consumeArcana(proof,{actor,operation:'copy',source,target,zone,dc:15});
    need(roll,'foreign/replayed copy check');const passed=roll.total>=15;
    if(passed)key(target).zones.add(zone);
    else if(roll.total<=10){key(source).destroyed=true;applied.delete(source);}
    return log('attunement-copy',{actor,recipient,source,target,zone,dc:15,roll,passed,destroyed:!live(source)});
  }
  function canDisrupt(actor,gid){
    const g=gate(gid);return g.kind==='black'&&world.able(actor)&&atRim(actor,g)&&owned(actor,g.zone).length>0&&
      world.knows(actor,'need-disruption')&&world.knows(actor,'black-gate-nature');
  }
  function dispel(gid,proof){
    need(gate(gid).kind==='black'&&world.consumeDispel(proof,gid),'unpaid/foreign Dispel Magic');
    const e=log('dispel-applied',{gate:gid,actor:proof.actor,actionId:proof.actionId,sourceRef:refs.dispel});
    dispels.set(gid,{at:clock(),event:e.id});return e;
  }
  const advantage=gid=>dispels.has(gid)&&clock()>=dispels.get(gid).at&&clock()-dispels.get(gid).at<=60;
  function disrupt(actor,gid,proof){
    need(canDisrupt(actor,gid),'missing actual knowledge/key/touch for disruption');
    const roll=world.consumeArcana(proof,{actor,operation:'disrupt',gate:gid,dc:15});
    need(roll,'foreign/replayed disruption check');const g=gate(gid),passed=roll.total>=15;
    if(passed)g.disrupted=true;
    return log('black-gate-disruption',{actor,gate:gid,dc:15,roll,passed,disrupted:g.disrupted,
      dispel:advantage(gid)?clone(dispels.get(gid)):null});
  }
  function intrusion(actor,gid){
    const g=gate(gid),turn=world.currentTurn(actor);
    need(turn&&turn.actorId===actor&&world.able(actor)&&atRim(actor,g)&&fieldActive(gid),'no actual active-field entry on this actor turn');
    // This entry path is intentionally unkeyed. Applying a held key has its
    // own real physical interaction; it is not a party-wide permission flag.
    need(!owned(actor,null).some(k=>held(k.id,actor)&&
      (g.kind==='black'||g.zones.some(z=>k.zones.has(z)))),'held matching key: use the bound key-application path');
    const keyId=actor+'|'+gid,first=lastEntry.get(keyId)!==turn;
    lastEntry.set(keyId,turn);
    return log('field-intrusion',{actor,gate:gid,turn:turn.id,first,pushFeet:10,damageDice:first?(g.kind==='black'&&g.disrupted?[3,6]:[2,4]):[0,4],
      sourceRef:g.kind==='black'&&g.disrupted?refs.black:refs.features,
      ruling:g.kind==='black'&&g.disrupted?'specific 3d6 operative value; the instead-of-2d6 comparison conflicts with general 2d4':null});
  }
  function returnGatehouse(actor,kid,gid){
    need(gate(gid).kind==='black'&&atRim(actor,gate(gid))&&onPerson(kid,actor)&&world.able(actor),'gatehouse return requires this creature\'s actual glyph key');
    return log('gatehouse-return',{actor,key:kid,from:gid,destination:'gatehouse',requiresGatehouseAttunement:false});
  }
  function barrier(method,from,to){
    const a=places[from],b=places[to];need(a&&b,'unknown barrier coordinates');
    if(a.zone===b.zone)return {allowed:true,sourceRef:refs.barriers,reason:'same-zone security does not prohibit this method'};
    if(['dimension-door','teleport','passwall','ethereal','incorporeal'].includes(method))return {allowed:false,sourceRef:refs.barriers,
      reason:'Doomvault cross-zone security',casterLearnsWhy:!['ethereal','incorporeal'].includes(method),...(method==='passwall'?{partial:'tunnel ends halfway'}:{})};
    return {allowed:false,sourceRef:refs.barriers,reason:'cross-zone movement requires a separately qualified white/black gate operation'};
  }
  return Object.freeze({revision:()=>revision,keys:()=>[...stock.values()].map(k=>({...k,zones:[...k.zones]})),
    keyLive:live,onPerson,held,owned:(actor,zone)=>owned(actor,zone).map(k=>k.id),attunements:id=>[...key(id).zones],
    gate:id=>clone(gate(id)),fieldActive,canApply,applyKey,preparePortal,openPortal,crossing,whiteCrossing,
    contactGrant,canCopy,copyEligibility,copyAttunement,canDisrupt,dispel,advantage,disrupt,intrusion,returnGatehouse,barrier,sync,
    portals:()=>[...portals.values()].map(p=>({...clone(p),active:portalLive(p)})),
    applications:()=>[...applied].map(([key,gate])=>({key,gate,active:applicationLive(key,gate)})),
    disrupted:()=>[...gates.values()].filter(g=>g.kind==='black'&&g.disrupted).map(g=>g.id),events:()=>clone(events),
    boundaryRulings:Object.freeze({portalReading,damage:'general2d4/disrupted3d6/disruption-failure2d6; printed parenthetical inconsistency retained',
      intrusion:'self-entry in this slice: physical-gate + actual own-turn identity; every entry pushes, no start-turn tick',
      overlappingPortals:'coverage gap, not a universal RAW prohibition'})});
}
