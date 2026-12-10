// Materialized authority entry. Do not hand this object, inventory services,
// or the edition packet to decision code. clock is the Session world clock.
import {loadEdition} from './native_source.mjs';
import {Actor,prepareProfiles} from './native.mjs';
import {nativePayments} from './native_payments.mjs';
import {bindMartialResources} from './martial_resources.mjs';
import {artificerComponents,prepareAtRest} from './class_casting.mjs';
import {bindCantripLane} from './cantrip_replacement.mjs';
import {bindPactTome} from './pact_tome.mjs';
import {createWizardScribingAuthority} from './wizard_scribing.mjs';
import {createWizardHighAuthority} from './wizard_high_features.mjs';
import {bindRmi} from './rmi.mjs';
import {bindWarlockCunning} from './warlock_cunning.mjs';
import {bindCastingActor,bindCastingIO} from './casting_inventory.mjs';
import {createCapabilityCatalog} from './capabilities.mjs';
import {createPreparationPlanner,normalizeAccess} from './preparation.mjs';
import {RestAuthority} from './rest.mjs';
import {RestCooldowns} from './casting.mjs';
import {check,digest} from './live_actor.mjs';
import {createInformationState as bundledInformationState} from './information.mjs';

const key=(...parts)=>JSON.stringify(parts);
const testRefs=['tests/test_adventure_party_edition.py','tests/test_adventure_base_casters.py'];
const subclassTests=['tests/test_adventure_subclass_party.py'];
const freeze=x=>{if(x && typeof x==='object' && !Object.isFrozen(x)){Object.freeze(x);for(const v of Object.values(x))freeze(v);}return x;};

/** members: [{id,pick,inventory,lastLongRestFinished,interventionHistory?}].
 * createInformationState is the real bundled factory. bindInformation(state)
 * supplies the task's resolver constructed with that exact opaque state and
 * its real opportunities/IO. It is the information observer, NOT a second
 * recovery implementation. Only long rest affects long-rest information uses.
 * Optional currentTurn(actor) belongs to the trusted scheduler: return the same
 * identity object during this exact Actor's turn and null otherwise. It does
 * not open a turn, refresh an action, start combat or pay for a declaration.
 * No source grants or feature overrides are accepted from a declaration.
 */
export function openParty({members,clock,dice,createInformationState,bindInformation,currentTurn=null}){
  const E=loadEdition(),{packet,index}=E;
  check(packet.edition==='adventure-party-transactions-v1','expected a party edition');
  check(typeof clock==='function' && createInformationState===bundledInformationState && typeof bindInformation==='function','missing bundled information or shared world authority');
  check(currentTurn===null || typeof currentTurn==='function','invalid martial turn authority');
  check(members?.length && members.length===new Set(members.map(m=>m.id)).size,'empty party or duplicate actor');
  const world=structuredClone(packet.world),gaps=new Set(),rows=new Map(),specs=new Map(),adapters=new Map();
  freeze(packet);
  world.adventurePrepared=Object.create(null);world.clericSet=new Set();
  for(const member of members){
    const {id,pick}=member,sel=Object.hasOwn(packet.selections,pick)&&packet.selections[pick];
    check(sel && typeof id==='string' && id && !member.grants,'missing selection/id or foreign grant input');
    const a=sel.transactionAccess??sel.access,grants=[],sourceInventory=[];
    const missing=(reason,resource,sourceRef,extra={})=>gaps.add(JSON.stringify({actorId:id,profileRef:sel.sourceId,reason,resource,sourceRef,...extra}));
    const inventoryRow=(sourceRef,resource,handler,extra={})=>sourceInventory.push({sourceRef,resource,handler,...extra});
    for(const row of a.gaps)missing(row.reason,row.resource??null,row.spellRef??row.classRef??a.subjectRef,row);
    for(const row of sel.bindingGaps)missing(row.reason,row.resource,row.sourceRef,{canonicalGrantId:row.grant});
    inventoryRow(a.subjectRef,sel.identity,null);
    for(const f of sel.classFeatures){
      const acquisition=sel.martial?.acquisitions[f.sourceId];
      const rule=sel.martial?.resources.find(r=>r.featureRef.sourceId===f.sourceId);
      const handler=rule?.use.kind==='self-heal'&&currentTurn?'native-martial-self-heal':null;
      inventoryRow(f,f.name,handler,acquisition?{acquisition,...(rule&&{resourceRule:rule})}:{});
      if(!handler)missing(rule?.use.kind==='self-heal'?'missing martial own-turn authority':rule?'unresolved martial effect or timing':'no complete task feature handler',f.name,f);
    }
    for(const {ref,level,parentRef} of sel.subclass?.features??[]){
      const handler=sel.subclass.casting.featureRef?.sourceId===ref.sourceId || Object.values(sel.rules).some(r=>r.ruleRef.sourceId===ref.sourceId)
        ?'native-casting-transaction':null;
      inventoryRow(ref,ref.name,handler,{acquisition:{kind:'subclass-feature',level,parentRef}});
      if(!handler)missing('unimplemented subclass feature acquisition or effect',ref.name,ref);
    }
    if(sel.martial)missing('optional short-rest Hit Dice spending and unbound effect lifetimes are not implemented',null,sel.martial.ruleRefs['Short Rest']);
    if(sel.tome)inventoryRow(sel.tome.featureRef,'Pact of the Tome','source-tome-lifetime',
      {acquisition:sel.tome.invocations,selection:sel.tome.selection,historicalBookIntent:sel.tome.historicalBookIntent});
    for(const feature of sel.tome?.invocations.known??[])if(feature.name!=='Pact of the Tome'){
      inventoryRow(feature.sourceRef,feature.name,null,{acquisition:feature});
      missing('recorded invocation choice; effect not implemented by the Tome transaction binding',feature.name,feature.sourceRef);
    }
    for(const g of [...a.planner.grants,...sel.direct,...(sel.tome?.grants??[]),...(sel.wizardScribing?.grants??[]),...(sel.wizardHigh?.grants??[])]){
      const gid=key(id,sel.sourceId,g.id),spec=sel.rules[g.id],payable=spec?.families.length;
      grants.push({...g,id:gid});
      if(spec){
        specs.set(gid,spec);
        if(a.planner.profile.cls==='Cleric' && spec.basis==='class-list')world.clericSet.add(g.resource);
      }
      if(payable){
        const k=key(g.resource,g.route);
        if(!adapters.has(k))adapters.set(k,{id:k,resource:g.resource,routes:[g.route],sourceRef:spec.printRef,effectTags:[],
          limits:{scope:'casting-transaction-only'},testRefs:sel.subclass?subclassTests:testRefs,status:'partial'});
        missing('missing task effect/target handler',g.resource,spec.printRef,{grantId:gid});
        const d=index.describe(spec.printRef,'slot');
        if(!d || world.spells[g.resource]?.level!==d.rules.level || world.spells[g.resource]?.permissionBooks)
          missing('missing reviewed spell descriptor or native definition/permission (conditional casting times require a real trigger)',g.resource,spec.printRef,{grantId:gid});
        else if(d.rules.baseTime.unit==='reaction')missing('reaction/duplication selector or real trigger and turn authority required',g.resource,spec.printRef,{grantId:gid});
      }
      inventoryRow(g.sourceRef,g.resource,payable?'native-casting-transaction':null,{canonicalGrantId:g.id,grantId:gid,
        basis:a.grantBasis[g.id]??spec?.basis,families:spec?.families??[],ruleRef:spec?.ruleRef??null,
        printRef:spec?.printRef??a.prints[g.resource]?.sourceRef??null,
        ...(sel.subclassGrantEvidence?.[g.id]&&{evidence:sel.subclassGrantEvidence[g.id]})});
    }
    // These profile lanes can represent additional routes even for a spell
    // which already has a working prepared transaction. They are not grants.
    for(const field of ['gear','free','mastery','ritual']){
      const value=sel.profile[field]??[];
      for(const n of Array.isArray(value)?value:Object.keys(value)){
        if(field==='mastery' && grants.some(g=>g.resource===n && specs.get(g.id)?.basis==='spell-mastery'))continue;
        if(field==='free' && grants.some(g=>g.resource===n && specs.get(g.id)?.basis==='signature-spells'))continue;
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
  const rmiEvidence=[...rows.values()].find(r=>r.sel.rmi)?.sel.rmi??null,rmiWorlds=new Map();
  let rests,resolver;
  const cooldowns=new RestCooldowns({acceptLongRest:e=>rests.consume(e,'recovery-observers')===e});
  const actors=[];
  for(const [id,r] of rows){
    const {member:m,sel,grants,sourceInventory}=r,a=sel.transactionAccess??sel.access;
    const raw=structuredClone(sel.profile);
    const [p]=prepareProfiles([{...raw,adventureActorId:id}],world);
    const scribingAuthority=sel.wizardScribing?createWizardScribingAuthority(sel):null;
    const highAuthority=sel.wizardHigh?createWizardHighAuthority(sel):null;
    const args={catalog,actorId:id,...a.planner,grants,bookAcquisition:scribingAuthority,wizardHighAuthority:highAuthority};
    const planner=sel.martial?null:bindCantripLane(createPreparationPlanner(args),sel.subclass?{...sel,access:a}:sel,p);
    const s=planner?planner.access:normalizeAccess(args),{cls,level}=s;
    check(p.cls===cls && p.level===level && (sel.subclass?p.short===sel.profile.short:!p.short) && !p.publication && !p.named,'unreviewed actor');
    const casting=sel.subclass?.casting;
    if(casting?.ability){
      const i=['str','dex','con','int','wis','cha'].indexOf(casting.ability);
      check(i>=0 && Number.isSafeInteger(p.stat[i]) && p.prime===p.stat[i],'profile differs from verified casting ability');
    }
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
    bindCastingActor(m.inventory,actor);
    const baseAccess=()=>planner?planner.access:s;
    const tome=bindPactTome({sel,actor,inventory:m.inventory,baseAccess,grants,specs,catalog,clock,gaps,
      consumeWindow(event){
        check(event&&event===r.tomeWindow&&event.actorId===id&&event.at===clock()&&event.completed===true&&
          ['short-rest','long-rest'].includes(event.kind)&&event.origin==='physical-period'&&!rests.state(id).active,
          'not at this actor\'s actually completed Tome rest window');
        rests.consume(event,'pact-tome');r.tomeWindow=null;
      }});
    const access=()=>tome?tome.access:baseAccess();
    const binding=sel.martial?bindMartialResources({actor,sel,index,catalog,inventory:m.inventory,dice,rests:()=>rests,currentTurn}):null;
    const baseIO=binding?.io??nativePayments({actor,access,catalog,index,inventory:m.inventory,dice,cooldowns,profileRef:sel.sourceId,gaps,
      toolComponents:cls==='Artificer'?artificerComponents(sel,m.inventory,id):null,qualified:g=>specs.get(g.id),pactBook:tome});
    const rmi=bindRmi({sel,actor,inventory:m.inventory,baseIO,evidence:rmiEvidence,clock,dice,catalog,gaps,
      restState:()=>rests.state(id),consumeCreation(event){
        check(event&&event===r.rmiWindow&&event.actorId===id&&event.at===clock()&&event.kind==='long-rest'&&
          event.completed===true&&!rests.state(id).active,'not this actor\'s actual current RMI Long Rest finish');
        rests.consume(event,'rmi-creation');r.rmiWindow=null;
      }});
    const cunning=bindWarlockCunning({sel,actor,baseIO:rmi?.io??baseIO,history:m.cunningHistory,clock,
      restState:()=>rests.state(id),consumeRecovery:e=>rests.consume(e,'magical-cunning-recovery'),gaps});
    const io=cunning?.io??rmi?.io??baseIO;r.cunning=cunning;
    if(rmi)rmiWorlds.set(rmi.world.key,rmi.world);r.rmiBinding=rmi;
    const publicIO=Object.freeze({snapshot:io.snapshot,enumerate:io.enumerate,commit:io.commit,plan:io.plan});
    bindCastingIO(m.inventory,actor,publicIO);
    tome?.setCommit(io.bindCommitted);
    check(!m.scribing||scribingAuthority,'scribing requires a source-qualified base Wizard');
    const scribing=m.scribing?scribingAuthority.bind({actor,inventory:m.inventory,configuration:m.scribing,
      planner,clock,dice,catalog,restState:()=>rests.state(id),closeWindows:()=>closeWindows(id),gaps}):null;
    scribing?.setCommit(io.bindCommitted);r.scribing=scribing;
    const high=highAuthority?.bind({actor,planner,inventory:m.inventory,catalog,clock,
      consumeMasteryWindow(event){
        check(event===r.masteryWindow&&event?.at===clock(),'not this actor\'s current Mastery Long Rest window');
        rests.consume(event,'spell-mastery');r.masteryWindow=null;
      },consumeRecovery:event=>rests.consume(event,'wizard-signature-recovery')});
    high?.setCommit(io.bindCommitted);r.high=high;
    r.actor=actor;r.io=io;r.window=null;r.cantripWindow=null;r.tomeWindow=null;r.masteryWindow=null;r.rmiWindow=null;
    const prepare=(event,ordinaryPrepared)=>{
      check(planner,'no spell preparation for this selection');
      return prepareAtRest({r,planner,specs,clock,rests,event,ordinaryPrepared});
    };
    const replaceCantrip=(event,dropped,chosen)=>{
      check(sel.cantripReplacement && event && event===r.cantripWindow && event.actorId===id && event.kind==='long-rest' &&
        rests.now()===event.at,'not at this actor\'s class cantrip replacement window');
      return planner.replaceCantrip(event,dropped,chosen,()=>rests.consume(event,'class-cantrip'));
    };
    actors.push(Object.freeze({id,identity:sel.identity,actor,io:publicIO,
      access,sourceInventory,selection:sel.sourceId,occupancy:a.occupancy,prepare,replaceCantrip,lastLongRestFinished:m.lastLongRestFinished,
      ...(sel.tome&&{tome:tome?Object.freeze({conjure:tome.conjure,view:tome.view}):null,tomeEvidence:sel.tome}),
      ...(scribing&&{scribing:Object.freeze({adapters:scribing.adapters,view:scribing.view})}),
      ...(high&&{wizardHigh:Object.freeze({replaceMastery:high.replaceMastery,view:high.view})}),
      ...(rmi&&{rmi:rmi.public}),
      ...(cunning&&{magicalCunning:cunning.public}),
      ...(binding&&{martial:binding.martial,familyWeight:sel.familyWeight}),
      ...(sel.subclass&&{baseClass:cls,subclass:sel.subclass,familyWeight:sel.familyWeight})}));
  }
  // Even a scheduler applying an interrupted-long-rest receipt takes this
  // same path. Observers see the actual event identity, not a history copy.
  function closeWindows(id){const r=rows.get(id);r.window=null;r.cantripWindow=null;r.tomeWindow=null;r.masteryWindow=null;r.rmiWindow=null;r.finished=null;}
  function requireRestBoundary(id){const r=rows.get(id);check(!r?.sel.martial || !currentTurn?.(r.actor),'cannot rest on an active martial turn');
    check(!r?.scribing?.busy(),'dedicated copy work/rest overlap or unresolved interrupted costs need another source binding');
    check(!r?.cunning?.busy(),'execution gap: rite/rest activity overlap needs another source binding');}
  class PartyRests extends RestAuthority{
    begin(id,...args){requireRestBoundary(id);const result=super.begin(id,...args);closeWindows(id);return result;}
    resume(id,...args){requireRestBoundary(id);const result=super.resume(id,...args);closeWindows(id);return result;}
    abandon(id){super.abandon(id);closeWindows(id);}
    finish(id){const result=super.finish(id);rows.get(id).finished=result.recovery;return result;}
    apply(handle){const result=super.apply(handle);if(result.status!=='applied')return result;
      const e=result.event,r=rows.get(e.actorId);
      if(e.kind==='long-rest'){
        if(r.sel.martial)this.consume(e,'recovery-observers');else r.io.afterRecovery(e);
        check(resolver.acceptRecovery(e)?.status==='accepted','information recovery was not accepted');
      }else this.consume(e,'recovery-observers');
      r.high?.afterRecovery(e);
      r.cunning?.afterRecovery(e);
      // A same-tick new period between finish and apply closes the old window too.
      r.cantripWindow=e.kind==='long-rest' && r.finished===handle?e:null;
      r.tomeWindow=r.sel.tome&&e.origin==='physical-period'&&r.finished===handle?e:null;
      r.masteryWindow=r.high&&e.kind==='long-rest'&&e.origin==='physical-period'&&r.finished===handle?e:null;
      r.rmiWindow=r.sel.rmi&&e.kind==='long-rest'&&r.finished===handle?e:null;
      if(r.rmiWindow)r.rmiBinding.captureLongRest(e);
      r.window=r.sel.martial?null:e;return result;
    }
  }
  rests=new PartyRests({clock,actors,consumers:['preparation','class-cantrip','pact-tome','spell-mastery','wizard-signature-recovery','rmi-creation','magical-cunning-recovery','recovery-observers','information'],health:id=>{const a=rows.get(id).actor;return {hp:a.hp,dead:a.dead};},
    revision:id=>rows.get(id).io.snapshot().version,recover:req=>rows.get(req.actorId).io.recover(req)});
  const informationState=createInformationState({verifyLongRest:e=>e?.kind==='long-rest' && rests.consume(e,'information')===e});
  resolver=bindInformation(informationState);check(typeof resolver?.acceptRecovery==='function','need actual information recovery observer');
  const sourceSnapshot=digest([E.address,actors.map(a=>[a.id,a.selection])]);
  return Object.freeze({edition:E.address,sourceSnapshot,actors:Object.freeze(actors),clock,rests,cooldowns,informationState,information:resolver,catalog,gaps,
    rmiWorlds:Object.freeze([...rmiWorlds.values()]),
    attestSources:()=>({complete:false,rankEligible:false,sourceSnapshot,reason:'represented base and reviewed subclass selections; limited casting or martial resource transactions, not task effect or acquisition coverage'})});
}
