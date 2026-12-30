import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {AdventureSession} from '../strength/adventure/session.mjs';
const [dir,...picks]=JSON.parse(readFileSync(process.argv[2]));
const load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty}=await load('party_source'),{Actor,Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
let now=0,revision=0,held=true,components=true;
let sharedState;
const party=openParty({clock:()=>now,dice:new Dice(924),members:picks.map(pick=>({id:pick.split(':')[0],pick,lastLongRestFinished:null,
  inventory:{read:()=>({revision,canSpeak:true,held,components}),readableBook:()=>held,
    allows:(_n,c)=>components || !c.materials.length,spend:(req,pay)=>req.expectedRevision===revision && components && pay() && !!++revision}})),
  createInformationState,bindInformation:state=>{
    sharedState=state;
    return createInformationResolver({state,adapters:{now:()=>now}});
  }});
const [w,k,c]=party.actors;
const revisionBefore=w.io.snapshot();revision++;
assert.deepEqual(w.io.snapshot().state,revisionBefore.state,'a private custody revision is not player information');
assert.notEqual(w.io.snapshot().version,revisionBefore.version,'private revisions still invalidate old quotes');
assert.equal(w.io.snapshot().state.inventory.revision,undefined);
assert.equal(sharedState,party.informationState);
assert.equal(party.attestSources().complete,false);
for(const a of party.actors){assert.ok(a.actor instanceof Actor);assert.equal(a.actor.w,c.actor.w);assert.deepEqual([...a.actor.prepared].sort(),[...a.access().prepared].sort());}
const rows=(a,b)=>a.sourceInventory.filter(x=>x.basis===b && x.families?.length);
assert.ok(rows(k,'paid-selection').some(x=>k.access().fixedPrepared.includes(x.resource)));
const feat=party.actors.flatMap(a=>rows(a,'evocation-adept-always').map(x=>[a,x]));assert.ok(feat.length);
for(const [a,x] of feat){assert.equal(x.ruleRef.path,'5etools-src/data/feats.json');assert.equal(x.ruleRef.name,'Evocation Adept');assert.ok(a.access().alwaysPrepared.includes(x.resource));assert.ok(!a.access().ordinaryPrepared.includes(x.resource));
  if(a===w && !rows(w,'spellbook').some(g=>g.resource===x.resource))assert.ok(!w.access().longBook.includes(x.resource));}
const req=(g,route)=>({claim:{spell:g.resource,grantId:g.grantId,route}});
function quotes(a,r){const before=a.io.snapshot(),qs=a.io.enumerate(r,before);assert.deepEqual(before,a.io.snapshot());return qs.map(q=>({...q,expectedVersion:before.version}));}
function payable(a,group,route){for(const g of group){const r=req(g,route),qs=quotes(a,r);if(qs.length)return [r,qs[0]];}assert.fail('missing actual payable '+route+' for '+a.id);}
const [fr,fq]=feat.map(([a,x])=>[req(x,'slot'),quotes(a,req(x,'slot'))[0]]).find(([,q])=>q)??[];assert.ok(fr && fq);
const book=rows(w,'wizard-ritual');assert.ok(book.length);
const [br]=payable(w,book,'ritual');held=false;revision++;assert.deepEqual(quotes(w,br),[]);held=true;revision++;
const [cr,cq]=payable(c,rows(c,'class-list'),'slot');assert.deepEqual(quotes(w,cr),[]);
const [kr,kq]=payable(k,rows(k,'paid-selection'),'slot');
const alt=c.sourceInventory.filter(x=>x.grantId!==cr.claim.grantId && x.families?.includes('slot')).map(g=>{const r=req(g,'slot');return [r,quotes(c,r).find(q=>q.cost.slotRank===cq.cost.slotRank)];}).find(([,q])=>q);assert.ok(alt,'another spell competing for the same rank');
// Positive HP does not grant actions while Incapacitated. Both normalized
// native condition fields must reach IO snapshots, payment and Session menus.
for(const owner of [c.actor,c.actor.special]){
  const before=c.io.snapshot(),old=quotes(c,cr)[0];assert.ok(old);assert.ok(c.actor.hp>0);
  owner.incapacitated=true;
  assert.equal(c.io.snapshot().state.incapacitated,true);
  assert.deepEqual(quotes(c,cr),[]);assert.equal(c.io.commit(cr,old),false);
  let resolved=0;
  const s=new AdventureSession({sourceSnapshot:party.sourceSnapshot,
    actors:[{id:c.id,identity:c.identity,zone:'room',io:c.io}],zones:[{id:'room',sourceRef:'test:incapacitated-action'}],
    geometry:{sense:()=>({})},knowledgeView:()=>[],adapters:[{id:'work',edition:party.edition,sourceRef:'XPHB:Incapacitated',
      testRefs:['tests/adventure_party_source.mjs'],propose:()=>[{}],precheck:()=>({channel:'main',duration:6,payment:null}),
      begin:()=>({ok:true}),resolve:()=>{resolved++;return {ok:true};}}]});
  s.advanceTo(now);assert.equal(s.now,party.clock());
  assert.deepEqual(s.view(c.id).attempts,[]);assert.throws(()=>s.quotes(c.id,{adapterId:'work'}),/incapacitated/);
  delete owner.incapacitated;assert.deepEqual(c.io.snapshot(),before);
  const [ticket]=s.quotes(c.id,{adapterId:'work'});s.start(ticket);
  owner.incapacitated=true;now+=6;s.advanceTo(now);assert.equal(s.now,party.clock());assert.equal(resolved,0);
  assert.ok(s.audit().some(e=>e.type==='interruption'&&e.reason.includes('incapacitated')));
  delete owner.incapacitated;assert.deepEqual(c.io.snapshot(),before);
}
const initial=c.actor.slots.slice(),initialK=k.actor.slots.slice();assert.equal(c.io.commit(cr,cq),true);assert.equal(c.io.commit(...alt),false);assert.equal(c.actor.slots[cq.cost.slotRank-1],initial[cq.cost.slotRank-1]-1);
// Requote: shared component custody can independently have changed revision.
assert.equal(k.io.commit(kr,quotes(k,kr)[0]),true);assert.equal(k.actor.slots[kq.cost.slotRank-1],initialK[kq.cost.slotRank-1]-1);
const refs=party.actors.map(x=>x.actor),rest=party.rests;
rest.begin(c.id,'long');rest.begin(k.id,'short');now+=3600;
const short=rest.apply(rest.finish(k.id).recovery);assert.equal(short.event.kind,'short-rest');assert.deepEqual(k.actor.slots,initialK);assert.notDeepEqual(c.actor.slots,initial);assert.equal(party.information.acceptRecovery(short.event).status,'rejected');
now+=7*3600;const handle=rest.finish(c.id).recovery,e=rest.apply(handle).event;assert.throws(()=>rest.apply(handle));assert.equal(e.actorId,c.id);assert.deepEqual(c.actor.slots,initial);assert.equal(party.information.acceptRecovery(e).status,'rejected');assert.equal(party.information.acceptRecovery({...e}).status,'rejected');assert.throws(()=>rest.consume(e,'recovery-observers'));
const old=c.access().ordinaryPrepared,other=rows(c,'class-list').find(x=>!c.access().prepared.includes(x.resource));assert.ok(other);
assert.throws(()=>c.prepare({...e},old));assert.throws(()=>w.prepare(e,w.access().ordinaryPrepared));
c.prepare(e,[...old.slice(1),other.resource]);assert.ok(c.actor.prepared.has(other.resource));assert.throws(()=>c.prepare(e,old));
for(const [i,a] of party.actors.entries())assert.equal(a.actor,refs[i]);
