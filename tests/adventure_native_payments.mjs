import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,which]=process.argv.slice(2),mod=n=>import(pathToFileURL(dir+'/adventure/'+n+'.mjs'));
const {loadEdition,openSelected}=await mod('native_source'),{Dice,Actor}=await mod('native');
const E=loadEdition(),I=E.index;
const [cls,level]={plane:['Cleric',17],commune:['Cleric',10],grand:['Cleric',20],'grand-cooling':['Cleric',20],book:['Wizard',9],arcanum:['Warlock',17],wish:['Wizard',17]}[which];
const pick=`${cls}:${level}:0:0:0:0`,sel=E.packet.selections[pick],p=sel.profile;
const grants=[],dice=new Dice(834),id='traveller',source=I.feature(cls,cls==='Warlock'?'Pact Magic':'Spellcasting',1);
function grant(n,route,ref,acquisition,extra={}){
  assert.ok(ref,n+': missing rule print');const g={id:JSON.stringify([n,route,ref.sourceId]),resource:n,route,sourceRef:ref,acquisition,...extra};
  const old=grants.find(x=>x.id===g.id);if(old)return old;grants.push(g);return g;
}
const represented=new Set([...p.releasable.filter(n=>p.known.includes(n)),...p.longBook].filter(n=>I.print(n) && sel.world.spells[n]?.level>0));
const ordinary=n=>grant(n,'prepared',source,cls==='Cleric'?'class-list':'acquired');
for(const n of represented)ordinary(n);
let target,g,bookHeld=true,fork=false,speech=true,freeHand=true,revision=0,now=0,materialStock=1;
const direct=(n,ref)=>grant(n,'direct',ref,'acquired');
if(which==='plane'){target='Plane Shift';assert.ok(represented.has(target));g=ordinary(target);}
if(which==='commune'){target='Commune';ordinary(target);g=direct(target,I.feature(cls,'Divine Intervention',10));}
if(which.startsWith('grand')){target='Plane Shift';g=direct(target,I.feature(cls,'Greater Divine Intervention',20));}
if(which==='book'){
  const candidates=[...represented].filter(n=>I.describe(I.print(n),'ritual')?.rules.ritual && sel.world.spells[n].ritual);
  target=candidates.find(n=>!p.known.includes(n))??candidates[0];assert.ok(target,'source selection needs a represented ritual');
  g=grant(target,'book-ritual',I.feature(cls,'Ritual Adept',1),'acquired',{book:'longBook'});
}
if(which==='arcanum'){
  target=p.arcanum.find(n=>I.print(n) && I.describe(I.print(n),'arcanum')?.rules.baseTime.unit==='action');assert.ok(target,'missing selected castable arcanum');
  g=direct(target,I.feature('Warlock','Mystic Arcanum',11));
}
if(which==='wish'){
  // No default Wish acquisition. If this particular source choice didn't buy
  // Wish, check the negative path rather than modifying the native profile.
  target='Plane Shift';g=direct(target,I.print('Wish'));
}
const inventory={read:()=>({revision,canSpeak:speech,freeHand,materialStock,held:[...(fork?['attuned-fork']:[]),...(bookHeld?['personal-spellbook']:[])]}),
  readableBook:owner=>owner===id && bookHeld,
  allows(n,c,verified){assert.ok(grants.some(x=>x.id===verified.id));
    if(c.verbal&&!speech || c.somatic&&!freeHand)return false;
    // The arcanum fixture explicitly carries one set of its actual source
    // components, including the required value. This is no material waiver.
    return c.materials.every(m=>which==='arcanum'?materialStock>0:n==='Plane Shift'?fork && freeHand && m.minCp===25000 && !m.focusOrPouchAllowed && m.text.includes('attuned'):
      which==='book' && freeHand && bookHeld && m.focusOrPouchAllowed);
  },spend(req,payActor){
    if(req.expectedRevision!==revision||!this.allows(req.spell,req.components,req.grant))return false;
    if(!payActor())return false;
    if(req.components.materials.some(m=>m.consumed)){materialStock--;revision++;}
    return true;
  }};
const H=openSelected({edition:E,pick,actorId:id,grants,inventory,clock:()=>now,dice,lastLongRestFinished:null,
  interventionHistory:which.startsWith('grand')?{remainingLongRests:which==='grand-cooling'?2:0,evidence:'fixture:explicit-initial-history'}:null});
assert.ok(H.actor instanceof Actor);assert.deepEqual(H.actor.slots,p.slots);
const io=H.io,req=(route,gg=g)=>({claim:{spell:gg.resource,grantId:gg.id,route}});
function quotes(r){const before=io.snapshot(),offers=io.enumerate(r,before);assert.deepEqual(io.snapshot(),before,'quote mutated live state');return offers;}
function ticket(q){return {...q,expectedVersion:io.snapshot().version};}
function pay(r,q){assert.ok(q,JSON.stringify([...H.gaps]));const t=ticket(q);assert.equal(io.commit(r,t),true);assert.equal(io.commit(r,t),false);}
let last=null;
function rest(kind){if(kind==='long'&&last!==null)now=Math.max(now,last+57600);H.rest.begin(kind);assert.equal(H.rest.finish().status,'unfinished');now+=kind==='long'?28800:3600;
  const result=H.rest.finish();assert.equal(result.status,'applied');if(kind==='long')last=now;return result.event;}
function prepare(n){if(H.access.ordinaryPrepared.includes(n))return;H.replace(rest('long'),H.access.ordinaryPrepared[0],n);assert.ok(H.actor.prepared.has(n));}
assert.deepEqual(quotes({claim:{spell:target,route:'slot',grantId:'declaration-invented',authorized:true}}),[]);
if(which==='plane'){
  prepare(target);const r=req('slot');assert.deepEqual(quotes(r),[],'grant is not a material waiver');fork=true;revision++;
  const qs=quotes(r);assert.deepEqual(qs.map(q=>q.cost.slotRank),p.slots.flatMap((n,i)=>i>=6&&n>0?[i+1]:[]));
  assert.equal(qs[0].cost.duration,6);assert.equal(qs[0].cost.cast.components.materials[0].minCp,25000);
  const stale=ticket(qs[0]);fork=false;revision++;assert.equal(io.commit(r,stale),false);fork=true;revision++;
  const before=H.actor.slots.slice();pay(r,quotes(r)[0]);assert.deepEqual(H.actor.slots,before.map((n,i)=>n-Number(i===6)));
  assert.deepEqual(quotes(r),[]);assert.ok(fork,'non-consumed fork stays in custody');rest('long');assert.deepEqual(H.actor.slots,before);
}else if(which==='commune'){
  prepare(target);const slots=H.actor.slots.slice(),r=req('intervention');
  // Even a prepared, slot-payable Commune has a separate DI path. No
  // incense in this inventory; a client cannot waive it for an ordinary cast.
  assert.deepEqual(quotes({...req('slot',ordinary(target)),grant:{authorized:true}}),[]);
  assert.deepEqual(quotes(req('ritual',ordinary(target))),[]);
  freeHand=false;revision++;assert.deepEqual(quotes(r),[]);freeHand=true;revision++;
  const [q]=quotes(r);assert.ok(q);assert.deepEqual(q.cost.cast.components,{verbal:true,somatic:true,materials:[]});assert.equal(q.cost.cast.timing.base.unit,'action');assert.equal(q.cost.duration,6);
  // Native default precedence with material available is slot, not DI.
  assert.equal(H.actor.can(target,5,{material:true})[0],'slot');pay(r,q);assert.deepEqual(H.actor.slots,slots);assert.equal(H.actor.di,false);
  assert.deepEqual(quotes(r),[]);rest('short');assert.deepEqual(quotes(r),[]);rest('long');assert.equal(quotes(r).length,1);
}else if(which==='grand-cooling'){
  const r=req('grand');assert.deepEqual(quotes(r),[]);assert.equal(H.actor.di,false);
  rest('long');assert.equal(io.snapshot().state.diLongRests,1);assert.equal(H.actor.di,false);
  rest('long');assert.equal(io.snapshot().state.diLongRests,0);assert.equal(H.actor.di,true);assert.equal(quotes(r).length,1);
}else if(which==='grand'){
  const r=req('grand'),rs=H.actor.slots.slice(),[q]=quotes(r);assert.ok(q);assert.equal(q.cost.cast.components.verbal,true);assert.deepEqual(q.cost.cast.components.materials,[]);
  pay(r,q);const count=io.snapshot().state.diLongRests;assert.ok(count>=2&&count<=8);assert.deepEqual(H.actor.slots,rs);
  H.rest.begin('long');now+=3600;const short=H.rest.interrupt({kind:'initiative',sourceRef:'test:initiative'});assert.equal(short.event.kind,'short-rest');H.rest.abandon();
  assert.equal(io.snapshot().state.diLongRests,count);
  for(let left=count;left>0;left--){assert.deepEqual(quotes(r),[]);rest('long');assert.equal(io.snapshot().state.diLongRests,left-1);assert.equal(!!H.actor.di,left===1);}
  assert.equal(quotes(r).length,1);
}else if(which==='book'){
  if(H.actor.prepared.has(target)){
    const other=[...represented].find(n=>!H.actor.prepared.has(n));assert.ok(other);H.replace(rest('short'),target,other);
  }
  const r=req('ritual');assert.ok(!H.actor.prepared.has(target));assert.deepEqual(quotes(req('slot',ordinary(target))),[]);
  bookHeld=false;revision++;assert.deepEqual(quotes(r),[]);bookHeld=true;revision++;
  const [q]=quotes(r);assert.ok(q);assert.equal(q.cost.cast.timing.extraSeconds,600);assert.ok(q.cost.duration>=606 && q.cost.cast.timing.requiresCastingConcentration);
  const slots=H.actor.slots.slice();pay(r,q);assert.deepEqual(H.actor.slots,slots);prepare(target);assert.ok(H.actor.prepared.has(target));
}else if(which==='arcanum'){
  const r=req('arcanum'),slots=H.actor.slots.slice();pay(r,quotes(r)[0]);assert.ok(H.actor.used.has(target));assert.deepEqual(H.actor.slots,slots);
  const consumed=I.describe(I.print(target),'arcanum').components.materials.some(m=>m.consumed);
  assert.equal(materialStock,consumed?0:1);
  rest('short');assert.deepEqual(quotes(r),[]);rest('long');assert.equal(H.actor.used.has(target),false);
  if(consumed){assert.deepEqual(quotes(r),[]);materialStock=1;revision++;} // separate explicit resupply; not rest recovery
  assert.equal(quotes(r).length,1);
}else{
  const r=req('wish');if(!represented.has('Wish')){assert.deepEqual(quotes(r),[]);assert.ok([...H.gaps].some(x=>x.includes('prepared Wish payment')));}
  else{prepare('Wish');speech=false;revision++;assert.deepEqual(quotes(r),[]);speech=true;revision++;freeHand=false;revision++;
    const slots=H.actor.slots.slice(),[q]=quotes(r);assert.equal(q.cost.slotRank,9);assert.deepEqual(q.cost.cast.components,{verbal:true,somatic:false,materials:[]});pay(r,q);
    assert.deepEqual(H.actor.slots,slots.map((v,i)=>v-Number(i===8)));}
}
