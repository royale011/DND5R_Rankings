// Authority broker. The pure selector receives only frozenData packets. Actual
// foes stay in the private identity map and are used only to execute a choice.
import {readFileSync} from 'node:fs';
import {selectDamage,DAMAGE_PRIOR,POWER_WORD_POLICY,frozenData} from './damage_policy.mjs';
import {resolvePowerWordKill} from './damage_power_word.mjs';
const rules=JSON.parse(readFileSync(new URL('./damage-spells.json',import.meta.url)));
const actors=new WeakMap(),tickets=new WeakMap();
const need=(v,m)=>{if(!v)throw Error(m);};
const normalRoutes=new Set(['slot','cantrip','arcanum','free','mastery']);
const remaining=Object.freeze([
  'Control selection, physical/attack-cantrip fallback, Holy Nova, Spirit Guardians and parity/class-specific alternatives remain legacy truth-aware or separately bounded.',
  'Observed Power Word Kill uses the declared urgent-single-target strategy and actual source IO. Current-body effects are bound only for reviewed sources with actual current referee effect/interruption state; unresolved death protection, interruption or reformation is a paid execution gap, never a casting ban or a victory.',
  'Spell-specific conditional damage-type choices in legacy effects are not a general observation-bound effect model.',
  'Owned six-second damage resources outside the locked typed formula set are listed as effect-unbound, not scored as zero. DI/Wish replacement-effect routes remain unbound as before.',
  'Typed damage effects and native fallback formulas remain legacy approximations. Forecasts are not damage measurements or ranking evidence.',
]);
export function bindDamageSelection({party,day,ioCall}){
  const rows=new Map(party.actors.map(m=>[m.id,{m,observation:null,context:null}])),history=[];
  let configured=false,enabled=false,onDeclaration=null,frame=null,serial=0;
  for(const row of rows.values()){need(!actors.has(row.m.actor)&&row.m.actor.sccDay===day,'foreign or reused damage Actor');actors.set(row.m.actor,{row,owner:null});}
  const mode=()=>enabled?'observed-damage-v1':'legacy-truth-aware';
  const facts=id=>party.information.projectDecision(id).facts;
  function ownFallback(a,near){
    // Existing four-class fallback formula, evaluated with the declared
    // probability only. It never receives a monster or a defense placeholder.
    const p=a.p,m=['Wizard','Cleric','Warlock'].includes(p.cls)?Math.max(p.stat[0],p.stat[1]):p.stat[1];
    let n=p.atts*((near?8:6)/2+.5+m)*DAMAGE_PRIOR.attackHitProbability;
    if(p.cls==='Rogue')n+=3.5*Math.ceil(p.level/2)*.70;
    const count=1+[5,11,17].filter(k=>p.level>=k).length;
    if(p.cls==='Wizard')n=Math.max(n,count*4.5*.65);
    if(p.cls==='Cleric')n=Math.max(n,(count*4.5+(p.level>=7?p.prime:0))*.65);
    if(p.cls==='Warlock')n=Math.max(n,count*(5.5+(p.level>=2?p.prime:0))*.65);
    return Math.max(0,n);
  }
  function inputFor(row,context){
    const {m}=row,a=m.actor,p=a.p,snap=m.io.snapshot(), candidates=[],choices=new Map(),unmodeled=[];
    // The initial p.offense cache is not acquisition or preparation authority.
    // Enumerate the complete pinned effect table against CURRENT source IO.
    for(const [spell,rule] of Object.entries(rules.formulas)){
      for(const g of m.sourceInventory.filter(g=>g.resource===spell&&g.grantId))for(const route of g.families??[]){
        if(!normalRoutes.has(route))continue;
        const req={actorId:m.id,claim:{spell,grantId:g.grantId,route}};
        const offers=ioCall(a,io=>io.enumerate(req,snap));
        for(const q of offers){
          if(q.cost.duration!==6||q.cost.channel!=='main')continue;
          const source=rules.spells[q.cost.printRef?.sourceId];
          need(source&&source.rangeFt!==null,'unbound printed damage range: '+spell);
          const rank=q.cost.rank,id=JSON.stringify([g.grantId,route,rank]);if(choices.has(id))continue;
          need(q.cost.printRef?.sourceId===source.ref.sourceId,'damage candidate print differs from actual source IO');
          if(spell==='Power Word Kill'&&source.ref.sourceId!==rules.powerWordKill.spell.sourceId){
            unmodeled.push({spell,grantId:g.grantId,route,rank,sourceRef:source.ref.sourceId,status:'effect-unbound'});continue;
          }
          const dice=rule[1]+(rule[3]??0)*Math.floor((rank-rule[0])/(rule[10]??1));
          candidates.push({id,spell,grantId:g.grantId,route,rank,sourceRef:source.ref.sourceId,rangeFt:source.rangeFt,
            effect:spell==='Power Word Kill'?'power-word-kill':'typed-damage',
            dice,faces:rule[2],flat:rule[4],test:rule[5]==='auto'?'auto':rule[5]==='attack'?'attack':'save',
            saveAbility:['auto','attack'].includes(rule[5])?null:rule[5],damageType:rule[6],half:!!rule[7],cap:rule[8]});
          choices.set(id,{req,q,rule,spell,rank,route,version:snap.version});
        }
      }
    }
    const seen=new Set();
    for(const g of m.sourceInventory){
      const source=rules.spells[g.printRef?.sourceId];
      if(!g.grantId||!source?.dealsDamage||Object.hasOwn(rules.formulas,g.resource)||!a.w.spells[g.resource]||
        source.time?.length!==1||source.time[0].unit!=='action'||source.time[0].number!==1)continue;
      for(const route of g.families??[]){
        if(!normalRoutes.has(route))continue;
        const req={actorId:m.id,claim:{spell:g.resource,grantId:g.grantId,route}};
        for(const q of ioCall(a,io=>io.enumerate(req,snap))){
          const key=JSON.stringify([g.grantId,route,q.cost.rank]);
          if(q.cost.duration!==6||q.cost.channel!=='main'||seen.has(key))continue;seen.add(key);
          unmodeled.push({spell:g.resource,grantId:g.grantId,route,rank:q.cost.rank,sourceRef:source.ref.sourceId,status:'effect-unbound'});
        }
      }
    }
    const input=frozenData({actorId:m.id,at:party.clock(),own:{level:p.level,slots:[...a.slots],prepared:[...a.prepared].sort(),sourceRef:m.selection,spellAttack:p.prime+p.pb,saveDC:p.dc},
      targets:row.observation?.targets??[],facts:facts(m.id),candidates,unmodeled,prior:DAMAGE_PRIOR,powerWordPolicy:POWER_WORD_POLICY,
      urgent:context.urgent,fallback:ownFallback(a,context.near)});
    return {input,choices};
  }
  function observe(row,foes,context){
    need(frame&&frame.boundary.kind==='turn'&&day.party[frame.boundary.index]===row.m.actor&&row.m.actor.special.onTurn===true,'damage choice outside actual own turn');
    need(typeof frame.arena.observeDamage==='function','unbound damage target observation: arena.observeDamage');
    const observed=frame.arena.observeDamage({...frame,day,actor:row.m.actor,actorId:row.m.id,foes,near:context.near,reach:context.reach});
    need(observed&&typeof observed.sourceRef==='string'&&Array.isArray(observed.targets),'invalid source damage observation');
    const refs=new Map(),targets=observed.targets.map(t=>{
      need(t&&typeof t.handle==='string'&&foes.includes(t.target)&&Number.isFinite(t.distanceFt)&&t.distanceFt>=0&&!refs.has(t.handle),
        'observation must bind unique actual target handles and measured distances');
      need(Object.keys(t).every(k=>['target','handle','distanceFt'].includes(k)),'private statistics in target observation');
      refs.set(t.handle,t.target);
      return {handle:t.handle,distanceFt:t.distanceFt,observer:row.m.id,sourceRef:observed.sourceRef,observedAt:frame.now};
    });
    need(targets.length,'no certified visible target for observed damage selection');
    row.observation=frozenData({sourceRef:observed.sourceRef,at:frame.now,targets});row.context={...context};
    return refs;
  }
  function choose(row,foes,context){
    if(!enabled)return undefined;
    const refs=observe(row,foes,context),{input,choices}=inputFor(row,context),forecast=selectDamage(input);
    const selected=forecast.selected&&choices.get(forecast.selected.candidateId);
    const declaration=selected?{actorId:row.m.id,spell:selected.spell,grantId:selected.req.claim.grantId,route:selected.route,
      rank:selected.rank,targetHandles:forecast.selected.targetHandles,channel:'main'}:null;
    const record=frozenData({kind:'damage-proposal',id:`damage-${++serial}`,at:frame.now,actorId:row.m.id,
      boundary:frame.boundary,input,forecast,declaration});history.push(record);
    if(!selected)return null;
    const choice=Object.freeze([selected.spell,selected.rule,Object.freeze([selected.route,selected.rank])]);
    tickets.set(choice,{owner:api,row,selected,refs:declaration.targetHandles.map(h=>refs.get(h)),declaration,record,context,frame,used:false});
    return choice;
  }
  function execute(row,choice,foes){
    const t=tickets.get(choice);if(!t)return null;
    need(t.owner===api&&t.row===row&&!t.used&&frame&&t.frame===frame&&frame.boundary.kind==='turn'&&day.party[frame.boundary.index]===row.m.actor&&row.m.actor.special.onTurn===true,
      'foreign, replayed or off-turn damage declaration');
    t.used=true;
    const declared=frozenData({...t.record,kind:'damage-declaration'});history.push(declared);
    onDeclaration?.(declared); // Actual declaration; unused forecasts never call this hook.
    const paid=ioCall(row.m.actor,io=>io.commit(t.selected.req,{...t.selected.q,expectedVersion:t.selected.version}));
    need(paid===true||paid===false,'invalid actual damage payment result');
    // Target failure is AFTER actual payment. Never reselect a different spell,
    // target, rank or grant to evade immunity, disappearance or a dead target.
    let targets=[];
    if(paid){
      const current=frame.arena.observeDamage({...frame,day,actor:row.m.actor,actorId:row.m.id,foes:t.refs,
        near:t.context.near,reach:t.context.reach});
      need(current&&typeof current.sourceRef==='string'&&Array.isArray(current.targets),'unbound execution target geometry');
      for(const v of current.targets)need(t.refs.includes(v.target)&&typeof v.handle==='string'&&Number.isFinite(v.distanceFt)&&v.distanceFt>=0&&
        Object.keys(v).every(k=>['target','handle','distanceFt'].includes(k)),'invalid execution target geometry');
      const range=rules.spells[t.selected.q.cost.printRef.sourceId].rangeFt;
      targets=t.refs.filter((e,i)=>foes.includes(e)&&e.hp>0&&current.targets.some(v=>v.target===e&&
        v.handle===t.declaration.targetHandles[i]&&v.distanceFt<=range));
    }
    history.push(frozenData({kind:'damage-execution',at:frame.now,declaration:t.declaration,paid,
      cost:{sourceRef:t.selected.q.cost.printRef,cast:t.selected.q.cost.cast,rank:t.selected.rank,route:t.selected.route,duration:6,channel:'main'},
      status:!paid?'payment-denied':targets.length?'paid-for-resolution':'paid-no-valid-target'}));
    t.execution={paid,targets};
    return t.execution;
  }
  function powerWordKill(row,choice,{roll,damage}){
    const t=tickets.get(choice);
    need(t&&t.owner===api&&t.row===row&&t.frame===frame&&t.selected.spell==='Power Word Kill'&&t.execution?.paid&&!t.effectUsed,
      'unpaid, foreign, replayed or off-turn Power Word Kill effect');
    t.effectUsed=true;
    const result=resolvePowerWordKill({rules:rules.powerWordKill,target:t.execution.targets[0],handle:t.declaration.targetHandles[0],
      at:frame.now,arena:frame.arena,roll,damage});
    const rowResult=frozenData({kind:'power-word-kill-effect',at:frame.now,declaration:t.declaration,...result});
    history.push(rowResult);return rowResult;
  }
  const api=Object.freeze({
    configure(config){need(!configured,'damage policy already configured');configured=true;
      need(config===undefined||config===null||config===true||config&&typeof config==='object'&&typeof config.enabled==='boolean'&&Object.keys(config).every(k=>['enabled','onDeclaration'].includes(k)), 'unreviewed damage policy configuration');
      enabled=config===true||config?.enabled===true;onDeclaration=config?.onDeclaration??null;
      need(onDeclaration===null||typeof onDeclaration==='function','invalid declaration observer');},
    checkArena(arena){if(enabled)need(typeof arena?.observeDamage==='function','unbound damage target observation: arena.observeDamage');},
    dispatch(ctx,fn){need(!frame,'nested damage execution scope');frame=ctx;try{return fn();}finally{frame=null;}},
    view(id){const row=rows.get(id);return row?frozenData({mode:mode(),observed:enabled&&row.observation!==null,prior:enabled?DAMAGE_PRIOR:null,
      powerWordPolicy:enabled?POWER_WORD_POLICY:null,observation:enabled?row.observation:null}):null;},
    preview(id){const row=rows.get(id);need(row&&enabled,'observed damage policy is not enabled');
      const {input}=inputFor(row,row.context??{near:false,urgent:false});return frozenData({input,forecast:selectDamage(input)});},
    audit:()=>frozenData(history),count:()=>history.length,since:n=>frozenData(history.slice(n)),
    bounds:()=>[enabled?'Observed default damage selection is enabled; execution requires source-certified arena.observeDamage. Missing binding is a gap, not an isolated result.':'Default chooseSpell and the separate Power Word Kill branch remain legacy-truth-aware: this scene has not opted into their observation binding.',...remaining],
    choose,execute,powerWordKill,enabled:()=>enabled,
  });
  for(const row of rows.values())actors.get(row.m.actor).owner=api;
  return api;
}
export function chooseObservedDamage(a,foes,near,urgent,reach){const b=actors.get(a);need(b,'damage Actor is not enrolled in this source party');return b.owner.choose(b.row,foes,{near:!!near,urgent:!!urgent,reach});}
export function executeObservedDamage(a,choice,foes){const b=actors.get(a);return b?b.owner.execute(b.row,choice,foes):null;}
export function observedDamageEnabled(a){return actors.get(a)?.owner.enabled()===true;}
export function resolveObservedPowerWordKill(a,choice,callbacks){const b=actors.get(a);need(b,'Power Word Kill Actor is not enrolled');return b.owner.powerWordKill(b.row,choice,callbacks);}
