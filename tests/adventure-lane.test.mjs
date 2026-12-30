import assert from 'node:assert/strict';
import {test} from 'node:test';
import {budget,chooseCell,lanePlan,payment,relief,threatens} from '../strength/adventure/lane_rules.mjs';
import {begin,best,matched,receipts} from '../strength/adventure/lane_target.mjs';
import {start,flush,forecast,prefer} from '../strength/adventure/lane_road.mjs';

test('opportunity is resolved before a visible voluntary departure, including reactions',()=>{
  const at={start:10,end:15,reach:10,visible:true};
  for(const mode of ['speed','bonus','action','reaction'])assert.equal(threatens({...at,mode}),true);
  for(const change of [{start:15},{end:10},{active:false},{ready:false},{visible:false},{disengaged:true},
      {mode:'forced'},{mode:'teleport'}])assert.equal(threatens({...at,...change}),false);
  assert.throws(()=>threatens({...at,start:-5}));
});
test('standing, climbing, walking and Dash share one budget',()=>{
  const used={speed:30,climb:20,stand:15,walk:15};
  assert.throws(()=>budget(used));
  assert.deepEqual(budget({...used,dash:true}),{paid:50,total:60,left:10});
  assert.throws(()=>budget({speed:30,walk:-1}));
});
test('distinct places get one ticket each and independent addresses',()=>{
  function choice(paths){return chooseCell(paths,v=>[v.fee],v=>v.id,99,'pc',2,'gap')}
  const plans=[{id:'a',fee:5},{id:'b',fee:5},{id:'c',fee:10}];
  const a=choice(plans);
  assert.deepEqual(a.choice.peers,['a','b']);
  assert.deepEqual(choice([{id:'b',fee:15},...plans.slice().reverse(),plans[0]]),a);
  assert.equal(choice([]),null);
});
test('an actual free landing matters, bluffing with an occupied destination does not',()=>{
  const empty={count:0,cost:15,safe:0},poor={count:1,cost:10,safe:0};
  const valid={count:1,cost:5,safe:1};
  assert.equal(relief(poor,empty),0);
  assert.equal(relief(empty,poor),4);
  assert.equal(relief(poor,valid),3);
  const move={to:[2,2],legal:true,feet:5,risks:1,near:1,after:valid};
  const base={options:[move],before:empty,left:5,contact:0,cunning:false,bonus:true,main:true,policy:'usual',seed:23,id:'d',round:1};
  const play=change=>lanePlan({...base,...change});
  assert.equal(play({}).plan.pay,'main');
  assert.equal(play({cunning:true}).plan.pay,'bonus');
  assert.equal(play({cunning:true,bonus:false,main:false}),null);
  assert.equal(play({main:false,policy:'press'}).plan.pay,'exposed');
  for(const mod of [{left:0},{policy:'wait'},{policy:'safe'},{options:[{...move,legal:false}]},
      {policy:'press',options:[{...move,risks:2}]}])assert.equal(play(mod),null);
  assert.deepEqual(play({futureDie:1,hiddenOrder:[]}),play({futureDie:20,hiddenOrder:['d','wolf']}));
  assert.equal(payment({risks:0,cunning:true,bonus:true}),'move');
});
test('1E never spends a bonus without the feature, a budget, and a visible risk',()=>{
  const v={own:{cunning:true,bonus:true},foes:[{point:[0,0]}]};
  const path=[[[5,0],[6,0]]];
  start('preserve');
  assert.equal(forecast(v,path,0,5),false);
  start('choice');
  assert.equal(forecast(v,path,0,5),true);
  assert.equal(forecast({...v,foes:[]},path,0,5),false);
  assert.equal(forecast({...v,own:{cunning:false,bonus:true}},path,0,5),false);
  assert.equal(forecast(v,path,0,0),false);
});
test('2A considers only equally advanced and equally priced PC endpoints',()=>{
  const parent={p:[0,0]},left={p:[-5,0],cost:5,score:1,parent};
  const right={...left,p:[5,0]};
  const pick=(r,b)=>prefer(r,[left,b],[{id:'g',xy:[-10,0]}],(a,q)=>Math.abs(a.xy[0]-q.xy[0]),()=>5,false);
  start('choice');
  assert.equal(pick({pc:0},right),right);
  assert.equal(pick({pc:0},{...right,cost:10}),left);
  assert.equal(pick({pc:0},{...right,score:2}),left);
  assert.equal(pick({},right),left);
  const events=flush();
  assert.equal(events.length,1);
  assert.ok(events[0].first>events[0].last);
});
test('4D tie cannot rewrite the chosen resource or weaken a better choice',()=>{
  const a={spell:'Blight',move:0,rank:4,target:'A'},b={...a,target:'B'};
  const other={...a,target:'C',rank:5};
  begin(23);
  assert.equal(best('e','burst',['b','a'],x=>x,x=>[+(x==='b')]),'a');
  assert.notEqual(matched({id:'e',choices:[a,b,other]},a),other);
  assert.deepEqual(receipts().map(r=>r.choice.peers),[['A','B']]);
  const record=receipts()[0].choice;
  begin(23);
  matched({id:'e',choices:[other,b,a]},a);
  assert.deepEqual(receipts()[0].choice,record);
});
