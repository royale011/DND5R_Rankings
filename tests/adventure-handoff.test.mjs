import test from 'node:test';
import assert from 'node:assert/strict';
import {relay, recognize, inspect, usable} from '../strength/adventure/report_contact.mjs';

const claim={witness:'rogue',topic:'apparent barrel',at:0};
const voice={from:'rogue',to:'warlock',at:6,claim,channel:'voice',canSend:true,canReceive:true,understood:true};
const trial={actor:'warlock',at:12,report:relay(voice),paid:true,contact:true,sawPassage:true};
const view={actor:'warlock',at:18,recognition:recognize(trial),visible:true,clear:true,from:[0,0,0],point:[18,24,0]};
const open={actor:'warlock',at:18,aim:inspect(view),hand:{owner:'warlock',reach:30,until:72},
  phase:'open',locked:false,open:false,clear:true};
test('A relay needs a real witness, a channel, comprehension and an available listener',()=>{
  assert.deepEqual(trial.report,{from:'rogue',to:'warlock',topic:claim.topic,at:6,firsthandAt:0,channel:'voice'});
  for(const extra of [{from:'bard'},{at:-1},{to:'rogue'},{channel:null},{canSend:false},{canReceive:false},{understood:false}])
    assert.equal(relay({...voice,...extra}),null);
});
test('Recognition belongs to the observer, not to anyone hearing a report',()=>{
  assert.equal(view.recognition.basis,'observed passage');
  for(const extra of [{actor:'cleric'},{at:6},{report:null},{contact:false},{paid:false},{sawPassage:false}])
    assert.equal(recognize({...trial,...extra}),null);
  assert.equal(recognize({actor:'rogue',at:6,alreadyIdentified:true}).basis,'study');
});
test('Recognition is distinct from the current line of sight and reach to the lid',()=>{
  assert.equal(open.aim.feet,30);
  for(const extra of [{visible:false},{clear:false},{actor:'rogue'},{recognition:null},{point:[NaN,0,0]},{at:11}])
    assert.equal(inspect({...view,...extra}),null);
  assert.ok(usable(open));
  for(const extra of [{aim:null},{clear:false},{locked:true},{locked:null},{actor:'rogue'},{at:24},
    {aim:inspect({...view,point:[18,24,1]})},{hand:null},{hand:{...open.hand,reach:31}},
    {hand:{...open.hand,until:18}},{hand:{...open.hand,owner:'rogue'}}])
    assert.equal(usable({...open,...extra}),false);
});
test('Opening does not take possession, and the hand cannot carry a second copy',()=>{
  const next={...open,aim:inspect({...view,at:24}),at:24,phase:'take',open:true,quantity:1,weight:10,free:true};
  assert.ok(usable(next));
  for(const extra of [{free:false},{weight:10.1},{quantity:2},{open:false},{aim:open.aim}])
    assert.equal(usable({...next,...extra}),false);
});
