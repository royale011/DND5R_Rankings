// Authority-owned acquisition of a real scroll into one personal Wizard book.
// Declarations contain only item IDs. No declared spell, roll, price, rest,
// grant, book contents or success flag is accepted as evidence.
import {check} from './live_actor.mjs';
import {bindWizardBookCustody} from './casting_inventory.mjs';
const freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};

export function createWizardScribingAuthority(sel){
  const e=sel.wizardScribing,proofs=new WeakMap();
  let bound=false;
  return Object.freeze({
    inspect:proof=>proofs.get(proof),
    consume(proof){check(proofs.has(proof),'foreign or reused book acquisition');proofs.delete(proof);},
    bind({actor,inventory,configuration,planner,clock,dice,catalog,restState,closeWindows,gaps}){
      check(!bound&&e&&e.rules.exhaustion?.ref&&actor.p.cls==='Wizard'&&e.sourceId===sel.sourceId,'no current source-bound Wizard acquisition lane');
      check(configuration&&Object.keys(configuration).sort().join(',')==='bookId,sourceRef,workZone'&&
        [configuration.bookId,configuration.sourceRef,configuration.workZone].every(x=>typeof x==='string'&&x),
        'explicit own book and dedicated study fixture required');
      bound=true;
      const id=actor.p.adventureActorId,options=new Map(e.options.map(x=>[x.uid,x]));
      for(const r of Object.values(e.rules))catalog.verifySource(r.ref);
      for(const r of Object.values(e.scrolls))catalog.verifySource(r.ref);
      const contents=new Set(e.initialBook),history=[];
      const sameSource=(a,b)=>['path','pointer','sha256'].every(k=>a?.[k]===b?.[k]);
      const extraFocusSources=[e.rules.masteryFocus.ref,e.rules.signatureFocus.ref]
        .filter(ref=>sel.classFeatures.some(owned=>sameSource(owned,ref)));
      const focusSources=[e.rules.spellcasting.ref,e.rules.ritual.ref,...extraFocusSources];
      const custody=bindWizardBookCustody({inventory,actor,bookId:configuration.bookId,contains:n=>contents.has(n),
        allowsFocus(spell,grant){
          // The IO passes its actual current grant, not a copied declaration.
          // Extra feat/other-class origins need their own source interpretation.
          return !!grant&&grant.resource===spell&&grant.acquisition==='acquired'&&planner.access.grants.includes(grant)&&
            focusSources.some(ref=>sameSource(grant.sourceRef,ref));
        }});
      let work=null,blocked=null,commit=null;
      const same=(a,b)=>a&&b&&JSON.stringify([...a].sort())===JSON.stringify([...b].sort());
      const qualifies=()=>{
        const canonical=actor.w.adventurePrepared?.[id],state=planner.access;
        return actor.p.cls==='Wizard'&&!actor.p.short&&!actor.p.named&&!actor.p.publication&&actor.p.level===e.level&&
          same(actor.prepared,state.prepared)&&same(actor.arcanum,state.arcanum)&&
          same(actor.prepared,canonical?.prepared)&&same(actor.arcanum,canonical?.arcanum);
      };
      const addGap=reason=>gaps.add(JSON.stringify({actorId:id,profileRef:sel.sourceId,sourceRef:e.rules.spellcasting.ref,
        resource:'Spell Scroll copying',reason}));
      const own=()=>custody.inspect();
      function checkContext(){
        const level=actor.exhaust;
        return Number.isSafeInteger(level)&&level>=0&&level<=5?
          {bound:true,exhaustion:level,penalty:2*level,sourceRef:e.rules.exhaustion.ref}:
          {bound:false,exhaustion:null,reason:'Unbound actual Exhaustion state for copying: expected native integer levels 0–5; missing, invalid or lethal/inconsistent state cannot use an ordinary check'};
      }
      function candidate(scrollId,goldId,zone){
        if(work||blocked||!qualifies()||!checkContext().bound||zone!==configuration.workZone||restState().active||restState().paused)return null;
        const s=own().scrolls.find(s=>s.id===scrollId),option=s&&options.get(s.spellUid);
        if(!option||option.level!==s.scrollLevel||contents.has(option.resource)||!option.grantIds.length)return null;
        const rule=e.scrolls[option.level];
        if(s.uid!==rule.uid||!custody.canStart(scrollId,goldId,rule.gold))return null;
        return {option,rule};
      }
      function attempts(o){
        if(o.actorId!==id)return [];
        const items=own();
        return items.scrolls.flatMap(s=>items.gold.flatMap(g=>candidate(s.id,g.id,items.zone)?
          [{scrollId:s.id,goldId:g.id}]:[]));
      }
      // Session's actual location, not a claimed briefing cell, is verified by
      // the inventory's same-clock custody service before the work is reserved.
      function entry(ctx){
        const current=work;
        check(current&&current.actionId===ctx.actionId&&ctx.actorId===id,'foreign copy action');
        return current;
      }
      function stop(w,reason){
        custody.unresolved(w.handle,reason);blocked=reason;work=null;
        history.push(freeze({actionId:w.actionId,at:clock(),status:'execution-gap',reason,
          scrollId:w.scrollId,bookId:configuration.bookId,goldReserved:w.rule.gold,spentGold:null,progress:null}));
        addGap(reason);
        throw new Error('execution gap: '+reason);
      }
      const adapter={id:'wizard:copy-scroll:'+id,edition:e.edition,sourceRef:e.rules.spellcasting.ref.sourceId,
        testRefs:['tests/adventure_wizard_scribing.mjs'],propose:attempts,
        precheck(o,d){
          check(Object.keys(d).sort().join(',')==='adapterId,goldId,scrollId'&&o.actorId===id,'only actual source item IDs are declarable');
          const context=checkContext();check(context.bound,'execution gap: '+context.reason);
          const zone=own().zone;
          const c=candidate(d.scrollId,d.goldId,zone);
          check(c,'no current ordinary Wizard scroll/book/gold or dedicated work window');
          return {channel:'exclusive',duration:c.rule.hours*3600,payment:null,onInterrupt:true};
        },
        begin(ctx){return {ok:true,apply:true};},
        resolve(ctx){
          const w=entry(ctx);
          if(!qualifies()||!custody.continuous(w.handle)||restState().active||restState().paused||
            ctx.now!==w.started+w.rule.hours*3600)return {ok:true,apply:true,payload:{gap:'copy source, book, class eligibility or dedicated work changed; partial cost/progress unresolved'}};
          const context=checkContext();
          if(!context.bound)return {ok:true,apply:true,payload:{gap:context.reason}};
          const modifier=actor.p.mod.Arcana,floor=actor.p.floor.Arcana;
          check(Number.isFinite(modifier)&&Number.isInteger(floor)&&floor>=1&&floor<=20,'actual INT(Arcana) check is unbound');
          const advantage=actor.p.adv.Arcana===true,faces=[dice.die(20),...(advantage?[dice.die(20)]:[])];
          const baseTotal=Math.max(floor,...faces)+modifier;
          const roll={faces,floor,modifier,advantage,baseTotal,exhaustion:context.exhaustion,
            exhaustionPenalty:context.penalty,exhaustionSource:context.sourceRef,total:baseTotal-context.penalty,dc:w.rule.dc,
            checkSource:e.rules.check.ref,actorSource:sel.sourceId};
          return {ok:true,apply:true,payload:{roll,success:roll.total>=w.rule.dc}};
        },
        interrupt(){return {ok:true,apply:true,payload:{gap:'interrupted dedicated copying: partial progress and material cost are not source-bound; reservation remains unresolved'}};},
        apply(ctx,decision){
          if(ctx.phase==='begin'){
            const context=checkContext();check(context.bound,'execution gap: '+context.reason);
            const c=candidate(ctx.attempt.scrollId,ctx.attempt.goldId,own().zone);
            check(c,'copy source changed before reservation');
            const handle=custody.reserve(ctx.attempt.scrollId,ctx.attempt.goldId,c.rule.gold,ctx.actionId);
            work={...c,handle,actionId:ctx.actionId,scrollId:ctx.attempt.scrollId,started:ctx.now};closeWindows();
            history.push(freeze({actionId:ctx.actionId,at:ctx.now,status:'started',scrollId:ctx.attempt.scrollId,
              bookId:configuration.bookId,uid:c.option.uid,goldReserved:c.rule.gold,seconds:c.rule.hours*3600,
              workZone:configuration.workZone,workSourceRef:configuration.sourceRef}));
            return;
          }
          const w=entry(ctx);
          if(decision.payload.gap)stop(w,decision.payload.gap);
          check(ctx.phase==='resolve'&&commit&&qualifies(),'unbound copy completion');
          const {roll,success}=decision.payload;
          custody.complete(w.handle,()=>{
            if(success){
              const proof=Object.freeze({});
              proofs.set(proof,{actorId:id,resource:w.option.resource,
                grantIds:w.option.grantIds.map(g=>JSON.stringify([id,sel.sourceId,g]))});
              commit(planner.acquireBook(proof));
              contents.add(w.option.resource);
            }
          });
          history.push(freeze({actionId:ctx.actionId,at:ctx.now,status:success?'copied':'check-failed',
            scrollId:w.scrollId,bookId:configuration.bookId,uid:w.option.uid,roll,goldSpent:w.rule.gold,
            scrollDestroyed:true,ordinaryPreparationChanged:false}));
          work=null;
        }
      };
      return Object.freeze({
        setCommit(fn){check(commit===null&&typeof fn==='function','duplicate scribing IO binding');commit=fn;},
        busy:()=>!!work||!!blocked,adapters:()=>[adapter],
        view:()=>freeze({bookId:configuration.bookId,initialBookSource:sel.sourceId,workZone:configuration.workZone,
          workSourceRef:configuration.sourceRef,contents:[...contents].sort(),history:structuredClone(history),
          checkContext:checkContext(),
          active:work?{actionId:work.actionId,started:work.started,uid:work.option.uid}:null,executionGap:blocked,
          unsupportedScrolls:own().scrolls.filter(s=>!s.spellUid.endsWith('|XPHB')).map(s=>({itemId:s.id,uid:s.spellUid,
            reason:'Target printing is outside the current XPHB native payment slice; not a claim of rules illegality.'})),
          rankEligible:false,scope:'Actual single owned book/ordinary XDMG scroll containing an XPHB spell/GP and dedicated work. Check uses the current native Arcana profile and actual native Exhaustion at completion. No scene-condition provider is connected: Poisoned and other transient check modifiers need an explicit future binding, not an invented Actor flag or a general-effect claim. Initial items are declared fixtures, not module acquisition or shopping. Other printings, interrupted cost/progress, work/rest overlap, foreign-book Identify and spell effects remain unbound.'})
      });
    }
  });
}
