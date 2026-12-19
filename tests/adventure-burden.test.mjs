import test from 'node:test';
import assert from 'node:assert/strict';
import {transport, travel} from '../strength/adventure/burden_move.mjs';
import {respond} from '../strength/adventure/burden_reaction.mjs';

const offer = (fields={}) => transport({strength:10, speed:30, personal:300, equipment:200,
  body:14500,hands:2, strict:false,...fields});

test('capacity uses both people and charges once, in hundredths of a pound',()=>{
  assert.equal(offer().method,'carry');
  assert.equal(offer().weight100,15000);
  for (const change of [{equipment:201},{body:14501},{personal:301}]) {
    const q=offer(change);
    assert.equal(q.method,'hold');
    assert.equal(q.pace,15);
    assert.equal(offer({...change,strict:true}).pace,5);
  }
  assert.equal(offer({hands:0}).method,'blocked');
  assert.equal(offer({hands:1}).method,'hold');
  assert.equal(offer({hands:1,strict:true,personal:301}).pace,2.5);
  assert.equal(offer({body:30000,strict:true}).method,'blocked');
  assert.equal(offer({body:30000}).pace,15);
  assert.equal(offer({personal:15001}).method,'blocked');
  assert.throws(()=>offer({body:null}));
  assert.throws(()=>offer({personal:-1}));
  assert.throws(()=>offer({sameSize:false}));
  assert.throws(()=>offer({hands:3}));
});

test('backpack left behind, spent coins, held shield and empty hand',()=>{
  const id='cleric';
  const stock={cleric:{inventory:[{id:'shield',hundredths:600},{id:'bag',hundredths:5500}],coins:13}};
  const snapshot={usingShield:true,held:[{id:'shield'}],onPerson:[
    {id:'shield',quantity:1},{id:'cleric-coins',kind:'gold',valueCp:100,quantity:11}]};
  const inventory={forActor:()=>({read:()=>snapshot}),inspect:()=>({held:true,holder:id,hands:1})};
  assert.deepEqual(travel(stock,inventory,id),{mass:622,hands:1,shield:true});
  snapshot.onPerson.push({id:'bag',quantity:1});
  assert.equal(travel(stock,inventory,id).mass,6122);
  snapshot.onPerson[1].quantity=14;
  assert.throws(()=>travel(stock,inventory,id));
});

test('hit-only policy never needs attack total or future damage',()=>{
  const context={hit:true,announced:false};
  assert.equal(respond(context),true);
  assert.equal(respond({hit:true,announced:true,critical:false,total:20,ac:16}),true);
  assert.equal(respond({hit:true,announced:true,critical:false,total:21,ac:16}),false);
  assert.equal(respond({hit:true,announced:true,critical:true,total:20,ac:16}),false);
  assert.throws(()=>respond({hit:false,announced:false}));
});
