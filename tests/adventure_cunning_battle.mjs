import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir]=process.argv.slice(2),load=name=>import(pathToFileURL(dir+'/adventure/'+name+'.mjs'));
const [{openPartyBattle},{createCastingInventory}]=await Promise.all([load('party_battle'),load('casting_inventory')]);
const ids=['Wizard','Cleric','Warlock','Rogue'],ref='fixture:common-party-cunning';
let h;const clock=()=>h?.session.now??0;
const inventory=createCastingInventory({clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>false,
  actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:id!=='Wizard',sourceRef:ref})),
  items:ids.map(id=>({id:'pouch:'+id,kind:'component-pouch',holder:id,sourceRef:ref+'#explicit-pouch'}))});
let members;
const payment={id:'spell-payment-only',edition:ref,sourceRef:ref,testRefs:['tests/adventure_cunning_battle.mjs'],propose:()=>[],
  precheck(o,d){const m=members.get(o.actorId),claim={spell:d.spell,grantId:d.grantId,route:'slot',rank:d.rank};
    const q=m.io.enumerate({claim},m.io.snapshot()).find(q=>q.cost.rank===d.rank);
    assert(q&&q.cost.duration===6&&['main','bonus'].includes(q.cost.channel));
    return {channel:q.cost.channel,duration:6,payment:{timing:'start',claim}};
  },begin:()=>({ok:true}),resolve:()=>({ok:true})};
h=openPartyBattle({seed:31,members:ids.map(id=>({id,pick:`${id}:11:0:0:0:0`,zone:'camp',inventory:inventory.forActor(id),
  lastLongRestFinished:null,...(id==='Warlock'?{cunningHistory:{usedSinceLastLongRest:false,sourceRef:ref+'#initial-use'}}:{})})),
  scene:{zones:[{id:'camp',sourceRef:ref}],adapters:[payment],briefing:{place:'quiet post-encounter camp'},geometry:{sense:()=>({at:'camp'})}}});
inventory.bindSession(h.session);members=new Map(h.party.actors.map(m=>[m.id,m]));
const w=members.get('Warlock'),actor=w.actor,io=w.io,others=h.party.actors.filter(m=>m!==w).map(m=>({m,snapshot:m.io.snapshot()}));
assert(h.session.view(w.id).attempts.some(a=>a.adapterId==='magical-cunning:Warlock'),
  'common source Session discovers the actual feature without a custom recovery episode');
assert(h.coverage.featureGaps.some(g=>g.actorId===w.id&&g.resource==='Magical Cunning'&&g.reason.includes('one-minute rite')));
h.session.scheduleOwnTurn({actorId:w.id,at:0,sourceRef:ref+'#actual-payment-window'});h.session.advanceTo(0);
const chosen=w.sourceInventory.flatMap(g=>g.grantId&&g.families?.includes('slot')?
  w.io.enumerate({claim:{spell:g.resource,grantId:g.grantId,route:'slot'}},w.io.snapshot())
    .filter(q=>q.cost.duration===6&&['main','bonus'].includes(q.cost.channel))
    .map(q=>({spell:g.resource,grantId:g.grantId,route:'slot',rank:q.cost.rank})):[])[0];
assert(chosen);const quote=h.session.quotes(w.id,{adapterId:payment.id,...chosen})[0];
assert(quote);h.session.start(quote);h.session.advanceTo(6);assert.equal(actor.slots[4],2);
const rite=h.session.quotes(w.id,{adapterId:'magical-cunning:Warlock'})[0];assert(rite);
h.session.start(rite);assert.equal(h.session.permitsRest(w.id),false);
assert.throws(()=>h.party.rests.begin(w.id,'short'),/overlaps|overlap/);
h.session.advanceTo(66);assert.equal(actor.slots[4],3);assert.equal(w.magicalCunning.view().usage,'used');
assert.equal(w.actor,actor);assert.equal(w.io,io);assert.equal(h.session.assessment().executionFaults.length,0);
for(const x of others)assert.deepEqual(x.m.io.snapshot(),x.snapshot,'another original party member is unchanged');
h.party.rests.begin(w.id,'long');h.session.advanceTo(66+28800);
const recovered=h.party.rests.apply(h.party.rests.finish(w.id).recovery);
assert.equal(recovered.status,'applied');assert.equal(w.magicalCunning.view().usage,'ready');
assert(h.session.view(w.id).attempts.some(a=>a.adapterId==='magical-cunning:Warlock'));
console.log('Common original Party/Session: actual slot payment, discovered one-minute recovery, busy rest guard, unchanged companions and true Long Rest refresh passed.');
