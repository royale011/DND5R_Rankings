import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const root=process.argv[2], load=n=>import(pathToFileURL(join(root,'adventure',n+'.mjs')));
const [{openParty},{Actor,Dice},{createCastingInventory},info]=await Promise.all(
  ['party_source','native','casting_inventory','information'].map(load));
const packet=JSON.parse(readFileSync(join(root,'packet.json')));
assert.equal(packet.edition,'adventure-party-expansion-v1');
const clock=()=>0, picks=Object.keys(packet.selections), ids=picks.map((_,i)=>`seat-${i}`);
const inv=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:'test:expansion'})),
  items:[],clock,locate:()=> 'archive',withinReach:()=>true,accepts:()=>false});
const members=picks.map((pick,i)=>({id:ids[i],pick,inventory:inv.forActor(ids[i]),lastLongRestFinished:null}));
const options={members,clock,dice:new Dice(55111),createInformationState:info.createInformationState,
  bindInformation:state=>info.createInformationResolver({state,adapters:{now:clock}})};
const party=openParty(options), gaps=[...party.gaps].map(s=>JSON.parse(s));
assert.equal(party.edition,root.split('/').at(-1));
assert.equal(party.actors.length,picks.length);
assert.equal(party.attestSources().rankEligible,false);
for(const [i,m] of party.actors.entries()){
  const sel=packet.selections[picks[i]], state=m.io.snapshot().state;
  assert.ok(m.actor instanceof Actor);
  assert.equal(m.identity,sel.identity);
  assert.equal(m.selection,sel.sourceId);
  assert.equal(m.actor.p.cls,sel.profile.cls);
  assert.equal(m.actor.p.short??'',sel.profile.short??'');
  assert.equal(state.speed,sel.profile.speed);
  assert.equal(state.level,sel.level);
  if(!sel.expansion){
    assert.equal(m.subclass,undefined);
    assert.ok(['Fighter','Rogue'].includes(m.identity));
    if(m.identity==='Fighter')assert.ok(m.martial.resources().some(r=>r.resource==='Second Wind'));
    continue;
  }
  assert.equal(m.subclass.activeSubclassLevel,sel.level);
  assert.equal(m.familyWeight,sel.familyWeight);
  assert.deepEqual(m.access().grants,[]);
  assert.deepEqual(state.slots,[]);
  assert.deepEqual(m.io.enumerate({actorId:m.id,claim:{spell:'Comprehend Languages',route:'slot',rank:1}},m.io.snapshot()),[]);
  assert.equal(m.io.commit({actorId:m.id}),false);
  assert.throws(()=>m.io.plan({spell:'Comprehend Languages'}),/no spell route/);
  assert.throws(()=>party.rests.begin(m.id,'short'),/no rest recovery binding/);
  if(m.identity==='Fighter/Battle Master/XPHB')assert.ok(m.actor.maneuver>0);
  if(m.identity==='Rogue/Soulknife/XPHB')assert.equal(m.actor.psi,2*m.actor.p.pb);
  for(const {ref,level,parentRef} of sel.subclass.features){
    assert.ok(m.sourceInventory.some(r=>r.sourceRef.sourceId===ref.sourceId&&r.handler===null&&
      r.acquisition.level===level&&r.acquisition.parentRef.sourceId===parentRef.sourceId));
    assert.ok(gaps.some(g=>g.actorId===m.id&&g.sourceRef?.sourceId===ref.sourceId&&/unimplemented subclass/.test(g.reason)));
  }
}
assert.throws(()=>openParty({...options,members:[{...members[0],pick:'Fighter/Eldritch Knight/XPHB:7:0:0:0:0'}]}),/missing selection/);
assert.throws(()=>openParty({...options,members:[{...members[0],grants:[]}]}),/foreign grant input/);
