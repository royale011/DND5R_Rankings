// Authority-side rules for the reviewed base selections. No declaration can
// supply a rest receipt, component waiver, inventory witness or change limit.
import {check} from './live_actor.mjs';

/** A private inventory service may return one candidate {uid,held,proficient}
 * for this actor. Its custody/proficiency changes must advance read().revision.
 * The concrete held item is not projected in the quote. Normal V/S, costly
 * and consumed materials are still checked by allows/spend on the same IO. */
export function artificerComponents(sel,inventory,id){
  const tools=sel.toolsRequired;
  check(sel.identity==='Artificer' && tools,'missing EFA Tools Required source');
  return cast=>{
    const tool=inventory.artificerFocus?.(id);
    const rmi=sel.rmi?.rules.replicate.ref;
    const ownRmiFocus=tool?.rmi?.creatorId===id&&rmi&&
      ['path','pointer','sha256','sourceId'].every(k=>tool.rmi.featureRef?.[k]===rmi[k]);
    if(tool?.held!==true || !(tool.uid==="Thieves' Tools|XPHB" || tool.uid==="Tinker's Tools|XPHB" ||
        ownRmiFocus || (tool.proficient===true && tools.artisanUids.includes(tool.uid))))return false;
    cast.components.materials.push({text:'Artificer spellcasting tool in hand',minCp:0,consumed:false,focusOrPouchAllowed:false});
    cast.castingSourceRefs.push(tools.ruleRef,tools.groupRef);
    return true;
  };
}

export function prepareAtRest({r,planner,specs,clock,rests,ordinaryPrepared,event}){
  const {member,sel,grants,io}=r, {id,inventory}=member;
  check(event && event===r.window && clock()===event.at && event.actorId===id,"not at this actor's completed rest");
  const state=planner.access,{cls,level,prepCapacity:capacity}=state;
  const short=event.kind==='short-rest',book=cls==='Wizard';
  const daily=['Cleric','Druid','Artificer','Paladin','Ranger'].includes(cls);
  check(book && (!short||level>=5) || daily && !short && state.fullLongPreparation,'no reviewed preparation window');
  const one=short || cls==='Paladin' || cls==='Ranger';
  const route=book?(short?'shortBook':'longBook'):'class-list';
  const rule=sel.classFeatures.find(f=>f.name===(short?'Memorize Spell':'Spellcasting'));
  check(rule,'missing active preparation feature');
  const locked=new Set([...state.alwaysPrepared,...state.fixedPrepared,...state.arcanum]);
  const pool=[...new Set(state.grants.filter(g=>specs.get(g.id)?.basis===(book?'spellbook':'class-list') &&
    (!book||g.acquisition==='acquired') && !locked.has(g.resource)).map(g=>g.resource))];
  const old=state.ordinaryPrepared;
  check(Array.isArray(ordinaryPrepared) && ordinaryPrepared.length<=capacity && ordinaryPrepared.length>=old.length &&
    new Set(ordinaryPrepared).size===ordinaryPrepared.length && ordinaryPrepared.every(n=>old.includes(n)||pool.includes(n)), 'invalid represented occupations');
  const added=ordinaryPrepared.filter(n=>!old.includes(n));
  if(one)check(ordinaryPrepared.length===old.length && added.length<=1,'window replaces at most one spell');
  if(book)for(const n of added)check(inventory.readableBook?.(id,{resource:n,route:'preparation'})===true,'cannot study actual book');
  const occ=sel.access.occupancy;
  if(ordinaryPrepared.length>old.length){
    const freed=state.preparationVacancySource?state.preparationVacancies:0;
    check((occ.vacancyRuleRef?occ.confirmedVacancies:0)+freed>=ordinaryPrepared.length-old.length,'no proved vacancies');
  }
  rests.consume(event,'preparation');r.window=null;
  const grant=planner.registerWindowGrant({id:'prep:'+event.id,actorId:id,sourceRef:rule,eventId:event.id,windowKind:event.kind,
    accessRoute:route,cls,minLevel:short?5:1,eligiblePool:pool,remainingChanges:one?1:capacity,capacity,mode:one?'replace':'refill'});
  const token=planner.openWindow(event,grant);
  io.bindCommitted(planner.commitPrep(token,{ordinaryPrepared,formulaPrepared:state.formulaPrepared}));
}
