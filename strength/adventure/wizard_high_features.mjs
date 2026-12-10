// Source-owned Mastery positions and Signature rest recovery. This module
// never selects a build from a briefing, changes book contents, or grants a
// spell effect. Casting continues through the same native Actor/IO.
import {check} from './live_actor.mjs';
const freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};
const same=(a,b)=>JSON.stringify([...a].sort())===JSON.stringify([...b].sort());

export function createWizardHighAuthority(sel){
  const evidence=sel.wizardHigh,proofs=new WeakMap();let bound=false;
  return Object.freeze({
    inspect:proof=>proofs.get(proof),
    consume(proof){check(proofs.has(proof),'foreign or reused Mastery proof');proofs.delete(proof);},
    bind({actor,planner,inventory,catalog,clock,consumeMasteryWindow,consumeRecovery}){
      check(!bound&&evidence&&evidence.sourceId===sel.sourceId&&actor.p.cls==='Wizard'&&actor.p.level===evidence.level,
        'no authenticated high Wizard branch');bound=true;
      for(const r of Object.values(evidence.rules))catalog.verifySource(r.ref);
      const id=actor.p.adventureActorId,options=new Map(evidence.options.map(x=>[x.uid,x]));
      const actualIds=ids=>ids.map(g=>JSON.stringify([id,sel.sourceId,g]));
      let selected=[...evidence.initialMastery],commit=null;
      const signatures=evidence.signature.map(x=>x.resource),history=[];
      const independent=new Set(evidence.independentAlways),otherFree=evidence.nativeFreeOther;
      const consistent=()=>actor.p.cls==='Wizard'&&!actor.p.short&&!actor.p.named&&!actor.p.publication&&actor.p.level===evidence.level&&
        same(actor.p.mastery,selected.map(uid=>options.get(uid).resource))&&same(actor.p.free,[...otherFree,...signatures])&&
        same(actor.prepared,planner.access.prepared)&&same(actor.prepared,actor.w.adventurePrepared?.[id]?.prepared??[]);
      check(selected.length===2&&selected.every(uid=>options.has(uid))&&consistent(),'high native positions differ from source selections');
      const spellcasting=evidence.rules.spellcasting.ref;
      const owned=option=>planner.access.longBook.includes(option.resource)&&planner.access.grants.some(g=>
        g.resource===option.resource&&g.route==='prepared'&&g.acquisition==='acquired'&&
        ['path','pointer','sha256'].every(k=>g.sourceRef[k]===spellcasting[k]));
      const readable=option=>inventory.readableBook?.(id,{resource:option.resource,route:'mastery-study'})===true;
      function replaceMastery(event,dropped,chosen){
        const old=options.get(dropped),next=options.get(chosen);
        check(commit&&consistent(),'current native high-feature or preparation authority differs');
        check(event?.actorId===id&&event.kind==='long-rest'&&event.origin==='physical-period'&&event.completed===true&&event.at===clock(),
          'Mastery needs this actor\'s actual current completed Long Rest');
        check(actor.hp>0&&!actor.dead,'no living reader for Mastery study');
        check(!actor.incapacitated&&!actor.special?.incapacitated,
          'execution gap: study while incapacitated needs an awareness/readability authority, not a blanket action prohibition');
        check(old&&next&&selected.includes(dropped)&&!selected.includes(chosen)&&old.level===next.level,
          'replace one selected Mastery with a different eligible same-level Action spell');
        check(owned(next)&&readable(next),'Mastery requires a current acquired grant and the actual readable personal book');
        const state=planner.access,oldIds=actualIds(old.grantIds),newIds=actualIds(next.grantIds);
        check(oldIds.every(gid=>state.grants.some(g=>g.id===gid&&g.acquisition==='acquired'))&&
          newIds.every(gid=>state.grants.some(g=>g.id===gid&&g.acquisition==='eligible')),'source Mastery grant positions changed');
        const updated=selected.map(uid=>uid===dropped?chosen:uid),proof=Object.freeze({});
        proofs.set(proof,{actorId:id,oldGrantIds:oldIds,newGrantIds:newIds,oldResource:old.resource,newResource:next.resource,
          sourceRef:evidence.rules.mastery.ref,countRuleRef:evidence.rules.alwaysPrepared.ref,keepOldAlways:independent.has(old.resource)});
        consumeMasteryWindow(event); // real identity and one use, before any state write
        const access=planner.replaceWizardMastery(proof);
        selected=updated;actor.p.mastery=new Set(selected.map(uid=>options.get(uid).resource));
        commit(access);
        const record=freeze({eventId:event.id,actorId:id,at:clock(),kind:'mastery-replaced',dropped,chosen,
          sourceRef:evidence.rules.mastery.ref,ordinaryVacancies:access.preparationVacancies});history.push(record);return record;
      }
      function afterRecovery(event){
        if(!signatures.length)return;
        check(consistent()&&event?.actorId===id&&event.completed===true&&event.at===clock()&&
          ['short-rest','long-rest'].includes(event.kind)&&event.recoveryEvidence?.method==='Actor.rest',
          'Signature recovery needs a real native rest completion');
        consumeRecovery(event);
        const cleared=signatures.filter(name=>actor.used.has(name));
        for(const name of cleared)actor.used.delete(name);
        history.push(freeze({eventId:event.id,actorId:id,at:clock(),kind:'signature-rest-recovery',restKind:event.kind,
          cleared,available:[...signatures],nativeLongRestAlreadyReset:event.kind==='long-rest',sourceRef:evidence.rules.signature.ref}));
      }
      return Object.freeze({
        setCommit(fn){check(commit===null&&typeof fn==='function','duplicate high-feature IO binding');commit=fn;},
        replaceMastery,afterRecovery,
        view:()=>freeze({mastery:[...selected],signature:evidence.signature.map(s=>({uid:s.uid,remaining:actor.used.has(s.resource)?0:1})),
          masteryCandidates:[...options.values()].filter(o=>owned(o)).map(o=>({uid:o.uid,level:o.level,currentlySelected:selected.includes(o.uid),
            readable:readable(o),castingBound:o.castingBound})),requiresCompletedLongRest:true,
          history:structuredClone(history),rankEligible:false,scope:evidence.scope})
      });
    }
  });
}
