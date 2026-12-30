import test from 'node:test';
import assert from 'node:assert/strict';
import { AdventureSession } from '../strength/adventure/session.mjs';
import { evaluateObjectives } from '../strength/adventure/objectives.mjs';
import { cardContract } from '../strength/adventure/card_contracts.mjs';
import { cardContract as ritual } from '../strength/adventure/breach_contract.mjs';
import { seagrowContract } from '../strength/adventure/current_contracts.mjs';
import { fireRescue } from '../strength/adventure/fire_rescue.mjs';
import { reviewGoal, domains } from '../strength/adventure/review_goals.mjs';

const ref='fixture:edition-selection';
const see=(subject,field,value)=>({kind:'observed',subject,field,value});
const item=id=>({id,kind:'item',zone:'start'});
const walk=(to,...ids)=>({kind:'transfer',mode:'teleport',from:'start',to,ids,capacity:ids.length,loads:ids.map(id=>({id,units:1}))});
const give=(entityId,fromHolder,toHolder,at)=>({kind:'custody',entityId,fromHolder,toHolder,at});

function observed(entries,events) {
  const actor=id=>({id,identity:id,role:id==='pc'?'party':'npc',zone:'start',io:{
    snapshot:()=>({version:0,state:{hp:8,dead:false}}),enumerate:()=>[],commit:()=>false,
  }});
  const world=events.map(([at,...effects],i)=>({
    id:'verified'+i,edition:'synthetic',sourceRef:ref,testRefs:['tests/adventure-review-goals.test.mjs'],
    observes:effects.filter(v=>v.kind==='observed').map(v=>v.field),
    propose:()=>[],precheck:()=>null,resolve:()=>null,world:()=>({ok:true,effects}),
  }));
  const session=new AdventureSession({
    actors:['pc','guide','barthen'].map(actor),adapters:world,entities:entries,
    zones:['start','village','vane','fire-safe'].map(id=>({id,sourceRef:ref})),
    verification:{sourceRef:ref,times:{collapse:3,nightfall:15},groups:{}},sourceSnapshot:'fixture',
    deadline:{at:60,sourceRef:ref},knowledgeView:()=>[],geometry:{sense:()=>[]},
  });
  events.forEach(([at],i)=>session.schedule({at,adapterId:world[i].id,sourceRef:ref}));
  session.advanceTo(60);
  return session;
}
test('all earlier component shares survive. Only a reviewed denominator changes',()=>{
  const next=domains();
  const past=domains('archive');
  assert.equal(next.length,23);
  assert.equal(next.flatMap(g=>g.parts).length,55);
  assert.deepEqual(next.map(g=>g.parts.map(p=>p.slice(0,2))),past.map(g=>g.parts.map(p=>p.slice(0,2))));
  assert.equal(next[0].parts[0][2],1);
  assert.equal(past[0].parts[0][2],2);
  assert.deepEqual(next.slice(1).map(g=>g.parts),past.slice(1).map(g=>g.parts));
  assert.throws(()=>reviewGoal('4E',16));
  assert.throws(()=>reviewGoal('2D',10,'best'));
  assert.throws(()=>reviewGoal('toString'));
  assert.equal(reviewGoal('3D',14).monitor,ritual('3D'));
  assert.equal(reviewGoal('1B',2).monitor,seagrowContract({native:true}));
  assert.equal(reviewGoal('3D',14,'archive').monitor,cardContract('3D'));
  const live18=reviewGoal('4E',18), old18=reviewGoal('4E',18,'archive');
  assert.equal(live18.independent,true);
  assert.equal(live18.source,'sanctuary_branch.py');
  assert.equal(live18.monitor,null);
  assert.deepEqual(live18.parts[0].test.slice(0,2),['any',old18.parts[0].test]);
  assert.equal(live18.parts[0].test[2][1].length,4);
  assert.equal(live18.parts[0].test.length,4);
  assert.deepEqual(live18.parts[0].test[3][1].slice(1),[
    ['state','Kas','sanctum','escaped-without-rod'],
    ['state','artifact','sanctum','secured-by-party'],
    ['state','party','Kas-trail','verified-outlook-to-ridge']]);
  assert.deepEqual(live18.parts[1],old18.parts[1]);
  for(const level of [17,19,20])assert.deepEqual(reviewGoal('4E',level).parts,reviewGoal('4E',level,'archive').parts);
  for(const k of ['1E','4D']) {
    assert.equal(reviewGoal(k).monitor,null);
    assert.equal(reviewGoal(k).independent,true);
  }
});
test('a live wagon shipment needs a village receipt and the intact contents together',()=>{
  const proof=reviewGoal('1A',1).monitor;
  const entities=[{id:'supply-wagon',kind:'passenger',zone:'start'},item('provisions')];
  const run=(loaded,signed)=>{
    const events=[];
    if(loaded)events.push([1,give('provisions',null,'supply-wagon','start')]);
    const leg=walk('village','barthen','guide','supply-wagon','provisions');
    if(loaded) leg.ids=leg.ids.filter(id=>id!=='provisions');
    events.push([2,see('supply-wagon','cargo','intact'),leg]);
    if(signed)events.push([3,give('supply-wagon',null,'barthen','village')]);
    return evaluateObjectives(observed(entities,events),proof);
  };
  assert.equal(run(true,true).value,1);
  assert.equal(run(true,false).value,0.25);
  assert.equal(run(false,true).value,0.25);
});
test('the two cove departures and fitting are separate from the last actual rescue',()=>{
  const names=['pinned','unconscious','kitchen'],gems=['B6-gem','B13-gem'];
  const objects=[...names.map(id=>({id,zone:'start',kind:'passenger'})),...gems.map(item)];
  const run=(both,install)=>{
    const session=observed(objects,[
      [1,...names.map(n=>see(n,'vitality','alive'))],
      [6,walk('fire-safe',...names)],
      [12,see(gems[0],'cove-return','on-time'),see(gems[1],'cove-return',both?'on-time':'late')],
      [23,walk('vane',...gems),see(gems[0],'mount','installed'),see(gems[1],'mount',install?'installed':'loose')],
    ]);
    return ['main','archive'].map(k=>evaluateObjectives(session,reviewGoal('2D',10,k).monitor));
  };
  const [newDay,old]=run(true,true);
  assert.equal(newDay.value,1);assert.equal(old.value,0);
  assert.equal(run(false,true)[0].value,.65);
  assert.equal(run(true,false)[0].value,.65);
});
test('rescue at a verified exit survives a new danger. Reentry cannot pay twice',()=>{
  const goal=reviewGoal('2D',10).monitor;
  assert.throws(()=>fireRescue(goal),/unexpected/);
  assert.throws(()=>fireRescue(cardContract('2D')),/unexpected/);
  const names=['pinned','unconscious','kitchen'];
  const actors=names.map(id=>({id,zone:'start',kind:'passenger'}));
  const go=(from,to,id)=>({...walk(to,id),from});
  const state=observed(actors,[
    [1,...names.map(n=>see(n,'vitality','alive'))],
    [2,walk('fire-safe','pinned','unconscious')],
    [3,go('fire-safe','start','pinned')],
    [4,go('start','fire-safe','pinned')],
    [5,go('fire-safe','village','pinned'),see('unconscious','vitality','dead')],
    [6,see('kitchen','vitality','dead'),walk('fire-safe','kitchen')],
    [7,see('kitchen','vitality','alive')],
  ]);
  const r=evaluateObjectives(state,goal);
  assert.equal(r.parts[0].value,2/3);
  assert.equal(r.parts[1].value,null);
  assert.equal(r.ranking_eligible,false);
});
test('living rescue in the cave alone does not fulfill an escort to town',()=>{
  const check=zone=>evaluateObjectives(observed([],[[1,walk(zone,'guide')]]),reviewGoal('1A',1).monitor);
  assert.equal(check('fire-safe').parts[1].value,false);
  assert.equal(check('village').parts[1].value,true);
});
