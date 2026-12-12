// Authority entry, materialized in the child only. Uses the current Session;
// no Day constructor, turn refresh, profile chooser or rest.
import {readFileSync} from 'node:fs';
import {openParty,fieldPartyBinding} from './party_source.mjs';
import {AdventureSession} from './session_core.mjs';
import {Dice} from './native.mjs';
import {bindQuantityInventory,createCastingInventory,hasCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {check,digest} from './live_actor.mjs';
import {chooseDaily,chooseField,proposeField} from './field_policy.mjs';
import {civilKind,createFieldSupply} from './field_supply.mjs';

const data=JSON.parse(readFileSync(new URL('./field.json',import.meta.url)));
const promptPath='data/strength/inputs/editorial/field-prompts.json';
const tokens=new WeakMap(), enrolled=new WeakSet(), inspiration=new WeakMap();
const same=(a,b)=>digest(a)===digest(b), copy=structuredClone;
const tierOf=l=>1+Number(l>=5)+Number(l>=11)+Number(l>=17);
const potionUid='Potion of Healing|XDMG';
const matches=(a,b)=>a && a.path===b.path && a.pointer===b.pointer && a.sha256===b.documentSha256;
const ref=k=>{const r=data.rules[k];return `${r.source}:${r.path}#${r.pointer}`;};
const sequence=(party,id)=>party.rests.history().filter(e=>e.actorId===id).length;
const idle=(party,id)=>!party.rests.state(id).active;
const kinds=['protect','rescue','escort','initiative','saves','save','survive','control','interrupt','assist','move','heal','scout','talk','explore','supply','deliver'];
const support=new Set(['initiative','saves','save','assist']);
const medical=new Set(['protect','rescue','escort','heal','survive']);
const practical=new Set(['scout','talk','explore','supply','deliver','control','move','interrupt']);
const terminal=new Set(['completion','failure','interruption']);

function accessView(m,party,event){
  const a=m.access(),cls=a.cls,short=event?.kind==='short-rest',book=cls==='Wizard';
  const daily=['Druid','Artificer','Cleric','Ranger','Paladin'].includes(cls) && a.fullLongPreparation;
  const changes=!event?0:short?Number(book && a.level>=5):book||daily?(['Paladin','Ranger'].includes(cls)?1:a.prepCapacity):0;
  const fixed=[...a.fixedPrepared,...a.alwaysPrepared,...a.arcanum];
  const pool=changes?[...new Set(m.sourceInventory.filter(g=>g.basis===(book?'spellbook':'class-list') &&
    g.families?.includes('slot') && !fixed.includes(g.resource) && (!book || a[short?'shortBook':'longBook'].includes(g.resource))).map(g=>g.resource))]:[];
  const facts=party.information.projectDecision(m.id).facts.filter(f=>f.value===true &&
    ['medicalSuppliesRequested','arcaneSurveyRequested'].includes(f.predicate)).map(f=>({predicate:f.predicate,value:true,at:f.at,via:f.provenance.via}));
  return {cls,level:a.level,ordinary:[...a.ordinaryPrepared],fixed,pool,changes,facts};
}
function resources(m){
  const {hp,maxHp,temp,hd,dead,incapacitated,slots,used,spent,resources,con,bonus,reaction,slotTurn,inventory}=m.io.snapshot().state;
  return {hp,maxHp,temp,hd,dead,incapacitated,slots,used,spent,resources,con,bonus,reaction,slotTurn,
    held:Array.isArray(inventory.held)?inventory.held.map(({id,quantity})=>({id,quantity})):[]};
}
function inspired(actor,now){const e=inspiration.get(actor);return e && now<e.until?e:null;}
function visible(ctx,seen=ctx.sense(ctx.m.id)){
  check(seen && Array.isArray(seen.people) && Array.isArray(seen.work),'missing field perception authority');
  // The scene certifies these observations for the operator, including whether
  // the recipient can see/hear a performance. No DM attributes or nested data.
  const people=seen.people.filter(p=>p.visible===true && p.clear===true && Number.isFinite(p.feet) && p.feet>=0 && ctx.byId.has(p.id))
    .map(p=>({id:p.id,feet:p.feet,wounded:p.wounded===true,willing:p.willing===true,
      receivesPerformance:p.receivesPerformance===true,inspired:p.knownInspired===true}));
  const work=seen.work.filter(w=>typeof w.ref==='string' && w.visible===true && typeof w.skill==='string' && w.skill!=='Tools' &&
    Number.isFinite(ctx.m.actor.p.mod[w.skill])).map(w=>({ref:w.ref,skill:w.skill}));
  return {people,work};
}
function quotes(ctx,spell,reach){
  const m=ctx.m,rule=data.rules[spell];
  if(m.actor.p.short || !m.actor.prepared.has(spell) || !hasCastingInventory(ctx.inventory))return [];
  const snap=m.io.snapshot();
  for(const g of m.sourceInventory){
    if(g.resource!==spell || !g.families?.includes('slot') || !matches(g.printRef,rule))continue;
    const claim={spell,grantId:g.grantId,route:'slot'};
    const paths=m.io.enumerate({actorId:m.id,claim},snap).filter(q=>q.cost.route==='slot' && q.cost.duration===6 &&
      q.cost.slotRank===q.cost.rank && !q.cost.cast.timing.requiresCastingConcentration);
    if(paths.length)return paths.map(q=>({spell,reach,rank:q.cost.rank,channel:q.cost.channel,claim:{...claim,rank:q.cost.rank}}));
  }
  return [];
}
function bound(ctx){const {party,m,a}=ctx,s=m.access();return a && idle(party,m.id) && sequence(party,m.id)===a.seq &&
  s.revision===a.revision && same(a.prepared,s.prepared) && same(a.arcanum,s.arcanum) &&
  same([...m.actor.prepared].sort(),[...a.prepared].sort()) && same([...m.actor.arcanum].sort(),[...a.arcanum].sort());}
function proposals(ctx){
  const {m,a}=ctx,own=resources(m),seen=ctx.sense(m.id),observed=visible(ctx,seen);
  const ready=bound(ctx) && !own.dead && !own.incapacitated && own.hp>0;
  if(ready && a.civil){
    const {cues,rows}=ctx.civil.view(ctx,seen.civil??{});observed.cues=cues;
    return {observed,own,rows:a.pending?[]:rows.map(d=>({d,channel:['field-walk','lead-sentinel','clear-stone'].includes(d.kind)?'exclusive':'main',
      duration:ctx.civil.duration(ctx,d)}))};
  }
  if(!ready || a.started)return {observed,own,rows:[]};
  // A requested role is public. No lookup by hidden branch, rival, target,
  // DC or forecast seed to propose the original local actions.
  const healing=medical.has(a.kind),casts=healing?[...quotes(ctx,'Healing Word',60),...quotes(ctx,'Cure Wounds',5)]:[];
  const stock=healing?ctx.potions?.view():null;
  const vials=stock?.status==='known'?stock.stacks.filter(x=>x.held && x.quantity>0).map(x=>x.itemId):[];
  const inspire=support.has(a.kind) && m.actor.p.cls==='Bard' && !m.actor.p.short && m.actor.inspire>0 &&
    m.sourceInventory.some(x=>matches(x.sourceRef,data.rules.inspire));
  const attempts=proposeField({id:m.id,own,observed:{people:observed.people,work:practical.has(a.kind)?observed.work:[]},
    locked:a.locked,vials,casts,inspire});
  const rows=attempts.map(d=>{const q=casts.find(q=>q.spell===d.spell && q.rank===d.rank);
    return {d,channel:q?.channel??(d.kind==='check'?'main':'bonus'),claim:q?.claim,duration:6};});
  return {observed,own,rows};
}
function resolveCheck(ctx,d){
  const {m,a,dice}=ctx;
  if(!visible(ctx).work.some(w=>w.ref===d.site && w.skill===d.skill))return {ok:false,reason:'work no longer accessible'};
  const dc=ctx.difficulty(m.id,d.site,d.skill);
  if(!Number.isSafeInteger(dc))return {ok:false,reason:'site adjudication unbound'};
  const {mod,advantage,checkFloor}=m.io.snapshot().state;
  const first=dice.die(20),second=advantage[d.skill]?dice.die(20):first;
  const total=Math.max(checkFloor[d.skill]??1,first,second)+mod[d.skill]-2*m.actor.exhaust;
  const gift=inspired(m.actor,ctx.party.clock());let added=0;
  // Use the previously received die on a real failure, not when the hidden
  // margin predicts that the die would be enough.
  if(total<dc && gift){added=dice.die(gift.faces);inspiration.delete(m.actor);}
  a.effects.push({kind:'check',site:d.site,skill:d.skill,dc,first,second,total,added,passed:total+added>=dc});
  return {ok:true};
}
function resolveCare(ctx,e){
  const {m,a,dice}=ctx,d=e.attempt,target=ctx.byId.get(d.target)?.actor;
  const p=visible(ctx).people.find(p=>p.id===d.target);
  if(!target || target.dead || !p)return {ok:false,reason:'target unavailable'};
  if(d.kind==='inspire'){
    const now=ctx.party.clock(),faces=m.actor.p.inspire;
    if(p.feet>60 || !p.receivesPerformance || inspired(target,now) || !m.actor.bonus || !m.actor.inspire ||
      ![6,8,10,12].includes(faces))return {ok:false,reason:'inspiration unavailable'};
    const before=m.actor.inspire;m.actor.inspire--;m.actor.bonus=false;
    const gift={from:m.id,faces,until:now+3600};inspiration.set(target,gift);
    a.payments.push({sourceRef:ref('inspire'),before,after:m.actor.inspire});a.effects.push({kind:'inspired',target:p.id,...gift});return {ok:true};
  }
  const potion=d.kind==='administer';
  if(p.feet>(d.spell==='Healing Word'?60:5) || potion && !p.willing)return {ok:false,reason:'target no longer in reach or willing'};
  if(potion){
    if(!m.actor.bonus || !ctx.potions.view().stacks.some(x=>x.itemId===d.item && x.held))return {ok:false,reason:'bonus or held vial unavailable'};
    const q=ctx.potions.quote({itemId:d.item,quantity:1});if(q.status!=='quoted')return {ok:false,reason:'missing current vial'};
    const paid=ctx.potions.commit(q.ticket);check(paid.status==='paid','unable to debit actual held potion');
    a.payments.push(paid.receipt);m.actor.bonus=false;
  }else check(d.kind==='cast' && e.paid,'missing actual spell payment');
  const before=target.hp,amount=potion?dice.sum(2,4)+2:Math.max(0,dice.sum(2*d.rank,d.spell==='Cure Wounds'?8:4)+m.actor.p.prime);
  target.hp=Math.min(target.p.hp,before+amount);
  if(before===0 && target.hp>0){target.stable=false;target.failures=target.successes=0;}
  a.effects.push({kind:'heal',target:p.id,before,after:target.hp,amount});return {ok:true};
}
function adapterFor(context,edition){
  return {id:'field-work',edition,sourceRef:'project:field-window-v1',testRefs:['tests/test_adventure_field.py','tests/test_adventure_field_supply.py'],propose:()=>[],
    precheck(obs,{adapterId,...d}){
      const r=proposals(context(obs.actorId)).rows.find(r=>same(r.d,d));check(r,'field action no longer declarable');
      return {channel:r.channel,duration:r.duration,payment:r.claim?{timing:'start',claim:r.claim}:null};
    },begin(e){const {a}=context(e.actorId);a.started=true;a.pending=e.actionId;a.actions.add(e.actionId);return {ok:true};},
    resolve(e){
      const ctx=context(e.actorId);if(!bound(ctx))return {ok:false,reason:'field window closed'};
      if(ctx.a.civil){
        const {adapterId,...attempt}=e.attempt;
        const {status,reason,record,effects}=ctx.civil.resolve(ctx,ctx.sense(e.actorId).civil??{},{...e,attempt});
        if(status){ctx.a.civilRefusal={status,reason};return {ok:false,reason};}
        return {ok:true,apply:true,record,effects};
      }
      return e.attempt.kind==='check'?resolveCheck(ctx,e.attempt):resolveCare(ctx,e);
    },apply(e,d){const ctx=context(e.actorId);ctx.civil.apply(ctx,d.record);}};
}
/** Referee installs adapter before assignment. No inventory or clock is
 * replaced. sense and difficulty are trusted, distinct scene authorities. */
export function fieldDesk(args){return makeDesk(args,'continuous');}
function makeDesk({party,dice,sense,difficulty=()=>null,civil:scene=null},mode){
  const binding=fieldPartyBinding(party),members=new Map(),byId=new Map(party.actors.map(m=>[m.id,m]));
  check(!enrolled.has(party) && dice instanceof Dice && typeof sense==='function' && typeof difficulty==='function','missing or duplicate field authorities');
  const civil=createFieldSupply(scene,data.civilRules);
  enrolled.add(party);let session;
  for(const m of party.actors)members.set(m.id,{m,party,byId,dice,sense,difficulty,mode,civil,inventory:binding.inventory(m.id),a:null});
  const context=id=>{const ctx=members.get(id);check(ctx,'unknown field operator');return ctx;};
  const adapter=adapterFor(context,party.edition);
  function clock(){check(session && session.now===party.clock(),'need current party clock');return session.now;}
  return Object.freeze({adapter,attach(host){
    check(!session && host instanceof AdventureSession && party.actors.every(m=>host.ownsActorIO(m.id,m.io)) &&
      host.manifest().adapters.some(a=>a.id===adapter.id && a.edition===party.edition),'use the enrolled party Session');session=host;clock();
    for(const ctx of members.values())if(hasCastingInventory(ctx.inventory))ctx.potions=bindQuantityInventory({inventory:ctx.inventory,
      actor:ctx.m.actor,session,definition:{unit:'vial',uids:[potionUid],sourceRefs:[ref('potion')]}});
    civil?.attach(host,members.values());
  },preparation(id){clock();return accessView(context(id).m,party,null);},freeze(id,options={}){
    const {event=null,choose=chooseDaily}=options;
    check(Object.keys(options).every(k=>k==='event'||k==='choose'),'preparation takes no field coordinates');
    const ctx=context(id),m=ctx.m;clock();check(!ctx.a && idle(party,id),'field already assigned or actor resting');
    if(event)check(binding.window(id)===event && event.actorId===id && event.at===clock() && event.origin==='physical-period','need current genuine completed physical rest');
    const view=accessView(m,party,event);
    if(event && view.changes)m.prepare(event,choose(copy(view)));
    binding.seal(id); // also close same-tick cantrip/Tome/RMI windows
    const ticket=Object.freeze({}),s=m.access();ctx.latest=ticket;
    tokens.set(ticket,{ctx,session,at:clock(),seq:sequence(party,id),revision:s.revision,prepared:[...s.prepared],arcanum:[...s.arcanum]});return ticket;
  }});
}
/** Actual child jobs.mjs.result. Only the referee receives finish() / audit. */
export function dispatchField(ticket,cell){
  const t=tokens.get(ticket);check(t,'freeze actual preparation before field dispatch');
  const {ctx,session}=t,{party,m}=ctx;
  check(ticket===ctx.latest && !ctx.a && session.now===party.clock() && t.at===session.now && idle(party,m.id) &&
    t.seq===sequence(party,m.id) && t.revision===m.access().revision && same(t.prepared,m.access().prepared) && same(t.arcanum,m.access().arcanum) &&
    same([...m.actor.prepared].sort(),[...t.prepared].sort()) && same([...m.actor.arcanum].sort(),[...t.arcanum].sort()),'stale field freeze');
  check(cell && Object.keys(cell).every(k=>['job','branch','locked'].includes(k)),'unexpected dispatch input');
  const {job,branch,locked=false}=cell;
  check(Number.isInteger(job) && job>=0 && job<17 && [0,1].includes(branch) && typeof locked==='boolean' && (!locked || job<6),'unknown field cell');
  const tier=tierOf(m.actor.p.level),index=(job*2+branch)*4+tier-1,[i,c,l,prompt]=data.prompts[index];
  check(i===job && c===branch && l===tier,'changed field index');tokens.delete(ticket);
  const coordinate={job,branch,tier,level:m.actor.p.level,locked,kind:kinds[job]};
  const a={seq:t.seq,revision:t.revision,prepared:t.prepared,arcanum:t.arcanum,kind:kinds[job],locked,
    civil:ctx.civil?.applies(coordinate)??false,started:false,pending:null,actions:new Set(),effects:[],payments:[]};ctx.a=a;
  const before=resources(m),first=session.audit().length;
  function committed(){
    const events=session.audit().slice(first).filter(e=>a.actions.has(e.actionId));
    if(a.pending && events.some(e=>e.actionId===a.pending && terminal.has(e.type)))a.pending=null;
    return events;
  }
  function view(){check(ctx.a===a,'closed field assignment');if(a.pending)committed();const {own,observed,rows}=proposals(ctx);
    return {goal:data.families[job][0],own,observed,attempts:rows.map(r=>r.d)};}
  function act(d){check(view().attempts.some(x=>same(d,x)),'not a visible field declaration');
    const [q]=session.quotes(m.id,{adapterId:'field-work',...d});check(q,'no current payment');a.actions.add(session.start(q));return true;}
  const control=Object.freeze({view,act,step(){const d=chooseField(view());return d?act(d):false;}});
  return Object.freeze({control,finish(){check(ctx.a===a,'closed field assignment');
    const events=committed();check(!a.pending,'field action still in progress');
    const outcome=a.civil?ctx.civil.outcome(ctx):civilKind(coordinate)?{status:'missing-premise',reason:'civil fragment not bound'}:null;
    ctx.a=null;
    return copy({mode:ctx.mode,cell:coordinate,projectRef:promptPath+'#/'+index,prompt,
      before,after:resources(m),effects:a.effects,payments:[...a.payments,...events.filter(e=>e.type==='payment' && e.accepted).map(e=>e.payment.cost)],events,
      ...(outcome?{outcome}:{}),rankEligible:false,score:null,gap:a.civil?'Bound civil fragment only; other approaches and the full scene are unbound.':
        'Local action only; remaining duty, target, movement and delivery semantics unbound.'});
  }});
}
// A distinct controlled experiment. Fixed pre-assignment injury and local
// budget. No continuous party, inventory, receipt, target or RNG accepted.
export function openFieldDiagnostic(pick){
  check(typeof pick==='string','explicit diagnostic pick required');let session;
  const clock=()=>session?.now??0,dice=new Dice(174),id='operator',sourceRef='fixture:isolated-local-budget';
  const inv=createCastingInventory({actors:[{id,hands:2,canSpeak:true,sourceRef}],items:[],clock,locate:()=> 'station',withinReach:()=>false,accepts:()=>false});
  const party=openParty({members:[{id,pick,inventory:inv.forActor(id),lastLongRestFinished:null}],clock,dice,createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const m=party.actors[0],original=m.actor.slots.slice(),left=original.slice(),high=left.findLastIndex(n=>n>0);
  m.actor.slots.fill(0);
  if(high>=0){m.actor.slots[high]++;left[high]--;const low=left.slice(0,3).findLastIndex(n=>n>0);if(low>=0)m.actor.slots[low]++;}
  m.actor.hit(Math.min(5,m.actor.hp-1),dice);
  const desk=makeDesk({party,dice,sense:()=>({people:[{id,feet:0,visible:true,clear:true,willing:true,wounded:m.actor.hp<m.actor.p.hp}],work:[]})},'isolated-local-budget');
  session=new AdventureSession({actors:[{id,identity:m.identity,io:m.io,zone:'station'}],sourceSnapshot:party.sourceSnapshot,
    zones:[{id:'station',sourceRef}],geometry:{sense:()=>({})},knowledgeView:()=>[],adapters:[desk.adapter]});
  inv.bindSession(session);desk.attach(session);const token=desk.freeze(id);
  return Object.freeze({original,budget:m.actor.slots.slice(),run(cell){const f=dispatchField(token,cell);f.control.step();session.advanceTo(6);return f.finish();}});
}
