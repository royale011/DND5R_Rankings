// Materialized authority entry. Do not hand this object, inventory services,
// or the edition packet to decision code. clock is the Session world clock.
import {loadEdition} from './native_source.mjs';
import {Actor,prepareProfiles} from './native.mjs';
import {nativePayments} from './native_payments.mjs';
import {createCapabilityCatalog} from './capabilities.mjs';
import {createPreparationPlanner} from './preparation.mjs';
import {RestAuthority} from './rest.mjs';
import {RestCooldowns} from './casting.mjs';
import {check,digest} from './live_actor.mjs';
import {createInformationState as bundledInformationState} from './information.mjs';

const key=(...parts)=>JSON.stringify(parts);
const uniq=xs=>[...new Set(xs)];
const testRefs=['tests/test_adventure_party_edition.py'];
const freeze=x=>{if(x && typeof x==='object' && !Object.isFrozen(x)){Object.freeze(x);for(const v of Object.values(x))freeze(v);}return x;};

/** members: [{id,pick,inventory,lastLongRestFinished,interventionHistory?}].
 * createInformationState is the real bundled factory. bindInformation(state)
 * supplies the task's resolver constructed with that exact opaque state and
 * its real opportunities/IO. It is the information observer, NOT a second
 * recovery implementation. Only long rest affects long-rest information uses.
 * No source grants or feature overrides are accepted from a declaration.
 */
export function openParty({members,clock,dice,createInformationState,bindInformation}){
  const E=loadEdition(),{packet,index}=E;
  check(packet.edition==='adventure-party-transactions-v1','expected a party edition');
  check(typeof clock==='function' && createInformationState===bundledInformationState && typeof bindInformation==='function','missing bundled information or shared world authority');
  check(members?.length && members.length===new Set(members.map(m=>m.id)).size,'empty party or duplicate actor');
  const world=structuredClone(packet.world),gaps=new Set(),rows=new Map(),specs=new Map(),adapters=new Map();
  freeze(packet);
  world.adventurePrepared=Object.create(null);world.clericSet=new Set();
  for(const member of members){
    const {id,pick}=member,sel=Object.hasOwn(packet.selections,pick)&&packet.selections[pick];
    check(sel && typeof id==='string' && id && !member.grants,'missing selection/id or foreign grant input');
    const a=sel.access,grants=[],sourceInventory=[];
    const missing=(reason,resource,sourceRef,extra={})=>gaps.add(JSON.stringify({actorId:id,profileRef:sel.sourceId,reason,resource,sourceRef,...extra}));
    const inventoryRow=(sourceRef,resource,handler,extra={})=>sourceInventory.push({sourceRef,resource,handler,...extra});
    for(const row of a.gaps)missing(row.reason,row.resource??null,row.spellRef??row.classRef??a.subjectRef,row);
    for(const row of sel.bindingGaps)missing(row.reason,row.resource,row.sourceRef,{canonicalGrantId:row.grant});
    inventoryRow(a.subjectRef,sel.identity,null);
    for(const f of sel.classFeatures){
      inventoryRow(f,f.name,null);
      missing('no complete task feature handler',f.name,f);
    }
    for(const g of [...a.planner.grants,...sel.direct]){
      const gid=key(id,sel.sourceId,g.id),spec=sel.rules[g.id];
      grants.push({...g,id:gid});
      if(spec){
        specs.set(gid,spec);
        const k=key(g.resource,g.route);
        if(!adapters.has(k))adapters.set(k,{id:k,resource:g.resource,routes:[g.route],sourceRef:spec.printRef,effectTags:[],
          limits:{scope:'casting-transaction-only'},testRefs,status:'partial'});
        if(sel.identity==='Cleric' && spec.basis==='class-list')world.clericSet.add(g.resource);
        missing('missing task effect/target handler',g.resource,spec.printRef,{grantId:gid});
        const d=index.describe(spec.printRef,'slot');
        if(!d || world.spells[g.resource]?.level!==d.rules.level || world.spells[g.resource]?.permissionBooks)
          missing('missing reviewed spell descriptor or native definition/permission',g.resource,spec.printRef,{grantId:gid});
        else if(d.rules.baseTime.unit==='reaction')missing('reaction/duplication selector or real trigger and turn authority required',g.resource,spec.printRef,{grantId:gid});
      }
      inventoryRow(g.sourceRef,g.resource,spec?'native-casting-transaction':null,{canonicalGrantId:g.id,grantId:gid,
        basis:a.grantBasis[g.id]??spec?.basis,families:spec?.families??[],ruleRef:spec?.ruleRef??null,
        printRef:spec?.printRef??a.prints[g.resource]?.sourceRef??null});
    }
    // These profile lanes can represent additional routes even for a spell
    // which already has a working prepared transaction. They are not grants.
    for(const field of ['gear','free','mastery','ritual']){
      const value=sel.profile[field]??[];
      for(const n of Array.isArray(value)?value:Object.keys(value)){
        if(field==='mastery' && grants.some(g=>g.resource===n && specs.get(g.id)?.basis==='spell-mastery'))continue;
        if(field==='ritual' && grants.some(g=>g.resource===n && specs.get(g.id)?.basis==='wizard-ritual'))continue;
        const ref=a.prints[n]?.sourceRef??sel.sourceId;
        inventoryRow(ref,n,null,{profileField:field});missing('unbound represented '+field+' route/custody',n,ref);
      }
    }
    rows.set(id,{member:{...member},sel,grants,sourceInventory:freeze(sourceInventory)});
  }
  const manifest=new Map();
  for(const r of [...index.sources,...packet.sources]){
    const k=key(r.path,r.pointer,r.sourceId);
    check(!manifest.has(k)||manifest.get(k).sha256===r.sha256,'changed source alias');manifest.set(k,r);
  }
  const catalog=createCapabilityCatalog({edition:E.address,sources:[...manifest.values()],adapters:[...adapters.values()]});
  let rests,resolver;
  const cooldowns=new RestCooldowns({acceptLongRest:e=>rests.consume(e,'recovery-observers')===e});
  const actors=[];
  for(const [id,r] of rows){
    const {member:m,sel,grants,sourceInventory}=r,a=sel.access;
    const planner=createPreparationPlanner({catalog,actorId:id,...a.planner,grants});
    const s=planner.access,{cls,level}=s;
    const [p]=prepareProfiles([{...structuredClone(sel.profile),adventureActorId:id}],world);
    check(p.cls===cls && p.level===level && !p.short && !p.publication && !p.named,'unreviewed actor');
    const h=m.interventionHistory;
    if(cls==='Cleric' && level>=20){
      check(h && sel.classFeatures.some(f=>f.name==='Greater Divine Intervention'),'level 20 requires explicit intervention history and feature');p.greater=true;
    }
    if(h!=null){
      check(cls==='Cleric' && level>=10 && Number.isSafeInteger(h.remainingLongRests) && h.remainingLongRests>=0 && h.remainingLongRests<=8 && typeof h.evidence==='string' && h.evidence,'invalid intervention history');
      p.readyDI=true;
      if(h.remainingLongRests)cooldowns.start(id,'Divine Intervention',h.remainingLongRests,key(id,h.evidence));
    }
    world.adventurePrepared[id]={prepared:[...s.prepared],arcanum:[...s.arcanum]};
    const actor=new Actor(p,world,0,0,'original');if(h?.remainingLongRests)actor.di=false;
    const io=nativePayments({actor,access:()=>planner.access,catalog,index,inventory:m.inventory,dice,cooldowns,profileRef:sel.sourceId,gaps,
      qualified:g=>specs.get(g.id)});
    r.actor=actor;r.io=io;r.window=null;
    function prepare(event,ordinaryPrepared){
      check(event && event===r.window && clock()===event.at && event.actorId===id,'not at this actor\'s completed rest');
      const short=event.kind==='short-rest',book=cls==='Wizard';
      check(book && (!short||level>=5) || cls==='Cleric' && !short,'no reviewed preparation window');
      const state=planner.access,capacity=state.prepCapacity,route=book?(short?'shortBook':'longBook'):'class-list';
      const rule=sel.classFeatures.find(f=>f.name===(short?'Memorize Spell':'Spellcasting'));
      check(rule && (book||state.fullLongPreparation),'missing active preparation feature');
      const locked=new Set([...state.alwaysPrepared,...state.fixedPrepared,...state.arcanum]);
      const pool=uniq(grants.filter(g=>specs.get(g.id)?.basis===(book?'spellbook':'class-list') && !locked.has(g.resource)).map(g=>g.resource));
      const old=state.ordinaryPrepared;
      check(Array.isArray(ordinaryPrepared) && ordinaryPrepared.length<=capacity && ordinaryPrepared.length>=old.length &&
        new Set(ordinaryPrepared).size===ordinaryPrepared.length && ordinaryPrepared.every(n=>old.includes(n)||pool.includes(n)), 'invalid represented occupations');
      const added=ordinaryPrepared.filter(n=>!old.includes(n));
      if(short)check(ordinaryPrepared.length===old.length && added.length<=1,'Memorize Spell replaces one spell');
      if(book)for(const n of added)check(m.inventory.readableBook?.(id,{resource:n,route:'preparation'})===true,'cannot study actual book');
      if(ordinaryPrepared.length>old.length)check(a.occupancy.confirmedVacancies>0 && a.occupancy.vacancyRuleRef,'no proved vacancies');
      rests.consume(event,'preparation');r.window=null;
      const grant=planner.registerWindowGrant({id:'prep:'+event.id,actorId:id,sourceRef:rule,eventId:event.id,windowKind:event.kind,
        accessRoute:route,cls,minLevel:short?5:1,eligiblePool:pool,remainingChanges:short?1:capacity,capacity,mode:short?'replace':'refill'});
      const token=planner.openWindow(event,grant);
      io.bindCommitted(planner.commitPrep(token,{ordinaryPrepared,formulaPrepared:state.formulaPrepared}));
    }
    actors.push(Object.freeze({id,identity:cls,actor,io:Object.freeze({snapshot:io.snapshot,enumerate:io.enumerate,commit:io.commit,plan:io.plan}),
      access:()=>planner.access,sourceInventory,selection:sel.sourceId,occupancy:a.occupancy,prepare,lastLongRestFinished:m.lastLongRestFinished}));
  }
  // Even a scheduler applying an interrupted-long-rest receipt takes this
  // same path. Observers see the actual event identity, not a history copy.
  class PartyRests extends RestAuthority{
    begin(id,...args){const result=super.begin(id,...args);rows.get(id).window=null;return result;}
    resume(id,...args){const result=super.resume(id,...args);rows.get(id).window=null;return result;}
    apply(handle){const result=super.apply(handle);if(result.status!=='applied')return result;
      const e=result.event,r=rows.get(e.actorId);
      if(e.kind==='long-rest'){r.io.afterRecovery(e);check(resolver.acceptRecovery(e)?.status==='accepted','information recovery was not accepted');}else this.consume(e,'recovery-observers');
      r.window=e;return result;
    }
  }
  rests=new PartyRests({clock,actors,health:id=>{const a=rows.get(id).actor;return {hp:a.hp,dead:a.dead};},
    revision:id=>rows.get(id).io.snapshot().version,recover:req=>rows.get(req.actorId).io.recover(req)});
  const informationState=createInformationState({verifyLongRest:e=>e?.kind==='long-rest' && rests.consume(e,'information')===e});
  resolver=bindInformation(informationState);check(typeof resolver?.acceptRecovery==='function','need actual information recovery observer');
  const sourceSnapshot=digest([E.address,actors.map(a=>[a.id,a.selection])]);
  return Object.freeze({edition:E.address,sourceSnapshot,actors:Object.freeze(actors),clock,rests,cooldowns,informationState,information:resolver,catalog,gaps,
    attestSources:()=>({complete:false,sourceSnapshot,reason:'represented base selections and partial casting transactions only; not a task handler or acquisition census'})});
}
