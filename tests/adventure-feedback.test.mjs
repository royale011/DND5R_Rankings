import {test} from 'node:test';
import assert from 'node:assert/strict';
import {feedback,decisions,retry} from '../strength/adventure/respite_feedback.mjs';

test('Only a fresh personal failure in unchanged surroundings permits retry',()=>{
  const who='one',place='cove',action='hide';
  const data=feedback('known'),cue={who,place,action,safe:true,after:0,available:true};
  data.record(who,action,place,false,12);
  const failed=data.personal(who);
  assert.equal(data.personal('two'),null);
  assert.equal(retry(failed,cue),true);
  assert.ok(Object.isFrozen(failed));
  for(const change of [{who:'two'},{action:'unlock'},{place:'B13-entry'},{safe:false},{after:1},{available:false}]){
    assert.equal(retry(failed,{...cue,...change}),false);
  }
  data.visit(who,'B1');
  data.visit(who,place);
  assert.equal(data.here(who),false);
  assert.deepEqual(data.personal(who),failed);
  const concealed=feedback('concealed');
  concealed.record(who,action,place,false,12);
  assert.equal(retry(concealed.personal(who),cue),false);
  concealed.record(who,'unlock','B6-door',false,18);
  assert.equal(concealed.personal(who).signal,'failure');
  data.record(who,action,place,true,18);
  assert.equal(retry(data.personal(who),cue),false);
  assert.throws(()=>data.record(who,action,place,15,24));
});

function run({outcomes,place='cove',change,mode='known',limit=6,already=false}){
  const data=feedback(mode);
  let turns=0,stopped=false;
  const used=[];
  const view=id=>({observation:{visible:{at:place,lastCheck:data.personal(id),sameAttempt:data.here(id),stillHidden:already}},
    attempts:turns===2&&change==='no-offer'?[]:[{adapterId:'hide',channel:'main'}]});
  const observer={view,pauseAttempts(){stopped=true;}};
  const open=(id,decide)=>{
    turns++;
    if(change==='move-away'&&turns===2){data.visit(id,'B1');data.visit(id,place);}
    if(change==='different-check'&&turns===2)data.record(id,'unlock','B6-door',false,6);
    if(decide(view(id))){
      const result=outcomes[used.length];
      data.record(id,'hide',place,result,turns*6);used.push(result);
      assert.equal(decide(view(id)),null);
    }
    return true;
  };
  const perform=decisions(observer,open,(v,id,fn)=>v.attempts.find(d=>d.adapterId===id&&fn(d)),'known',limit);
  return [perform('one','hide','main'),used,stopped];
}

test('A low success is final; unknown feedback and risky entry do not enable rolls',()=>{
  const outcomes=[false,false,true];
  assert.deepEqual(run({outcomes}),[true,outcomes,false]);
  assert.deepEqual(run({outcomes:[true]}),[true,[true],false]);
  assert.deepEqual(run({outcomes,already:true}),[true,[],false]);
  assert.deepEqual(run({outcomes,mode:'concealed'}),[true,[false],false]);
  assert.deepEqual(run({outcomes,place:'B13-entry'}),[true,[false],false]);
  assert.deepEqual(run({outcomes,limit:2}),[false,[false,false],true]);
  for(const change of ['move-away','different-check','no-offer'])
    assert.deepEqual(run({outcomes,change}),[false,[false],false]);
});
