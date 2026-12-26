import test from 'node:test';
import assert from 'node:assert/strict';
import {cardContracts} from '../strength/adventure/card_contracts.mjs';
import {bind, bindings} from '../strength/adventure/retry_days.mjs';
import {decide, repeat} from '../strength/adventure/retry_rules.mjs';

const state={who:'guide',action:'hide',place:'alcove',target:'gate',mode:'usual',
  count:2,now:24,next:24,cost:6,same:true,pressure:'clear',changed:false,available:true};
const last={who:'guide',action:'hide',place:'alcove',target:'gate',sequence:2,at:18,signal:'failure'};
test('only a personal, current, known failure renews an offer',()=>{
  assert.equal(decide(last,state),'retry');
  for(const [key,value]of Object.entries({who:'other',action:'unlock',place:'outside',target:'same kind of gate',sequence:1,at:25}))
    assert.equal(decide({...last,[key]:value},state),'reassess');
  assert.equal(decide({...last,signal:'success',total:15},state),'complete');
  assert.equal(decide({...last,signal:'undisclosed',total:1},state),'unknown');
  for(const [change,why] of [[{same:false},'reassess'],[{changed:true},'reassess'],
     [{now:23},'wait'],[{count:1},'reassess'],[{by:29},'out-of-time'],[{by:30},'retry'],
     [{pressure:'lost'},'lost'],[{available:false},'unavailable'],[{possible:false},'change-method'],
     [{mode:'short'},'leave'],[{pressure:'live'},'reassess'],[{pressure:'live',renew:true},'retry']])
    assert.equal(decide(last,{...state,...change}),why);
});
test('all twenty days, including the four distinct chapters of 4E, use the same seat rules',()=>{
  assert.equal(Object.keys(cardContracts).length,20);
  assert.equal(new Set(bindings.map(b=>b.key)).size,23);
  for (const {key,part,action,kind} of bindings) {
    const next=bind(key,part,action);
    for (const who of ['hero','reference']) {
      const visible={...state,who,action,by:42,pressure:kind==='clear'?'clear':'live',renew:true,reopenAt:24};
      const failed={...last,action,who};
      assert.equal(next(failed,visible),({spent:'lost',unknown:'unknown',progress:'reassess',changed:'reassess'})[kind]??'retry');
      assert.equal(next({...failed,signal:'success'},visible),'complete');
      assert.equal(next({...failed,signal:'undisclosed'},visible),'unknown');
      assert.notEqual(next({...failed,who:'someone else'},visible),'retry');
      assert.notEqual(next(failed,{...visible,available:false}),'retry');
      assert.notEqual(next(failed,{...visible,by:29}),'retry');
      assert.equal(next(null,{...visible,count:0}),'first');
    }
  }
  assert.throws(()=>bind('4E','Miska','dispel-glyph'));
  assert.throws(()=>bind('3A','locator','reroll-someone-else'));
});
test('long sequences without pressure have no artificial two, ten or thirty-two cutoff',()=>{
  for(const n of [1,2,3,10,33,127]){
    let clock=0;
    const events=[];
    const status=repeat({...state,clock:()=>clock,events,canTry:()=>true,attempt(){
      const at=clock;
      clock+=6;
      return {token:'action'+clock,at,signal:clock===6*n?'success':'failure'};
    }});
    assert.equal(status,'complete');assert.equal(events.length,n);
    assert.equal(clock,6*n);assert.equal(events.at(-1).signal,'success');
  }
});
test('payment, missing feedback, changed availability and committed patience',()=>{
  for(const [mode,signal,by,alarm,expected,n] of [
     ['usual','undisclosed',120,false,'unknown',1],['usual','failure',120,true,'unavailable',1],
     ['short','failure',120,false,'leave',2],['usual','failure',19,false,'out-of-time',3],
     ['usual','success',6,false,'complete',1]]) {
    let now=0;
    const events=[];
    const verdict=repeat({...state,mode,by,events,clock:()=>now,canTry:()=>!alarm||!now,
        attempt(){const at=now;now+=6;return {at,signal,token:'a'+at};}});
    assert.equal(verdict,expected);assert.equal(now,6*n);
    assert.equal(events.length,n);
  }
  assert.throws(()=>repeat({...state,events:[],clock:()=>12,canTry:()=>true,
        attempt:()=>({at:12,token:'stale',signal:'failure'})}),/missing turn cost/);
});
test('the same failed Influence request waits, fresh terms need their own authority',()=>{
  const urge=bind('4B','hostage','urge');
  const view={...state,pressure:'live',renew:true,reopenAt:86418,by:90000};
  assert.equal(urge({...last,action:'urge'},view),'cooldown');
  assert.equal(urge({...last,action:'urge'},{...view,now:86418}),'retry');
  assert.equal(urge({...last,action:'urge'},{...view,now:86418,by:3600}),'out-of-time');
  assert.equal(urge({...last,action:'urge'},{...view,target:'different'}),'reassess');
});
