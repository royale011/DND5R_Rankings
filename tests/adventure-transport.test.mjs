import {test} from 'node:test';
import assert from 'node:assert/strict';
import {AdventureSession} from '../strength/adventure/session.mjs';
import {planeShiftAdapter,reception} from '../strength/adventure/transport.mjs';

// Synthetic slot ledger; real source/native Actor integration is separately
// required before this handler can supply a published character measurement.
function scenario(casts=3,{rejectLanding=false}={}){
  let remaining=casts,revision=0,session;
  const sourceRef={name:'Plane Shift',level:7,sourceId:'XPHB:Plane Shift'};
  const io={snapshot:()=>({version:revision,state:{hp:10,dead:false,remaining}}),
    enumerate:()=>remaining?[{path:'slot',cost:{spell:'Plane Shift',slot:7}}]:[],
    commit:(_,q)=>{if(q.expectedVersion!==revision||!remaining)return false;remaining--;revision++;return true;}};
  const people=Array.from({length:24},(_,i)=>'p'+i),zone=id=>({id,sourceRef:'authored:evacuation'});
  const adapter=planeShiftAdapter({sourceRef,edition:'fixture',testRefs:['tests/adventure-transport.test.mjs'],
    casting:{plan:()=>({channel:'main',duration:6,payment:{timing:'start',claim:{spell:'Plane Shift'}}})},
    world:{publicOffers:()=>[],knownDestination:(_,d)=>['origin','arrival'].includes(d),
      plane:z=>z==='origin'?'Material':'Other',linked:()=>({ok:true,sourceRef:'authored:circle'}),
      willing:()=>({ok:true,sourceRef:'authored:consent'}),
      destination:(_,d)=>({ok:!rejectLanding,zone:d,sourceRef:'authored:known-sigil'})}});
  session=new AdventureSession({actors:[{id:'caster',zone:'origin',identity:{},io}],
    entities:[...people.map(id=>({id,kind:'passenger',zone:'origin'})),{id:'fork',kind:'item',holder:'caster'}],
    zones:['origin','arrival'].map(zone),adapters:[adapter],sourceSnapshot:'authored:evacuation',briefing:{},
    knowledgeView:()=>[],geometry:{sense:({actorId,positions})=>({at:positions.find(p=>p.id===actorId).at})}});
  function cast(passengers,destination){
    const [q]=session.quotes('caster',{adapterId:adapter.id,passengers,destination});
    if(!q)return false;session.start(q);session.advanceTo(session.now+6);return true;
  }
  const outcome=()=>reception({expected:people,positions:people.map(id=>session.position(id)),receives:p=>p.at==='arrival'});
  return {session,people,cast,outcome,remaining:()=>remaining};
}

test('three paid casts carry sixteen different people; no compulsory final return',()=>{
  const s=scenario(3);s.cast(s.people.slice(0,8),'arrival');s.cast([],'origin');s.cast(s.people.slice(8,16),'arrival');
  assert.equal(s.outcome().delivered.length,16);assert.equal(s.remaining(),0);
  assert.equal(s.session.position('caster').at,'arrival');assert.equal(s.session.position('fork').at,'arrival');
  assert.equal(s.session.audit().filter(e=>e.type==='payment'&&e.accepted).length,3);
});

test('fourth and fifth casts retain value when people remain and resources exist',()=>{
  const s=scenario(5);
  for(let trip=0;trip<3;trip++){
    if(trip)s.cast([],'origin');s.cast(s.people.slice(trip*8,trip*8+8),'arrival');
  }
  assert.equal(s.outcome().value,1);assert.equal(s.remaining(),0);assert.equal(s.session.now,30);
});

test('full capacity, location and actual destination are checked at execution',()=>{
  const s=scenario(3);
  assert.throws(()=>s.cast(s.people.slice(0,9),'arrival'),/passengers/);assert.equal(s.remaining(),3);
  s.cast(s.people.slice(0,8),'arrival');
  s.cast(s.people.slice(8,16),'origin'); // The intended passengers are on the other plane.
  assert.equal(s.outcome().delivered.length,8);assert.equal(s.remaining(),1);
  assert.equal(s.session.assessment().scorable,true);
  const blocked=scenario(1,{rejectLanding:true});blocked.cast(blocked.people.slice(0,8),'arrival');
  assert.equal(blocked.outcome().value,0);assert.equal(blocked.remaining(),0);
});

test('a repeated arrival is not a new person and a wrong landing is not reception',()=>{
  const s=scenario(3);const group=s.people.slice(0,8);
  s.cast(group,'arrival');s.cast(group,'origin');s.cast(group,'arrival');
  assert.equal(s.outcome().delivered.length,8);
  assert.equal(reception({expected:group,positions:group.map(id=>s.session.position(id)),receives:()=>false}).value,0);
});
