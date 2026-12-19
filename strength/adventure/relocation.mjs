// Authority-side only: install at Session construction alongside scene turns,
// rests, movement, and reception. Policies get Session.view, not this binding.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
export {AdventureSession} from './session.mjs';

const check=(ok,message)=>{if(!ok)throw new Error(message);};
const named=x=>typeof x==='string'&&x.length>0;
const here=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,here));
const sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=read('manifest.json'),edition=sha(manifest);
check(edition===basename(fileURLToPath(here)),'wrong relocation edition address');
for(const [n,h] of Object.entries(JSON.parse(manifest)))check(sha(read(n))===h,'changed relocation member: '+n);
const packet=JSON.parse(read('relocation.json')),rules=packet.rules;
check(packet.edition==='source-relocation-v1'&&packet.rankEligible===false&&/^[0-9a-f]{64}$/.test(packet.native),'wrong relocation dependency');
const lib=n=>import(new URL(`../${packet.native}/adventure/${n}.mjs`,here));
const {loadEdition}=await lib('native_source');
const {Actor,Dice}=await lib('native');
const E=loadEdition();
const DD='Dimension Door',WR='Word of Recall',TP='Teleport';
const names=[DD,WR,TP],max={[DD]:1,[WR]:5,[TP]:8};
const routeFamilies=new Set(['slot','arcanum','intervention','wish','wishArcanum','grand']);
const unboundGear=new Map([['cape',[DD,'Cape of the Mountebank']],['helm',[TP,'Helm of Teleportation']]]);
const samePrint=(a,b)=>a&&b&&['path','pointer','sha256','sourceId'].every(k=>a[k]===b[k]);
check(E.address===packet.native,'wrong native edition');
for(const n of [...names,'Wish'])check(samePrint(E.index.print(n),rules[n].ref),'wrong native print: '+n);
const range=n=>rules[n].row.range.distance.amount;
const diceSpec=(text,tag)=>{
  const match=new RegExp('\\{@'+tag+' (\\d+)d(\\d+)\\}').exec(text);
  check(match,'unreviewed relocation dice');return match.slice(1).map(Number);
};
const doorDamage=diceSpec(rules[DD].row.entries[2],'damage');
const teleportEntries=rules[TP].row.entries;
const table=teleportEntries.find(e=>e.caption==='Teleportation Outcome');
const mishapDamage=diceSpec(teleportEntries.find(e=>e.name==='Mishap').entries[0],'damage');
const [distanceCount,distanceFaces]=diceSpec(teleportEntries.find(e=>e.name==='Off Target').entries[0],'dice');
const dirs=['east','southeast','south','southwest','west','northwest','north','northeast'];
const sizes=['Tiny','Small','Medium','Large','Huge','Gargantuan'];
const testRefs=['tests/adventure_relocation.mjs','tests/test_adventure_relocation.py'];
export const relocationEdition=Object.freeze({edition,native:E.address,rankEligible:false});
export {Dice};
export const {openParty}=await lib('party_source');
export const {createInformationState,createInformationResolver}=await lib('information');

const object=(x,keys)=>x&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k));
const observed=o=>o.visible?.relocation??{};
const people=p=>p&&['actor','passenger'].includes(p.kind);
const offset=t=>object(t,['mode','feet'])&&t.mode==='offset'&&Array.isArray(t.feet)&&t.feet.length===3&&t.feet.every(Number.isFinite);
const anchored=t=>object(t,['mode','id'])&&t.mode==='place'&&named(t.id);
const no=(reason,information=[])=>({ok:false,reason,information});
class Missing extends Error {}
function need(ok,what){if(!ok)throw new Missing(what);}
function geometry(ctx,method,...args){
  need(typeof ctx.geometry[method]==='function',method);
  const result=ctx.geometry[method](ctx,...args);
  need(result!=null,method);return result;
}
function d100(familiarity,roll){
  const [, ...cells]=table.rows.find(r=>r[0]===familiarity);
  const col=cells.findIndex(cell=>{
    if(cell==='—')return false;
    const [lo,hi]=cell.split('-').map(Number);
    return roll>=lo&&roll<=(hi||100);
  });
  check(col>=0,'uncovered Teleport table roll');return table.colLabels[col+1];
}

// Equipment follows custody without extra capacity or handoff. Creatures
// carried by a traveler are not equipment; only eligible declared creatures
// teleport. A single held object may leave its holder (only with consent).
function placementEffects(positions,places){
  const rows=new Map(positions.map(p=>[p.id,{...p}])),moving=new Set(places.map(p=>p.id));
  const effects=[];
  const detach=p=>{
    effects.push({kind:'custody',entityId:p.id,fromHolder:p.holder,toHolder:null,at:p.at});
    p.holder=null;
  };
  for(const id of moving){const p=rows.get(id);if(p.holder!==null)detach(p);}
  for(const p of rows.values())if(people(p)&&p.holder!==null&&moving.has(p.holder))detach(p);
  const root=p=>p.holder===null?p:root(rows.get(p.holder));
  const byLeg=new Map();
  for(const {id,at} of places){
    const from=rows.get(id).at;
    if(from===at)continue;
    const key=JSON.stringify([from,at]);
    if(!byLeg.has(key))byLeg.set(key,{kind:'transfer',mode:'teleport',from,to:at,ids:[],loads:[],capacity:0});
    const leg=byLeg.get(key);leg.ids.push(id);leg.capacity++;
    for(const p of rows.values())if(root(p).id===id)leg.loads.push({id:p.id,units:Number(p.id===id)});
  }
  return effects.concat([...byLeg.values()]);
}

/**
 * Use the actual openParty result for this edition. Session actor rows use the
 * same IO (or a forwarding wrapper adding e.g. finishRest); inventory.allows is
 * for components, NOT target checks. Call Actor.round at genuine turn boundaries.
 *
 * geometry.sense().relocation may publish targets:[{id,kind}], door:[place or
 * offset selectors], teleport:[IDs currently visible], canDesignate (perceived
 * opportunity), inquiries:[{id,duration}]. Hidden consent/geometry and correct
 * familiarity never enter the menu or price. Arbitrary otherwise valid subsets
 * of known companions are accepted, not just the suggested subgroups.
 *
 * Private scene callbacks at resolution, with current Session positions:
 * - relocationTarget(ctx,id): actual feet, clearPath, visible (Teleport only),
 *   willing (creature/holder), size (object only). No DD companion size limit.
 * - relocationDestination(ctx,target): {status:'place',anchor,samePlane,feet?,
 *   visible?,sigil?}, {status:'false'} (TP), or {status:'invalid'}. DD place
 *   selector {mode:'place',id} or vector {mode:'offset',feet:[x,y,z]}; resolve
 *   relative to current caster. Anchor is the exact DD spot or intended TP point.
 *   This adapter has no reviewed cross-plane feet metric for DD. Only a currently
 *   permanent circle can supply its true sigil sequence.
 * - relocationLanding(ctx,request): {status:'arrival',places:[{id,at,feetFromAnchor?}]}
 *   or {status:'blocked'} (DD: creature occupies or objects completely fill
 *   intended space), or {status:'prevented',sourceRef} (independent scene effect).
 *   Return undefined for unmodeled geometry. Bind real nearest unoccupied spaces
 *   for WR and general Teleportation placement for TP. Resolve TP's actual
 *   bearing/distance or closest similar area before allocating seats. `at` is
 *   an actual Session zone (use fine zones). Hazards at a real arrival are
 *   scene consequences, not a free safe place. request.hits carries already
 *   determined mishap damage for adjudications that depend on it.
 * - optional recallSite(ctx): {valid:boolean,sourceRef} for scene-specific site
 *   eligibility, e.g. deity affiliation. XPHB only requires casting there;
 *   2014's deity restriction is NOT a core 2024 spell rule.
 * - learnRelocation(ctx): observed event {destination,kind,witness,sourceRef};
 *   kind = described/viewed/studied/frequented/sigil/linked. A viewed witness is
 *   a distinct occasion, not repeat queries; frequented attests actual frequent
 *   visits per the DM. The scene attests a real acquisition, never a player's
 *   claimed label. Sigil evidence includes `sigil`; linked evidence includes
 *   `objectId`, `takenAt`, `until` (six calendar months from actual removal).
 *   A linked object must be held then and still possessed when casting.
 * - relocationForce(ctx,id): explicit scene admission to plain native damage,
 *   {sourceRef,modifiers:[]} only when the complete applicable modifier list
 *   is known empty (no resistance, immunity, vulnerability, reductions,
 *   redirection, etc.). Missing or nonempty is a gap, not identity damage.
 *   Objects, non-party creatures, and effects the plain native path cannot
 *   handle need a reviewed damage service {sourceRef,supports(ctx,id),apply(ctx,hit)}
 *   that connects to the scene's existing HP, modifiers, death and rest system.
 *
 * Compose knowledgeView(id) with the scene's other facts. Use assessment(session)
 * as the authority report: raw Session objectives aren't scores for this partial
 * binding. After a geometry gap the ledger holds last-confirmed locations, not
 * safe destinations; do not continue from them as resolved locations.
 */
export function bindRelocation({party,dice,damage=null}){
  check(party?.edition===E.address&&party.actors.every(a=>a.actor instanceof Actor)&&dice instanceof Dice,'need the bound native party and private Dice');
  check(damage===null||named(damage.sourceRef)&&typeof damage.supports==='function'&&typeof damage.apply==='function','invalid scene force damage authority');
  const actors=new Map(party.actors.map(m=>[m.id,m]));
  const memories=new Map(),sanctuaries=new Map();
  const memory=id=>memories.get(id)??[];
  const rows=id=>actors.get(id)?.sourceInventory.filter(r=>names.includes(r.resource))??[];
  const stamp=(id,ref)=>({id,sourceRef:ref,edition,testRefs,begin:()=>({ok:true})});
  function bindingGaps(){
    return [...actors.values()].flatMap(m=>{
      const byGrant=new Map(m.access().grants.map(g=>[g.id,g]));
      const known=rows(m.id).flatMap(r=>{
        if(byGrant.get(r.grantId)?.acquisition==='eligible'||r.basis==='elective')return [];
        const fields={actorId:m.id,spell:r.resource,grantId:r.grantId??null,sourceRef:r.printRef?.sourceId??rules[r.resource].ref.sourceId};
        if(!r.families?.length||!samePrint(r.printRef,rules[r.resource].ref))return [{...fields,reason:'unbound relocation source route or printing'}];
        return r.families.filter(f=>f!=='ritual'&&!routeFamilies.has(f)).map(route=>({...fields,route,reason:'unsupported relocation invocation family'}));
      });
      // A represented gear lane is not a grant, custody, attunement, or charges.
      for(const r of m.sourceInventory)if(r.profileField==='gear'&&unboundGear.has(r.resource)){
        const [spell,item]=unboundGear.get(r.resource);
        known.push({actorId:m.id,spell,route:r.resource,sourceRef:rules[item].ref.sourceId,reason:'unbound relocation item invocation/custody'});
      }
      return known;
    });
  }
  function paths(actorId,spell){
    const m=actors.get(actorId);if(!m)return [];
    const s=m.io.snapshot();
    return rows(actorId).filter(r=>r.resource===spell&&r.grantId&&samePrint(r.printRef,rules[spell].ref))
      .flatMap(r=>r.families.filter(f=>routeFamilies.has(f)).flatMap(route=>m.io.enumerate({actorId,claim:{spell,grantId:r.grantId,route}},s)))
      .filter(({cost:c})=>c.channel==='main'&&c.duration===6&&(!s.state.slotTurn||c.slotRank===null))
      .map(({cost:{grantId,route,rank}})=>({spell,grantId,route,rank}));
  }
  const know=(o,t)=>memory(o.actorId).some(e=>e.destination===t.id);
  function aim(o,n,t){
    if(n===WR)return object(t,['mode'])&&['designate','recall'].includes(t.mode);
    if(n===DD)return offset(t)||anchored(t)&&(know(o,t)||(observed(o).door??[]).some(a=>equal(a,t)));
    return anchored(t)&&(know(o,t)||(observed(o).teleport??[]).includes(t.id));
  }
  function groups(o,n){
    const ids=[...new Set((observed(o).targets??[]).filter(p=>people(p)&&p.id!==o.actorId).map(p=>p.id))];
    return [[],...ids.map(id=>[id]),...(ids.length>1&&max[n]>1?[ids.slice(0,max[n])]:[])];
  }
  function proposals(o,n){
    const v=observed(o),g=groups(o,n),known=[...new Set(memory(o.actorId).map(e=>e.destination))];
    let targets;
    if(n===WR)targets=[{mode:'recall'},...(v.canDesignate?[{mode:'designate'}]:[])];
    else if(n===DD)targets=[...(v.door??[]),...known.filter(id=>!(v.door??[]).some(d=>d.id===id)).map(id=>({mode:'place',id}))];
    else targets=[...new Set([...(v.teleport??[]),...known])].map(id=>({mode:'place',id}));
    if(!targets.length)return [];
    return paths(o.actorId,n).flatMap(p=>targets.flatMap(target=>[
      ...(target.mode==='designate'?[[]]:g).map(companions=>({...p,target,companions})),
      ...(n===TP?(v.targets??[]).filter(t=>t.kind==='item').map(t=>({...p,target,objectId:t.id})):[]),
    ]));
  }
  function plan(o,d,n){
    if(d.route==='ritual')throw new Error('not a ritual in this printing');
    check(routeFamilies.has(d.route),'coverage gap: unsupported relocation invocation family');
    check(d.spell===n&&aim(o,n,d.target),'unobserved or malformed relocation declaration');
    const v=observed(o),canName=(id,test)=>(v.targets??[]).some(t=>t.id===id&&test(t));
    if(Object.hasOwn(d,'objectId')){
      check(n===TP&&!Object.hasOwn(d,'companions')&&canName(d.objectId,t=>t.kind==='item'),'invalid object declaration');
    }else{
      check(Array.isArray(d.companions)&&d.companions.length<=(d.target.mode==='designate'?0:max[n])&&
        new Set(d.companions).size===d.companions.length&&d.companions.every(id=>id!==o.actorId&&canName(id,people)),
        'invalid companion count or selection');
    }
    check(paths(o.actorId,n).some(p=>p.grantId===d.grantId&&p.route===d.route&&p.rank===d.rank),'no current source payment path');
    return actors.get(o.actorId).io.plan(o,d);
  }
  function hasObject(ctx,id){
    const q=new Map(ctx.positions.map(p=>[p.id,p]));let p=q.get(id);
    if(p?.kind!=='item')return false;
    while(p.holder!==null){if(p.holder===ctx.actorId)return true;p=q.get(p.holder);}
    return false;
  }
  const learn={...stamp('relocation:learn',rules[TP].ref.sourceId),
    propose:o=>actors.has(o.actorId)?(observed(o).inquiries??[]).map(({id})=>({target:id})):[],
    precheck(o,d){
      const q=(observed(o).inquiries??[]).find(x=>x.id===d.target);
      check(actors.has(o.actorId)&&Number.isSafeInteger(q?.duration)&&q.duration>0,'no observed relocation inquiry');
      return {channel:'main',duration:q.duration,payment:null};
    },
    resolve(ctx){
      if(typeof ctx.geometry.learnRelocation!=='function')throw new Error('coverage gap: relocation inquiry authority');
      const e=ctx.geometry.learnRelocation(ctx);
      if(e===null)return no('no destination evidence obtained');
      check(named(e?.destination)&&named(e.witness)&&named(e.sourceRef)&&
        ['described','viewed','studied','frequented','sigil','linked'].includes(e.kind),'coverage gap: invalid destination evidence');
      const evidence={destination:e.destination,witness:e.witness,sourceRef:e.sourceRef,kind:e.kind,at:ctx.now};
      if(e.kind==='sigil'){check(named(e.sigil),'coverage gap: unrecorded sigil sequence');evidence.sigil=e.sigil;}
      if(e.kind==='linked'){
        check(named(e.objectId)&&Number.isSafeInteger(e.takenAt)&&e.takenAt<=ctx.now&&Number.isSafeInteger(e.until)&&e.until>e.takenAt,'coverage gap: object removal/calendar');
        if(ctx.now>=e.until||!hasObject(ctx,e.objectId))return no('linked object not in possession or too old');
        Object.assign(evidence,{objectId:e.objectId,takenAt:e.takenAt,until:e.until});
      }
      return {ok:true,apply:true,information:[evidence],evidence};
    },
    apply(ctx,d){
      const old=memory(ctx.actorId),e=d.evidence;
      if(!old.some(x=>x.destination===e.destination&&x.kind===e.kind&&x.witness===e.witness))memories.set(ctx.actorId,[...old,e]);
    }};
  function familiarity(ctx,dest){
    if(dest.status==='false')return 'False destination';
    const known=memory(ctx.actorId).filter(e=>e.destination===ctx.attempt.target.id);
    if(known.some(e=>e.kind==='sigil'&&e.sigil===dest.sigil))return 'Permanent circle';
    if(known.some(e=>e.kind==='linked'&&ctx.now<e.until&&hasObject(ctx,e.objectId)))return 'Linked object';
    if(known.some(e=>['studied','frequented'].includes(e.kind)))return 'Very familiar';
    need(typeof dest.visible==='boolean','visibility of Teleport destination');
    if(dest.visible)return 'Very familiar';
    if(known.filter(e=>e.kind==='viewed').length>1)return 'Seen casually';
    if(known.length)return 'Viewed once or described';
    return null;
  }
  function targetStatus(ctx,id,n,isItem=false){
    const p=ctx.positions.find(p=>p.id===id);
    if(isItem?p?.kind!=='item':!people(p))return 'invalid target';
    const t=geometry(ctx,'relocationTarget',id);
    need(Number.isFinite(t.feet)&&t.feet>=0,'target distance');
    if(t.feet>(n===DD?5:range(n)))return 'out of range';
    need(typeof t.clearPath==='boolean','clear path to target');
    if(!t.clearPath)return 'total cover';
    if(n===TP){need(typeof t.visible==='boolean','target visibility');if(!t.visible)return 'not visible';}
    if(isItem){
      need(sizes.includes(t.size),'object size');
      if(sizes.indexOf(t.size)>sizes.indexOf('Large'))return 'object larger than Large';
      if(p.holder===null||p.holder===ctx.actorId)return null;
      const holder=geometry(ctx,'relocationTarget',p.holder);
      need(typeof holder.willing==='boolean','object holder consent');return holder.willing?null:'unwilling holder';
    }
    need(typeof t.willing==='boolean','creature consent');return t.willing?null:'unwilling companion';
  }
  function forceAuthority(ctx,id){
    if(damage)return damage.supports(ctx,id)===true?damage.sourceRef:null;
    const a=actors.get(id)?.actor;
    if(!a||a.barrierPool>0||a.prayer||party.rests.state(id).active)return null;
    const proof=ctx.geometry.relocationForce?.(ctx,id);
    return named(proof?.sourceRef)&&Array.isArray(proof.modifiers)&&proof.modifiers.length===0?proof.sourceRef:null;
  }
  function applyHit(ctx,hit){
    if(damage){damage.apply(ctx,hit);return;}
    const a=actors.get(hit.id).actor;
    if(a.dead)return;
    if(a.hp>0)a.hit(hit.amount,dice);
    else{ // Native hit ignores a living character already at 0 HP.
      const buffer=Math.min(a.temp,hit.amount);a.temp-=buffer;
      // Temporary HP buffers HP loss, not the fact that damage was taken.
      // XPHB's separate Damage at 0 Hit Points clause uses that damage,
      // including its maximum-HP death threshold, not remaining HP loss.
      if(hit.amount>0){
        // Native deathSave can leave its stale successes/failures when marking
        // stable. XPHB resets both on stabilization; start a fresh track here.
        if(a.stable){a.successes=0;a.failures=0;a.stable=false;}
        a.failures++;a.dead=a.failures>=3||hit.amount>=a.p.hp;
      }
    }
  }
  function resolve(ctx,n){
    check(ctx.paid,'relocation without native payment');
    const {target,companions,objectId}=ctx.attempt,sourceRef=rules[n].ref.sourceId;
    const information=[],rolls=[],hits=[];
    const say=(outcome,fields={})=>({sourceRef,outcome,...fields});
    const result=(outcome,fields={},rest={})=>({ok:true,information:[...information,say(outcome,fields)],...rest});
    const refuse=reason=>no(reason,[...information,say(reason)]);
    const hurt=(ids,spec)=>{
      const faces=Array.from({length:spec[0]},()=>dice.die(spec[1])),amount=faces.reduce((s,d)=>s+d,0),unbound=[];
      for(const id of ids){
        const authorityRef=forceAuthority(ctx,id);
        if(authorityRef)hits.push({id,amount,type:'force',sourceRef,authorityRef});else unbound.push(id);
      }
      return {faces,amount,unbound};
    };
    try{
      const at=ctx.positions.find(p=>p.id===ctx.actorId).at;
      if(n===WR&&target.mode==='designate'){
        let site;
        if(ctx.geometry.recallSite){
          site=geometry(ctx,'recallSite');need(typeof site.valid==='boolean'&&named(site.sourceRef),'sanctuary site adjudication');
          if(!site.valid)return no('invalid sanctuary site',[say('invalid sanctuary site',{siteSource:site.sourceRef})]);
        }
        return result('sanctuary designated',{anchor:at,siteSource:site?.sourceRef??sourceRef},{sanctuary:at,apply:true});
      }
      const objectCast=objectId!==undefined,ids=objectCast?[objectId]:[ctx.actorId];
      for(const id of objectCast?[objectId]:companions){
        const reason=targetStatus(ctx,id,n,objectCast);
        if(reason){information.push(say('excluded target',{id,reason}));if(objectCast)return refuse(reason);}
        else if(!objectCast)ids.push(id);
      }
      let anchor,outcome='On Target',familiar=null,miles=null,direction=null;
      if(n===WR){
        anchor=sanctuaries.get(ctx.actorId);
        if(anchor===undefined)return refuse('no previously designated sanctuary');
      }else{
        if(n===DD&&offset(target)&&Math.hypot(...target.feet)>range(n))return refuse('destination out of range');
        const dest=geometry(ctx,'relocationDestination',target);
        if(dest.status==='invalid')return refuse('invalid destination');
        need(dest.status==='place'||n===TP&&dest.status==='false','destination geometry');
        if(dest.status==='place'){
          need(typeof dest.samePlane==='boolean','destination plane');
          if(n===TP&&!dest.samePlane)return refuse('destination on another plane');
          if(n===DD)need(dest.samePlane,'Dimension Door cross-plane feet metric');
          need(named(dest.anchor),'destination anchor');anchor=dest.anchor;
        }
        if(n===DD){
          need(Number.isFinite(dest.feet)&&dest.feet>=0,'Dimension Door destination distance');
          if(dest.feet>range(n))return refuse('destination out of range');
        }else{
          familiar=familiarity(ctx,dest);
          if(!familiar)return refuse('destination no longer visible or known');
          const unbound=new Set();
          do{
            const roll=dice.die(100);outcome=d100(familiar,roll);
            const step={roll,outcome};rolls.push(step);
            if(outcome==='Mishap'){
              const damage=hurt(ids,mishapDamage);step.damage=damage.faces;step.force=damage.amount;
              for(const id of damage.unbound)unbound.add(id);
            }
          }while(outcome==='Mishap');
          if(outcome==='Off Target'){
            const distanceDice=Array.from({length:distanceCount},()=>dice.die(distanceFaces)),bearing=dice.die(8);
            miles=distanceDice.reduce((sum,face)=>sum+face,0);direction=dirs[bearing-1];
            information.push(say('off-target vector',{distanceDice,bearing,miles,direction}));
          }
          need(!unbound.size,'mishap Force damage authority: '+[...unbound].join(', '));
        }
      }
      const request={spell:n,target:n===WR?{mode:'sanctuary'}:target,anchor:anchor??null,ids,outcome,miles,direction,hits:structuredClone(hits)};
      const land=geometry(ctx,'relocationLanding',request);
      if(land.status==='blocked'&&n===DD){
        const damage=hurt(ids,doorDamage);rolls.push({outcome:'blocked',damage:damage.faces,force:damage.amount});
        need(!damage.unbound.length,'blocked arrival Force damage authority: '+damage.unbound.join(', '));
        return result('blocked arrival',{rolls,ids},{hits,apply:true});
      }
      if(land.status==='prevented'&&named(land.sourceRef))return result('arrival prevented',{familiarity:familiar,rolls,siteSource:land.sourceRef},{hits,apply:!!hits.length});
      const places=land.places;
      need(land.status==='arrival'&&Array.isArray(places)&&places.length===ids.length&&
        new Set(places.map(p=>p.id)).size===ids.length&&places.every(p=>ids.includes(p.id)&&named(p.at)),'arrival placements');
      if(n===DD)need(places.every(p=>p.id===ctx.actorId?p.at===anchor:Number.isFinite(p.feetFromAnchor)&&p.feetFromAnchor>=0&&p.feetFromAnchor<=5),'exact Dimension Door spaces');
      return result('arrived',{familiarity:familiar,tableOutcome:outcome,rolls,places},{hits,apply:!!hits.length,effects:placementEffects(ctx.positions,places)});
    }catch(e){
      if(!(e instanceof Missing))throw e;
      // Some consequences may be known (e.g. rolled mishap damage), even when
      // no actual destination can be installed. Don't undo the native payment.
      return result('coverage gap',{reason:e.message,rolls},{hits,apply:!!hits.length});
    }
  }
  const adapters=names.map(n=>({...stamp('relocation:'+n,rules[n].ref.sourceId),
    propose:o=>proposals(o,n),precheck:(o,d)=>plan(o,d,n),resolve:ctx=>resolve(ctx,n),
    apply(ctx,d){
      if(d.sanctuary!==undefined)sanctuaries.set(ctx.actorId,d.sanctuary);
      for(const hit of d.hits??[])applyHit(ctx,hit);
    }})).concat(learn);
  return Object.freeze({rankEligible:false,adapters:Object.freeze(adapters.map(Object.freeze)),
    knowledgeView:id=>structuredClone(memory(id)),
    assessment(session){
      const execution=session.assessment(),gaps=[...bindingGaps(),...session.audit().filter(e=>e.type==='completion'&&e.adapterId.startsWith('relocation:'))
        .flatMap(e=>e.information.filter(i=>i.outcome==='coverage gap').map(i=>({...i,actionId:e.actionId})))];
      return {rankEligible:false,scorable:false,complete:false,gaps,executionFaults:execution.executionFaults};
    }});
}
