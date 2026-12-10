// Authority-side composition: the existing planner still owns every leveled
// preparation. Only the two class grant occupations change on a replacement.
import {check} from './live_actor.mjs';

const frozen=Object.freeze;
export function bindCantripLane(preparation,sel,p){
  const initial=sel.access.classCantrips;
  if(!initial)return preparation; // unrepresented positions are not vacancies
  const child=sel.sourcePacket,window=sel.cantripReplacement;
  const id=preparation.access.actorId,options=new Map();
  if(window){
    const byId=new Map(preparation.access.grants.map(g=>[g.id,g]));
    for(const {uid,grantId} of window.options){
      const grant=byId.get(JSON.stringify([id,sel.sourceId,grantId]));
      check(grant && sel.rules[grantId]?.basis==='class-cantrip' && grant.route==='direct' &&
        uid===grant.resource+'|XPHB' && !options.has(uid),'unbound replacement option');
      options.set(uid,grant);
    }
    check(initial.length===child.rules.capacity && initial.every(n=>p.known.has(n) &&
      options.get(n+'|XPHB')?.acquisition==='acquired'),'incomplete initial class cantrip lane');
  }
  function project(base,classCantrips,grants,cantripChanges){
    return frozen({...base,classCantrips,grants,cantripChanges,revision:base.revision+cantripChanges.length});
  }
  let baseSeen=preparation.access,selection=initial,changes=frozen([]),overrides=new Map();
  let access=project(baseSeen,selection,baseSeen.grants,changes);
  function refresh(){
    const base=preparation.access;
    if(base!==baseSeen){
      baseSeen=base;
      access=project(base,selection,frozen(base.grants.map(g=>overrides.has(g.id)?
        frozen({...g,acquisition:overrides.get(g.id)}):g)),changes);
    }
    return access;
  }
  function commitPrep(token,loadout){
    preparation.commitPrep(token,loadout);
    return refresh(); // includes newly acquired book grants, not cached originals
  }
  function replaceCantrip(event,dropped,chosen,consume){
    refresh();
    const old=options.get(dropped),next=options.get(chosen),current=access.classCantrips;
    check(window && old && next && current.includes(old.resource) && !current.includes(next.resource),
      'replace one current class selection with another represented class cantrip UID');
    const selected=frozen(current.map(n=>n===old.resource?next.resource:n));
    const grants=frozen(access.grants.map(g=>g.id===old.id?frozen({...g,acquisition:'eligible'}):
      g.id===next.id?frozen({...g,acquisition:'acquired'}):g));
    const change=frozen({eventId:event.id,actorId:id,at:event.at,ruleRef:window.ruleRef,dropped,chosen});
    const updated=project(preparation.access,selected,grants,frozen([...access.cantripChanges,change]));
    // Only the verified independent-origin map survives the loss of a class
    // position. Never seed knowledge from legacy task flags or list membership.
    const keep=Object.hasOwn(child.independentOrigins,old.resource);
    consume(); // identity, current window and single use, before any writes
    if(!keep)p.known.delete(old.resource);
    p.known.add(next.resource);
    for(const n of [old.resource,next.resource])if(n==='Guidance'||n==='Mending')p.taskPermissions[n.toLowerCase()]=p.known.has(n);
    selection=selected;changes=updated.cantripChanges;
    overrides.set(old.id,'eligible');overrides.set(next.id,'acquired');
    access=updated; // synchronous; native IO versions already include access.revision
    return change;
  }
  return frozen({get access(){return refresh();},registerWindowGrant:preparation.registerWindowGrant,
    openWindow:preparation.openWindow,commitPrep,replaceCantrip,
    acquireBook(proof){preparation.acquireBook(proof);return refresh();},
    replaceWizardMastery(proof){preparation.replaceWizardMastery(proof);return refresh();}});
}
