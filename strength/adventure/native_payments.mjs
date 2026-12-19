// Transaction authority for the separately materialized, family-selectable Actor.
import {Actor} from './native.mjs';
import {check,digest} from './live_actor.mjs';
import {effectiveCast} from './casting.mjs';

const sorted=s=>[...s].sort();
const equal=(s,t)=>digest(sorted(s))===digest(sorted(t));
const ordinary=(s,n)=>[s.ordinaryPrepared,s.alwaysPrepared,s.fixedPrepared].some(xs=>xs.includes(n));
const special=new Set(['intervention','wish','wishArcanum','grand']);
const diResource='Divine Intervention';
const preparedSource=cls=>cls==='Warlock'?'Pact Magic':'Spellcasting';
const same=(a,b)=>a&&b&&['path','pointer','sha256','sourceId'].every(k=>a[k]===b[k]);

/** qualified, when supplied by the party producer, is a closed lookup of
 * compiled actor-grant bindings. A miss is final: never fall back to a name
 * or to the standalone entry's explicit-feature-grant convention. */
export function nativePayments({actor:a, access, catalog, index, inventory, dice, cooldowns, profileRef, gaps, qualified=null,toolComponents=null,pactBook=null}) {
  check(a instanceof Actor && profileRef && typeof inventory?.allows==='function' && typeof inventory.read==='function','missing native IO authority');
  const id=a.p.adventureActorId, nonce=digest([profileRef,id]);
  let epoch=0;
  const gap=(reason,g,native=null)=>{
    gaps.add(JSON.stringify({profileRef,actorId:id,grant:g?.id??null,resource:g?.resource??null,sourceId:g?.sourceRef?.sourceId??profileRef,reason,native}));
    return [];
  };
  const unable=()=>a.dead||a.hp<=0||!!a.incapacitated||!!a.special?.incapacitated;
  const supported=!a.p.short && !a.p.publication && !a.p.named && (['Cleric','Wizard','Warlock','Rogue'].includes(a.p.cls) ||
    qualified && ['Bard','Druid','Sorcerer','Paladin','Ranger','Artificer'].includes(a.p.cls));
  if(!supported)gap('unreviewed source chassis; casting and native reconstruction disabled');
  const compatible=s=>s && s.actorId===id && s.edition===catalog.edition && s.cls===a.p.cls && s.level===a.p.level;
  function bound(){const b=a.w.adventurePrepared?.[id];return b && equal(a.prepared,b.prepared) && equal(a.arcanum,b.arcanum);}
  check(compatible(access()) && bound() && equal(a.prepared,access().prepared) && equal(a.arcanum,access().arcanum),'Actor not constructed from current canonical access');
  function snapshot(){
    const inv=inventory.read();check(inv && (Number.isSafeInteger(inv.revision)||typeof inv.revision==='string'),'missing inventory revision');
    const {revision:inventoryRevision,...visibleInventory}=inv;
    const resources=Object.fromEntries(['surge','wind','rages','channel','focus','wild','inspire','lay','quicken','psi','genius','healPool']
      .filter(k=>Number.isFinite(a[k])).map(k=>[k,a[k]]));
    const state=structuredClone({hp:a.hp,maxHp:a.p.hp,dead:a.dead,incapacitated:unable(),temp:a.temp,hd:a.hd,con:a.con,
      level:a.p.level,mod:a.p.mod,stat:a.p.stat,advantage:a.p.adv,checkFloor:a.p.floor,speed:a.p.speed,resources,
      slots:a.slots,maxSlots:a.p.slots,
      arcanum:sorted(a.arcanum),prepared:sorted(a.prepared),used:sorted(a.used),slotTurn:!!a.slotTurn,spent:a.spent,di:a.di,greater:a.greater,
      diLongRests:cooldowns.remaining(id,diResource),rageOn:a.rageOn,bonus:a.bonus,reaction:a.react,inventory:visibleInventory});
    return {state,inventoryRevision,version:digest([nonce,epoch,access().revision,inventoryRevision,state])};
  }
  const feature=(g,cls,name,level)=>same(g.sourceRef,index.feature(cls,name,level));
  const ready=(s,g)=>g.acquisition==='acquired'||(g.acquisition==='class-list' && s.classListPrepared.includes(g.resource));
  const tomeGrant=g=>qualified?.(g)?.basis==='pact-tome';
  const baseGrant=(s,g)=>g.route==='prepared' && (tomeGrant(g)?pactBook?.permits(g)===true:qualified?qualified(g)?.families.includes('slot'):feature(g,s.cls,preparedSource(s.cls),1));
  const prepared=(s,g)=>baseGrant(s,g) && ready(s,g) && ordinary(s,g.resource) && a.prepared.has(g.resource) && !a.arcanum.has(g.resource);
  function mystic(s,g,rank){
    return s.cls==='Warlock' && !s.formulaBook && rank>=6 && rank<=9 && s.level>=2*rank-1 && g.route==='direct' && g.acquisition==='acquired' &&
      (qualified?qualified(g)?.families.includes('arcanum'):feature(g,'Warlock','Mystic Arcanum',11)||feature(g,'Warlock','Mystic Arcanum',2*rank-1)) &&
      s.arcanum.includes(g.resource) && a.arcanum.has(g.resource) && a.p.arcanum.has(g.resource);
  }
  function endpoints(s,g){
    if(qualified)return qualified(g)?.families??gap('no reviewed payment family for this canonical grant',g);
    if(baseGrant(s,g))return ['slot','ritual'];
    if(g.route==='book-ritual' && s.cls==='Wizard' && feature(g,'Wizard','Ritual Adept',1))return ['ritual'];
    if(g.route==='direct'){
      if(s.cls==='Cleric' && feature(g,'Cleric','Divine Intervention',10))return ['intervention'];
      if(s.cls==='Cleric' && feature(g,'Cleric','Greater Divine Intervention',20))return ['grand'];
      if(same(index.print('Wish'),g.sourceRef))return ['wish','wishArcanum'];
      if(s.cls==='Warlock' && [11,13,15,17].some(l=>feature(g,'Warlock','Mystic Arcanum',l)))return ['arcanum'];
    }
    return gap('no reviewed payment family for this source and access route',g);
  }
  function enumerate(req,snap){
    const claim=req?.claim,s=access();
    if(req?.actorId!=null && req.actorId!==id || snap?.version!==snapshot().version || !compatible(s) || !bound() || !equal(s.prepared,a.prepared) || !equal(s.arcanum,a.arcanum) || !claim)return [];
    const g=s.grants.find(x=>x.id===claim.grantId);
    if(!g)return gap('missing current actor grant: '+String(claim.grantId),{resource:claim.spell});
    if(!supported)return gap('unreviewed source chassis',g);
    if(g.resource!==claim.spell || g.acquisition==='eligible' || unable() || a.rageOn)return [];
    if(tomeGrant(g)&&pactBook?.permits(g)!==true)return [];
    const routes=endpoints(s,g), out=[];
    if(claim.route!=null && !routes.includes(claim.route))return [];
    const print=catalog.find(g.resource,g.route)?.sourceRef, spell=g.resource, def=a.w.spells[spell];
    if(!same(print,index.print(spell)) || qualified && !same(print,qualified(g)?.printRef) || !def || def.permissionBooks)return gap('missing unambiguous reviewed native spell print/permission',g);
    for(const route of routes){
      if(claim.route!=null && route!==claim.route)continue;
      const book=g.route==='book-ritual';
      if(g.route==='prepared' && !prepared(s,g))continue;
      if(book){
        if(!s[g.book]?.includes(spell) || g.acquisition!=='acquired')continue;
        if(typeof inventory.readableBook!=='function'){gap('missing actual spellbook reading authority',g);continue;}
        if(inventory.readableBook(id,g)!==true)continue;
      }
      const d=index.describe(print,route);
      if(!d || d.rules.level!==def.level){gap('missing reviewed casting time/component descriptor or mismatched native level',g);continue;}
      const rank=def.level;
      if(route==='slot' && rank===0){gap('cantrip is not a leveled slot cast',g);continue;}
      if(route==='ritual' && !(def.ritual && d.rules.ritual))continue;
      if(route==='arcanum' && !mystic(s,g,rank))continue;
      let authority=null;
      if(route==='cantrip'){
        const rule=qualified?.(g);
        if(rank!==0 || def.source!=='XPHB' || g.acquisition!=='acquired')continue;
        if(tomeGrant(g)){
          if(g.route!=='prepared'||pactBook?.permits(g)!==true)continue;
        }else if(rule?.basis!=='class-cantrip' || g.route!=='direct' || !a.p.known.has(spell) || !same(rule.ruleRef,index.feature(s.cls,preparedSource(s.cls),1)))continue;
        authority={route,authorized:true,source:rule.ruleRef,requirements:'as-written'};
      }
      if(route==='mastery'){
        if(!qualified || !s.alwaysPrepared.includes(spell) || !s.longBook.includes(spell) || !a.prepared.has(spell))continue;
        authority={route,authorized:true,source:qualified(g).ruleRef,requirements:'as-written'};
      }
      if(route==='free'){
        const rule=qualified?.(g);
        if(s.cls!=='Wizard'||s.level<20||g.route!=='direct'||g.acquisition!=='acquired'||rule?.basis!=='signature-spells'||rank!==3||
          !s.alwaysPrepared.includes(spell)||!s.longBook.includes(spell)||!a.prepared.has(spell)||!a.p.free.has(spell)||
          !same(rule.ruleRef,index.feature('Wizard','Signature Spells',20)))continue;
        authority={route,authorized:true,source:rule.ruleRef,requirements:'as-written'};
      }
      if(special.has(route)){
        if(g.route!=='direct'||g.acquisition!=='acquired')continue;
        const intervention=index.feature('Cleric',diResource,10),greater=index.feature('Cleric','Greater Divine Intervention',20),wish=index.print('Wish');
        if(route==='intervention'||route==='grand'){
          if(cooldowns.remaining(id,diResource)>0 || !a.di)continue;
          if(route==='grand' && (!a.greater || s.level<20))continue;
          if(route==='intervention' && s.level<10)continue;
        }
        const cleric=s.cls==='Cleric' && s.grants.some(x=>x.resource===spell && x.route==='prepared' && x.acquisition==='class-list' &&
          (qualified?qualified(x)?.basis==='class-list':feature(x,'Cleric','Spellcasting',1)));
        if(route==='intervention' && !cleric){gap('missing target-specific Cleric list evidence for DI',g);continue;}
        if(route==='wish' && !s.grants.some(x=>x.resource==='Wish' && prepared(s,x))){gap('no source-qualified prepared Wish payment',g);continue;}
        if(route==='wishArcanum' && !s.grants.some(x=>x.resource==='Wish' && mystic(s,x,9))){gap('no source-qualified selected Wish arcanum payment',g);continue;}
        authority={route,authorized:true,clericLevel:s.level,isClericSpell:cleric,intervention,greater,wish};
        if(route!=='intervention' && rank<=8 && d.rules.baseTime.unit==='reaction'){gap('native selector excludes duplication of reaction spells',g);continue;}
      }
      let cast;
      try {cast=effectiveCast(d,route,authority);} catch(e){gap(e.message,g);continue;}
      if(s.cls==='Artificer'){
        if(typeof toolComponents!=='function' || typeof inventory.artificerFocus!=='function'){gap('missing EFA in-hand focus authority',g);continue;}
        if(!toolComponents(cast))continue;
      }
      if(cast.components.materials.some(m=>m.consumed) && typeof inventory.spend!=='function'){gap('no atomic external consumed-component payment',g);continue;}
      if(inventory.allows(spell,cast.components,g,req)!==true)continue;
      const {base,extraSeconds}=cast.timing, unit={action:6,bonus:6,minute:60,hour:3600}[base.unit];
      if(!unit){gap('no scheduler for effective time: '+base.unit,g);continue;}
      if(base.unit==='bonus'&&!a.bonus)continue;
      const duration=base.number*unit+extraSeconds;
      const channel=cast.timing.requiresCastingConcentration?'exclusive':base.unit==='bonus'?'bonus':'main';
      const mins=route==='slot'?a.slots.map((_,i)=>i+1).filter(i=>i>=rank && a.slots[i-1]>0):[rank];
      for(const min of mins){
        const pay=a.can(spell,min,{adventureFamily:route,adventureReadBook:book,ritual:route==='ritual',material:true});
        if(!pay)continue;
        if(pay[0]!==route){gap('unreviewed native selector precedes requested payment',g,pay[0]);continue;}
        if(pay.length!==2 || pay[1]!==min)continue;
        const cost={grantId:g.id,sourceRef:g.sourceRef,printRef:print,spell,route,rank:min,slotRank:route==='wish'?9:route==='slot'?min:null,
          cast,channel,duration};
        if(qualified)cost.ruleRef=qualified(g).ruleRef;
        if(tomeGrant(g))cost.bookReceipt=pactBook.receipt(g);
        out.push({path:JSON.stringify([g.id,route,min]),cost});
      }
    }
    return out;
  }
  function commit(req,ticket){
    const s=snapshot();if(ticket?.expectedVersion!==s.version)return false;
    const q=enumerate(req,s).find(x=>x.path===ticket.path && digest(x.cost)===digest(ticket.cost));if(!q)return false;
    const c=q.cost, g=access().grants.find(x=>x.id===c.grantId), before=a.slots.slice();
    check(before.every(x=>Number.isSafeInteger(x)&&x>=0),'invalid native balance');
    let called=false,paid=false;
    const charge=()=>{
      check(!called,'external inventory repeated payment');called=true;
      if(!a.pay(c.spell,[c.route,c.rank]))return false;
      paid=true;epoch++;
      check(a.slots.every((x,i)=>x===before[i]-Number(c.slotRank===i+1) && x>=0),'native slot payment mismatch');
      if(c.route==='arcanum'||c.route==='wishArcanum')check(a.used.has(c.route==='arcanum'?c.spell:'Wish'),'arcanum not spent');
      if(c.cast.recoveryRule){
        check(!a.di,'native DI not spent');
        const rule=c.cast.recoveryRule,count=rule.count??dice.sum(rule.dice.number,rule.dice.faces);
        cooldowns.start(id,rule.resource,count,nonce+':'+epoch);
      }
      if(c.channel==='bonus')a.bonus=false;
      return true;
    };
    if(!c.cast.components.materials.some(m=>m.consumed))return charge();
    const ok=inventory.spend({actorId:id,expectedRevision:s.inventoryRevision,spell:c.spell,components:c.cast.components,grant:g,claim:req.claim},charge);
    check(ok===paid,'external inventory/Actor payment disagreement');return paid;
  }
  function bindCommitted(s){
    check(s===access() && compatible(s) && bound(),'foreign/stale preparation commit');
    a.w.adventurePrepared[id]={prepared:[...s.prepared],arcanum:[...s.arcanum]};a.prepared=new Set(s.prepared);a.arcanum=new Set(s.arcanum);epoch++;
  }
  function recover(r){
    if(!supported || r.actorId!==id || r.expectedRevision!==snapshot().version || !bound() || a.dead || !['short','long'].includes(r.kind))return {ok:false};
    if(a.special?.beastCompanion || a.bodies?.length || a.summon || a.cannon){gap('active companion/effect has no reviewed rest lifetime');return {ok:false};}
    a.rest(r.kind==='long',dice);a.slotTurn=false;epoch++;check(bound(),'rest changed bound preparation');
    return {ok:true,evidence:{method:'Actor.rest',kind:r.kind,period:r.period.id,profileRef}};
  }
  function afterRecovery(event){
    if(event.kind==='long-rest'){
      check(event.actorId===id,'foreign actor recovery');
      if(cooldowns.completeLongRest(event) && cooldowns.remaining(id,diResource)>0)a.di=false;
    }
  }
  function plan(_obs,declaration){
    const {grantId,spell,route,rank}=declaration,claim={grantId,spell,route};
    const q=enumerate({claim},snapshot()).find(x=>x.cost.rank===rank);check(q,'no current casting path');
    check(q.cost.channel==='main' && q.cost.duration===6,'requires a different timing adapter');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim:{...claim,rank}}};
  }
  return {snapshot,enumerate:(req,s)=>enumerate(req,s).filter(q=>req.claim.rank==null||req.claim.rank===q.cost.rank),
    commit:(req,t)=>req?.claim && (req.claim.rank==null||req.claim.rank===t?.cost?.rank) && commit(req,t),bindCommitted,recover,afterRecovery,plan};
}
