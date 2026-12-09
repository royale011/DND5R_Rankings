// Entry API of the content-addressed edition. All configuration arguments to
// openSelected (especially grants and inventory) are authority inputs.
import {readFileSync} from 'node:fs';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {Actor,prepareProfiles} from './native.mjs';
import {check} from './live_actor.mjs';
import {nativePayments} from './native_payments.mjs';
import {createCapabilityCatalog} from './capabilities.mjs';
import {createPreparationPlanner} from './preparation.mjs';
import {RestAuthority} from './rest.mjs';
import {RestCooldowns} from './casting.mjs';

const root=new URL('../',import.meta.url),read=p=>readFileSync(new URL(p,root));
const sha=b=>createHash('sha256').update(b).digest('hex');
export function loadEdition(){
  const bytes=read('manifest.json'),address=sha(bytes);check(basename(fileURLToPath(root))===address,'wrong edition address');
  for(const [p,h] of Object.entries(JSON.parse(bytes)))check(sha(read(p))===h,'changed edition member: '+p);
  const packet=JSON.parse(read('packet.json'));
  const rows=[...packet.index.spells,...packet.index.features],byId=new Map(rows.map(r=>[r.ref.sourceId,r]));
  const unique=xs=>xs.length===1?xs[0].ref:null;
  const index={sources:rows.map(r=>r.ref),print:n=>unique(packet.index.spells.filter(r=>r.ref.name===n)),
    feature:(c,n,l)=>unique(packet.index.features.filter(r=>r.className===c && r.ref.name===n && r.level===l)),
    describe(ref,route){
      const r=byId.get(ref.sourceId);
      if(!r || r.ref.sha256!==ref.sha256 || r.ref.pointer!==ref.pointer || r.ref.path!==ref.path || r.time?.length!==1)return null;
      const t=r.time[0],c=r.components;if(!Number.isSafeInteger(t.number)||t.number<1||!c || Object.keys(c).some(k=>!['v','s','m'].includes(k)))return null;
      // A conditional reaction can only reach this IO through an implemented
      // replacement time. No off-turn permission or invented trigger.
      if(!['action','bonus','reaction','minute','hour'].includes(t.unit) || (t.condition && t.unit!=='reaction'))return null;
      const materials=[];
      if(c.m){const m=typeof c.m==='string'?{text:c.m}:c.m;
        if(typeof m.text!=='string'||Object.keys(m).some(k=>!['text','cost','consume'].includes(k)) ||
          (m.cost!==undefined && !(Number.isSafeInteger(m.cost)&&m.cost>=0)) || (m.consume!==undefined && typeof m.consume!=='boolean'))return null;
        materials.push({text:m.text,minCp:m.cost??0,consumed:m.consume===true,focusOrPouchAllowed:!(m.cost||m.consume)});
      }
      const ritual=route==='ritual',base={number:t.number,unit:t.unit},extraSeconds=ritual?600:0;
      return {sourceId:ref.sourceId,rules:{level:r.level,ritual:!!r.meta?.ritual,baseTime:base},components:{verbal:!!c.v,somatic:!!c.s,materials},
        timing:{kind:'spell',action:'Magic',base,extraSeconds,minimumSeconds:extraSeconds+(t.unit==='hour'?3600*t.number:t.unit==='minute'?60*t.number:0),
          requiresCastingConcentration:ritual||['minute','hour'].includes(t.unit)}};
    }};
  return {address,packet,index};
}

/** Start ONE actor lifetime, not a reconstruction API. `grants` has the exact
 * normalizeAccess grant schema. For this source producer the represented
 * ordinary lane is homogeneous; no implicit fixed/always grant or vacant
 * position is inferred. More detailed projections can use nativePayments
 * directly with an already-normalized access and a bound Actor.
 */
export function openSelected({edition:E,pick,actorId:id,grants,inventory,clock,dice,lastLongRestFinished,interventionHistory=null}){
  const sel=E.packet.selections[pick];check(sel && typeof id==='string' && id && Array.isArray(grants),'missing explicit source selection/actor/grants');
  const {index}=E,gaps=new Set(),world=structuredClone(sel.world),raw=structuredClone(sel.profile);
  const missing=(reason,resource,sourceId=sel.sourceId)=>gaps.add(JSON.stringify({profileRef:sel.sourceId,sourceId,actorId:id,resource,reason}));
  const [p]=prepareProfiles([{...raw,adventureActorId:id}],world),cls=p.cls,profileCorrections=[];
  // Legacy greater is a cohort availability flag, not feature ownership. At
  // level 20 use the actual feature source and explicit prior-use history.
  if(cls==='Cleric'&&p.level>=20&&index.feature(cls,'Greater Divine Intervention',20)){
    p.greater=true;
    profileCorrections.push({field:'greater',meaning:'feature ownership',sourceRef:index.feature(cls,'Greater Divine Intervention',20)});
    if(interventionHistory===null){p.readyDI=false;missing('level-20 intervention requires explicit prior-use/rest history', 'Divine Intervention');}
  }
  if(interventionHistory!==null){
    check(cls==='Cleric'&&p.level>=10&&Number.isSafeInteger(interventionHistory.remainingLongRests)&&
      interventionHistory.remainingLongRests>=0&&interventionHistory.remainingLongRests<=8&&
      typeof interventionHistory.evidence==='string'&&interventionHistory.evidence,'missing qualified intervention history');
    p.readyDI=true; // daily capacity; the actual remaining cooldown lives outside reconstruction
    profileCorrections.push({field:'readyDI',meaning:'explicit initial resource history',...interventionHistory});
  }
  check(p.level===sel.level,'source selection level mismatch');
  const hasRank=n=>world.spells[n]?.level>0 && p.slots.some((x,i)=>x>0 && i+1>=world.spells[n].level);
  const ordinaryEvidence=new Set((raw.releasable??[]).filter(n=>p.known.has(n) && p.releasable.has(n) && !p.arcanum.has(n) && hasRank(n)));
  if(!Array.isArray(raw.releasable))missing('missing explicit ordinary occupancy (native known fallback is not evidence)',null);
  const spellcasting=index.feature(cls,cls==='Warlock'?'Pact Magic':'Spellcasting',1);
  const same=(g,r)=>!!r && g.sourceRef.sourceId===r.sourceId && g.sourceRef.path===r.path && g.sourceRef.pointer===r.pointer && g.sourceRef.sha256===r.sha256;
  const isOrdinary=g=>g.route==='prepared' && same(g,spellcasting) && (cls==='Cleric'?g.acquisition==='class-list':g.acquisition==='acquired');
  const accessNames=new Set(grants.filter(isOrdinary).map(g=>g.resource));
  const ordinary=[...ordinaryEvidence].filter(n=>accessNames.has(n));
  const represented=new Set([...ordinaryEvidence,...(p.longBook??[])].filter(hasRank));
  const adept=index.feature('Wizard','Ritual Adept',1);
  const book=cls==='Wizard'?[...represented].filter(n=>accessNames.has(n)||grants.some(g=>g.resource===n && same(g,adept) && g.route==='book-ritual' && g.acquisition==='acquired')):[];
  // Ritual-only, free and mastery lists never add members to this book. These
  // are represented members, NOT a complete acquisition journal.
  const usable=grants.filter(g=>{
    if(g.route==='book-ritual' && g.acquisition==='acquired' && (!book.includes(g.resource) || (g.book==='shortBook' && p.level<5))){
      missing('missing represented acquired book member for requested book',g.resource,g.sourceRef.sourceId);return false;
    }return true;
  });
  const adapters=[],seen=new Set();
  for(const g of usable){const key=JSON.stringify([g.resource,g.route]),ref=index.print(g.resource);
    if(!ref){missing('no unique reviewed XPHB spell print',g.resource,g.sourceRef.sourceId);continue;}
    if(!seen.has(key)){seen.add(key);adapters.push({id:key,resource:g.resource,routes:[g.route],sourceRef:ref,effectTags:[],
      limits:{scope:'casting-transaction'},testRefs:['tests/test_adventure_native_edition.py'],status:'partial'});}
  }
  // Extra publication/feat/item grants may cite a caller-verified source not
  // in this XPHB index. Preserve the gap, do NOT admit unverified references
  // into the trusted manifest just because a grant used one.
  const catalog=createCapabilityCatalog({edition:E.address,sources:index.sources,adapters});
  const admitted=usable.filter(g=>{try{catalog.verifySource(g.sourceRef);return true;}catch{missing('grant source outside verified edition manifest',g.resource,g.sourceRef?.sourceId);return false;}});
  for(const n of new Set([...p.known,...p.arcanum,...(p.ritual??[]),...(p.longBook??[]),...(p.shortBook??[])])){
    if(!admitted.some(g=>g.resource===n))missing('no explicit access grant for represented name',n);
  }
  for(const field of ['free','mastery','gear'])for(const n of p[field]??[])missing('no reviewed '+field+' payment/custody adapter',n);
  for(const n of p.known)if(!ordinary.includes(n) && !p.arcanum.has(n))missing('mixed known entry not projected as prepared',n);
  const pool=admitted.filter(isOrdinary).map(g=>g.resource).filter(n=>index.print(n) && hasRank(n) && (cls==='Wizard'?book.includes(n):true));
  const planner=createPreparationPlanner({catalog,actorId:id,grants:admitted,profile:{cls,level:p.level,known:ordinary,releasable:ordinary,
    longBook:book,shortBook:p.level>=5?book:[],prepCapacity:ordinary.length,arcanum:[...p.arcanum]}});
  const s=planner.access;
  // The replay controller normally builds a Set on world. Only add Cleric
  // membership here from an explicit source-qualified class-list grant.
  world.clericSet=new Set([...(Array.isArray(world.clericSet)?world.clericSet:[]),...admitted.filter(g=>cls==='Cleric' && isOrdinary(g)).map(g=>g.resource)]);
  world.adventurePrepared=Object.create(null);world.adventurePrepared[id]={prepared:[...s.prepared],arcanum:[...s.arcanum]};
  const actor=new Actor(p,world,0,0,'original');
  if(interventionHistory?.remainingLongRests>0)actor.di=false;
  let rests;
  const cooldowns=new RestCooldowns({acceptLongRest:event=>rests.consume(event,'recovery-observers')===event});
  if(interventionHistory?.remainingLongRests>0)cooldowns.start(id,'Divine Intervention',interventionHistory.remainingLongRests,
    'initial-history:'+interventionHistory.evidence);
  const io=nativePayments({actor,access:()=>planner.access,catalog,index,inventory,dice,cooldowns,profileRef:sel.sourceId,gaps});
  rests=new RestAuthority({clock,actors:[{id,lastLongRestFinished}],health:()=>({hp:actor.hp,dead:actor.dead}),revision:()=>io.snapshot().version,recover:io.recover});
  let window=null;
  function apply(handle){
    const applied=rests.apply(handle);if(applied.status==='applied'){io.afterRecovery(applied.event);window=applied.event;}return applied;
  }
  function finish(){const result=rests.finish(id);return result.recovery?apply(result.recovery):result;}
  function replace(event,dropped,chosen){
    check(event && event===window && clock()===event.at,'not at the current recovery window');
    const short=event.kind==='short-rest';
    check((cls==='Wizard' && (!short || p.level>=5)) || (cls==='Cleric' && !short),'no reviewed preparation window');
    if(cls==='Wizard')check(inventory.readableBook?.(id,{route:'preparation',resource:chosen})===true,'cannot study actual spellbook');
    const route=cls==='Cleric'?'class-list':short?'shortBook':'longBook';
    const ref=short?index.feature(cls,'Memorize Spell',5):spellcasting;
    check(ref && planner.access.ordinaryPrepared.includes(dropped) && pool.includes(chosen) && !planner.access.prepared.includes(chosen),'not a represented ordinary replacement');
    rests.consume(event,'preparation');window=null;
    const rule=planner.registerWindowGrant({id:'prep:'+event.id,actorId:id,sourceRef:ref,eventId:event.id,windowKind:event.kind,accessRoute:route,
      cls,minLevel:short?5:1,remainingChanges:short?1:ordinary.length,eligiblePool:[...new Set(pool)],capacity:ordinary.length,mode:'replace'});
    const token=planner.openWindow(event,rule),old=planner.access;
    io.bindCommitted(planner.commitPrep(token,{ordinaryPrepared:old.ordinaryPrepared.map(n=>n===dropped?chosen:n),formulaPrepared:old.formulaPrepared}));
  }
  return {actor,io,gaps,catalog,profileCorrections,get access(){return planner.access;},replace,rest:{begin:kind=>{window=null;rests.begin(id,kind);},finish,
    interrupt:trigger=>{const handle=rests.interrupt(id,trigger);return handle?apply(handle):null;},resume:()=>rests.resume(id),abandon:()=>rests.abandon(id)}};
}
