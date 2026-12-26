// A narrowly scoped, native same-turn use. No damage, spell, attack,
// passive effect, extension, or exertion while resting is simulated here.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';

const dir=process.argv[2];
const load=name=>import(pathToFileURL(resolve(dir,'adventure/'+name+'.mjs')));
const {openParty}=await load('party_source');
const {Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
const packet=JSON.parse(readFileSync(resolve(dir,'packet.json')));

function exercise(pick){
  const source=packet.selections[pick];
  const innate=source.classFeatures.find(f=>f.name==='Primal Knowledge');
  assert.ok(innate&&source.identity==='Barbarian'&&source.level===10);
  let active=null,at=0,revision=0,heavy=false;
  const inv={read:()=>({revision,wearingHeavyArmor:heavy}),allows:()=>false};
  const party=openParty({members:[{pick,id:'lead',inventory:inv,lastLongRestFinished:0}],
    clock:()=>at,dice:new Dice(723037),createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:()=>at}}),
    currentTurn:actor=>active?.actor===actor?active:null});
  const [member]=party.actors,{actor,io}=member;
  assert.equal(member.selection,source.sourceId);
  assert.ok(member.sourceInventory.some(x=>x.sourceRef.sourceId===innate.sourceId));
  const ability=member.martial.resources().find(r=>r.resource==='Rage');
  assert.ok(ability.maximum===4&&ability.current===4&&ability.counter==='rages'&&ability.use.channel==='bonus');
  assert.ok(ability.actionRef.name==='Bonus Action'&&ability.featureRef.pointer==='/classFeature/25');
  const stamps=new WeakSet();
  function offer(){
    const {state,version}=io.snapshot();
    if(!active||active.actor!==actor||active.paid||state.inventory.wearingHeavyArmor!==false||
       !state.bonus||state.incapacitated||state.rageOn||state.con||party.rests.state(member.id).active||
       !Number.isSafeInteger(state.resources.rages)||state.resources.rages<1||
       state.resources.rages>ability.maximum)return null;
    const proposal=Object.freeze({active,at,version});
    stamps.add(proposal);
    return proposal;
  }
  function use(q){
    if(!stamps.delete(q)||q.active!==active||q.at!==at||offer()?.version!==q.version)return false;
    actor.rages--;actor.bonus=false;actor.rageOn=true;active.paid=true;
    return true;
  }
  function begin(){
    assert.equal(active,null);
    assert.equal(party.rests.state(member.id).active,null);
    actor.round();
    active={actor,paid:false};
  }
  function finish(){active=null;at+=6;}
  assert.equal(offer(),null);
  begin();
  const stale=offer();
  heavy=true;revision++;
  assert.equal(use(stale),false);
  assert.equal(offer(),null);
  heavy=false;revision++;
  const later=offer();
  finish();
  begin();
  assert.equal(use(later),false);
  const receipts=[];
  for(let n=4;n>0;n--){
    const state=io.snapshot().state;
    assert.ok(state.bonus&&!state.rageOn&&state.resources.rages===n);
    const q=offer();
    assert.ok(q&&use(q));
    assert.ok(!use(q)&&!offer());
    const after=io.snapshot().state;
    assert.ok(after.rageOn&&!after.bonus&&after.resources.rages===n-1);
    // One check can now use Strength. No claim to have spent the same
    // main action on more than one test. Compare possible assignments later.
    receipts.push([at,n,n-1]);
    finish();
    begin();
    assert.ok(actor.rageOn&&offer()===null);
    // No attack, forced save or active extension in this second turn.
    actor.rageOn=false;
    finish();
    begin();
  }
  assert.equal(offer(),null);
  finish();
  const {rests}=party;
  rests.begin(member.id,'short');
  at+=3599;
  assert.equal(rests.finish(member.id).status,'unfinished');
  assert.equal(actor.rages,0);
  at++;
  const done=rests.apply(rests.finish(member.id).recovery);
  assert.equal(done.status,'applied');
  assert.equal(actor.rages,1);
  assert.equal(done.event.kind,'short-rest');
  return {pick,receipts,refresh:done.event.recoveryEvidence.resources.find(x=>x.resource==='Rage'),
    source:ability.featureRef.sourceId,knowledge:innate.sourceId,rankEligible:false};
}

console.log(JSON.stringify(Object.keys(packet.selections).sort().map(exercise)));
