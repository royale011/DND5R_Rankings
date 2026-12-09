// Authority entry in the addressed edition. Controllers receive session.view(id),
// never this object, scene bindings, inventories, RNGs, or the enrollment ticket.
import {openParty} from './party_source.mjs';
import {Actor,Day,Dice,readyCombat,inDispatch,actorPath,combatPath} from './native-battle.mjs';
import {nativeDayClock} from './battle_clock.mjs';
import {AdventureSession} from './session.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {armorRule,baseACRule,genericChecks} from './operation_rules.mjs';
import {check,digest} from './live_actor.mjs';

const pending=new WeakMap(), bindings=new WeakMap(), days=new WeakMap(), defenses=new WeakMap();
const chassis=new Set(['Wizard','Cleric','Warlock','Rogue']);
const pin=(obj,k,value)=>Object.defineProperty(obj,k,{value,enumerable:true,writable:false,configurable:false});

// Only openPartyBattle can mint this one-use capability; the public Day
// constructor cannot create a Day from an actor array, even genuine Actors.
export function consumeEnrollment(key,world,profiles,lv,day,policy,seed){
  const e=pending.get(key);check(e,'missing or consumed source party enrollment');pending.delete(key);
  check(e.seed===seed && e.world===world && profiles===e.profiles && profiles.length===4 &&
    e.actors.every((a,i)=>a instanceof Actor && a.w===world && a.p===profiles[i] && a.p.level===lv &&
      a.policy===policy && a.day===day && !a.sccDay && !bindings.has(a)),'Day profile/world mismatch or actor reuse');
  return e;
}

// Reuse the exact source IO to qualify native Actor.can candidates and charge
// Actor.pay. Recursion exists only inside that synchronous IO call: its own
// can/pay must reach the native methods. Never authorize via a controller hook.
export function combatPrice(a,spell,price,commit){
  const b=bindings.get(a);
  if(!b || b.inside || !inDispatch(a))return undefined;
  b.inside=true;
  try{
    const [route,rank]=price??[];
    const candidates=(b.grants.get(spell)??[]).filter(g=>g.families.includes(route));
    if(!candidates.length)b.gaps.add(JSON.stringify({actorId:b.member.id,spell,route,reason:'no source-bound native payment family'}));
    for(const g of candidates){
      const req={actorId:b.member.id,claim:{spell,route,rank,grantId:g.grantId}};
      const io=b.member.io, snap=io.snapshot();
      // Empty is a normal veto (custody, balance, preparation, etc.). The IO
      // records its own missing descriptors, selectors and scheduler routes.
      const q=io.enumerate(req,snap).find(x=>x.cost.rank===rank);
      if(!q)continue;
      if(q.cost.duration!==6){
        b.gaps.add(JSON.stringify({actorId:b.member.id,spell,route,duration:q.cost.duration,reason:'native turn cannot run this casting time'}));
        continue;
      }
      if(!commit)return true;
      check(io.commit(req,{...q,expectedVersion:snap.version}),'combat source payment became illegal');
      return true;
    }
    // Ordinary unavailable candidates never reach pay. Fail closed if native
    // dispatch nevertheless tries to apply an effect after a refused price.
    check(!commit,'native effect attempted without a bound payment');return false;
  }finally{b.inside=false;}
}

// blastOrWeapon has a class-based cantrip formula, NOT an acquired spell.
// Check the source V/S assumption on the same inventory and disclose the
// unbound acquisition/effect. This is not a grant, payment or new decision.
export function checkGenericComponents(a){
  const b=bindings.get(a), ref=genericChecks[a.p.cls], inv=b?.inventory.read();
  check(inDispatch(a) && ref && inv?.canSpeak===true && inv.freeHand===true &&
    b.inventory.allows(ref.name,{verbal:true,somatic:true,materials:[]},null,{actorId:b.member.id,sourceRef:ref})===true,
    'generic native cantrip needs certified V/S; no bound cast');
  b.gaps.add(JSON.stringify({actorId:b.member.id,sourceRef:ref,reason:'blastOrWeapon: class-based cantrip effect outside Actor.can/pay and source acquisition'}));
}

// Optional private custody authority. donCount advances on *every* actual
// donning by this actor, including don/doff between two session boundaries;
// it does not advance on other people's armor or ordinary inventory changes.
function donCount(d){
  if(d.inventory.armorHistory===undefined)return null;
  const h=d.inventory.armorHistory(d.id);
  check(h?.actorId===d.id && Number.isSafeInteger(h.donCount) && h.donCount>=0,'invalid actor armor history');
  return h.donCount;
}

// Same derivation for native p.ac reads and authority snapshots. Only base AC:
// the native attack still applies its own legal modifiers. Never mutate the
// selected packet, pay for a snapshot or turn a custody change into a RAW end.
export function wizardDefense(a,inv){
  const d=defenses.get(a);if(!d)return {};
  const dex=a.p.stat[1], e=d.effect;
  let effect='not-cast';
  if(e){
    if(d.clock()>=e.until)effect='expired';
    else if(inv.wearingArmor===true)effect='donned';
    else if(e.donCount!==null){
      const current=donCount(d);check(current!==null && current>=e.donCount,'lost or regressed armor authority');
      effect=current===e.donCount?'active':'donned';
    }else effect=e.inventoryRevision===inv.revision?'active':'unproved-armor-history';
  }
  // Worn armor/shield AC is a different source calculation, not 10+Dex.
  // The ordinary stock-zero scenario carries no shield unless the scene adds one.
  const unarmored=inv.wearingArmor===false && inv.usingShield!==true;
  const active=effect==='active',supported=unarmored && effect!=='unproved-armor-history';
  return {defense:{inputAC:d.inputAC,dex,baseAC:supported?(active?13:10)+dex:null,effect,
    rule:supported?(active?armorRule:baseACRule).sourceId:null,
    gap:supported?null:unarmored?'no actor-specific armor history across custody change':'unarmored/no-shield AC not established'}};
}
function bindDefense(m,inventory,clock){
  const a=m.actor,inputAC=a.p.ac;
  check(Number.isInteger(a.p.stat[1]) && inputAC===13+a.p.stat[1],'not the reviewed 13+Dex Wizard profile');
  defenses.set(a,{id:m.id,inputAC,inventory,clock,effect:null});
  // Only the live prepareProfiles copy is derived. This also covers native
  // readers outside hostileTurn without changing other classes or other stats.
  Object.defineProperty(a.p,'ac',{enumerable:true,configurable:false,get(){
    const {baseAC,gap}=wizardDefense(a,inventory.read()).defense;check(baseAC!==null,gap);return baseAC;
  }});
}

export function certifyParty(day,now){
  const party=days.get(day);check(party && now===party.clock(),'not a synchronized source-enrolled Day');
  for(const a of day.party){
    const b=bindings.get(a);
    check(!party.rests.state(b.member.id).active,'active rest has no concurrent combat binding');
    check(!a.gems.length && !a.bodies.length && !a.summon && !a.storyHaste,'unbound extra body/action timing');
    if(defenses.has(a))void a.p.ac; // refuse unsupported equipment/history before rolling
  }
}

function armorAdapter(party){
  const members=new Map(party.actors.map(m=>[m.id,m]));
  function choice(obs){
    const m=members.get(obs.actorId),s=m.io.snapshot();
    if(!defenses.has(m.actor) || s.state.inventory.wearingArmor!==false)return null;
    for(const g of bindings.get(m.actor).grants.get('Mage Armor')??[]){
      if(g.printRef?.sourceId!==armorRule.sourceId || !g.families.includes('slot'))continue;
      const claim={spell:'Mage Armor',route:'slot',grantId:g.grantId};
      const [q]=m.io.enumerate({claim},s);
      if(q)return {...claim,rank:q.cost.rank};
    }
    return null;
  }
  return {id:'self-mage-armor',sourceRef:armorRule.sourceId,edition:party.edition,testRefs:['tests/adventure_party_battle.mjs'],
    propose:obs=>choice(obs)?[{}]:[],precheck(obs){const c=choice(obs);check(c,'no legal self Mage Armor payment');return members.get(obs.actorId).io.plan(obs,c);},
    begin:()=>({ok:true}),resolve:ctx=>({ok:ctx.paid && ctx.own.state.inventory.wearingArmor===false,apply:true}),
    apply(ctx){const d=defenses.get(members.get(ctx.actorId).actor);
      d.effect={until:ctx.now+8*3600,inventoryRevision:ctx.own.inventoryRevision,donCount:donCount(d)};}
  };
}

const limits=Object.freeze([
  'Generic blastOrWeapon cantrips, weapon/feat effects and monster responses are legacy bounded combat, not a source acquisition/transaction/effect census.',
  'Only Actor.can/pay routes admitted by party IO and six-second timing are bound. Reactions, gear routes and other unavailable transactions are not silently substituted.',
  'Wizard base AC assumes an unarmored, shieldless subject. Armor AC or an unproved Mage Armor history requires another equipment binding.',
  'Encounter entry, range, lines, targeting, effect lifetimes and joint timing beyond the native arena need separately reviewed scene bindings. No complete adventure card or rank evidence.'
]);

/** Start a NEW lifetime. members include their initial session zone. scene is
 * the existing AdventureSession authority configuration; no overrides of the
 * roster, native clock, knowledge projection or source snapshot. operations
 * are the existing source-bound own-turn bindings, never turn callbacks. */
export function openPartyBattle({members,seed,scene,operations=[],information={},...extra}){
  check(!Object.keys(extra).length && Number.isSafeInteger(seed) && seed>=0 && seed<=0xffffffff,'invalid seed or authority override');
  check(Array.isArray(members)&&members.length===4 && members.every(m=>m?.zone && chassis.has(m.pick?.split(':')[0])),'four supported source members required');
  check(scene && !['actors','sourceSnapshot','nativeClock','knowledgeView'].some(k=>Object.hasOwn(scene,k)) && !Object.hasOwn(information.adapters??{},'now'),'competing session or information owner');
  let session;
  const clock=()=>session?.now??0,dice=new Dice(seed);
  const party=openParty({members,dice,clock,createInformationState,bindInformation:state=>createInformationResolver({state,
    opportunities:information.opportunities,adapters:{...information.adapters,now:clock}})});
  const actors=Object.freeze(party.actors.map(m=>m.actor)),world=actors[0].w;
  const profiles=Object.freeze(actors.map(a=>a.p));
  check(new Set(actors).size===4 && new Set(profiles).size===4 && actors.every((a,i)=>a.w===world && a.day===0 && a.window===0 &&
    a.policy==='original' && (a.p.level===5 || a.p.cls==='Rogue'&&a.p.level===1) && a.p.adventureActorId===party.actors[i].id && !a.p.publication && !a.p.short &&
    !a.p.named && chassis.has(a.p.cls)),'unsupported or inconsistent source party');
  for(const [i,m] of party.actors.entries())if(m.identity==='Wizard')bindDefense(m,members[i].inventory,clock);
  const versions=party.actors.map(m=>m.io.snapshot().version);
  const ticket=Object.freeze({});pending.set(ticket,{actors,profiles,world,dice,seed});
  const day=new Day(world,profiles,profiles[0].level,0,'original','ordinary',seed,ticket);
  check(!pending.has(ticket) && day.party===actors && day.r===dice,'Day failed to adopt exact roster/RNG');
  for(const k of ['party','w','r','rd'])pin(day,k,k==='rd'?Object.freeze(day.rd):day[k]);
  for(const k of ['tick','rest','overnight'])pin(day,k,()=>{throw Error('use the session clock and party RestAuthority');});
  for(const [i,m] of party.actors.entries()){
    const a=m.actor;check(a.sccDay===day && a.sccIndex===i,'missing native party link');
    for(const k of ['p','w','sccDay','sccIndex'])pin(a,k,a[k]);
    readyCombat(a.p); // offense candidates, not preparation, slot or AC setup
    const grants=new Map();for(const g of m.sourceInventory)if(g.grantId && g.families.length){
      if(!grants.has(g.resource))grants.set(g.resource,[]);grants.get(g.resource).push(g);
    }
    bindings.set(a,{member:m,gaps:party.gaps,inventory:members[i].inventory,grants,inside:false});
    check(m.io.snapshot().version===versions[i],'Day setup changed source balances, custody or preparation');
  }
  days.set(day,party);
  const enrollment=Object.freeze({sourceSnapshot:party.sourceSnapshot,at:0,seed,versions:Object.freeze(versions),
    dayLinks:'attachBarbs and linkParty',profileSetup:'readyCombat offense candidates; derive base Wizard AC from custody and paid effects',
    skipped:'No briefing/rites/foresight or legacy setup. No starting Mage Armor debit or buff.'});
  const sourceRef=`${party.edition}:${combatPath}#battle`;
  const roster=party.actors.map(m=>({...m,sourceRef:m.selection}));
  const native=nativeDayClock({day,members:roster,edition:party.edition,sourceRef,payRef:`${party.edition}:${actorPath}#Actor.pay`,operations});
  const nativeClock=Object.freeze({...native,resting:id=>!!party.rests.state(id).active,open(spec,...args){
    check(Array.isArray(spec.names)&&spec.names.every(n=>typeof n==='string'&&Object.hasOwn(world.monsters,n)), 'native monster names from enrolled world required');
    return native.open(spec,...args);
  }});
  session=new AdventureSession({...scene,actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),
    nativeClock,adapters:[armorAdapter(party),...(scene.adapters??[])],knowledgeView:id=>party.information.projectDecision(id).facts,
    sourceSnapshot:party.sourceSnapshot});
  // Rest periods are taken through the same party authority on session seconds.
  // No implicit rest/initiative overlap or default interrupted-rest adjudication.
  for(const method of ['begin','resume','apply']){
    const original=party.rests[method].bind(party.rests);
    pin(party.rests,method,(...args)=>{check(!session.nativeActive && (method==='apply'||session.permitsRest(args[0])),'rest overlaps an occupied channel');return original(...args);});
  }
  return Object.freeze({party,day,session,nativeClock,enrollment,coverage:Object.freeze({complete:false,rankEligible:false,limits,
    sourceSnapshot:party.sourceSnapshot,enrollmentDigest:digest(enrollment)})});
}
