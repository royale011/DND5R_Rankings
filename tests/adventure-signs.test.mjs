import assert from 'node:assert/strict';
import test from 'node:test';
import {canInterrupt,decide,identify,impression} from '../strength/adventure/casting_signs.mjs';
import {respond} from '../strength/adventure/burden_reaction.mjs';

const legal={casting:true,seen:true,path:true,feet:60,v:true,s:false,m:false,able:true,hand:true,reaction:true,slot:true};
const check={mode:'core',stage:'effect',observed:true,ongoing:true,instantaneous:false,hasAction:true,
  hasReaction:true,rank:3,sameClass:false,modifier:0,faces:[15]};
const cues={guarding:true,afterStrike:false,witnessedCasualty:true,anotherThreat:true};

test('a visible casting can be interrupted without the name or the target',()=>{
  for(const c of ['v','s','m'])assert.ok(canInterrupt({...legal,v:false,[c]:true}));
  for(const c of ['casting','seen','path','v','able','hand','reaction','slot'])
    assert.equal(canInterrupt({...legal,[c]:false}),false,c);
  assert.equal(canInterrupt({...legal,feet:65}),false);
  assert.throws(()=>canInterrupt({...legal,feet:NaN}));
});

test('the core Study action needs an ongoing, observable, non-instantaneous spell',()=>{
  assert.deepEqual(identify(check),{paid:'action',remainingReaction:true,nameKnown:true,targetKnown:false});
  for(const input of [{stage:'casting'},{ongoing:false},{instantaneous:true},{hasAction:false},{observed:false}])
    assert.deepEqual(identify({...check,...input,faces:[]}),{paid:null,remainingReaction:true,nameKnown:false,targetKnown:false});
  const fail=identify({...check,faces:[14],sameClass:true});
  assert.equal(fail.paid,'action');
  assert.equal(fail.nameKnown,false);
});

test('the optional XGE reaction consumes the ordinary opportunity even on failure',()=>{
  const mid={...check,mode:'xge',stage:'casting',ongoing:false,instantaneous:true};
  for(const [faces,success] of [[[17],false],[[18],true],[[2,18],true]]) {
    const result=identify({...mid,sameClass:faces.length===2,faces});
    assert.deepEqual(result,{paid:'reaction',remainingReaction:false,nameKnown:success,targetKnown:false});
    assert.equal(canInterrupt({...legal,reaction:result.remainingReaction}),false);
  }
  assert.equal(identify({...mid,observed:false,faces:[]}).paid,null);
  assert.equal(identify({...mid,hasReaction:false,faces:[]}).paid,null);
  assert.throws(()=>identify({...mid,faces:[19,1]}));
  assert.equal(identify({...mid,stage:'effect',faces:[18]}).paid,'action');
});

test('an announced name still does not disclose the pillar',()=>{
  const normal=impression(cues);
  for(const [spell,target] of [['Dispel Magic','pillar-west'],['Dispel Magic','shell'],['Heal','wizard']]){
    const masked=impression({...cues,spell,target});
    assert.deepEqual(masked,normal);
    assert.equal(decide('guard',masked),'counter');
    assert.equal(decide('triage',masked),'keep');
    assert.equal(decide('name',impression(cues,'name',spell)),spell==='Heal'?'keep':'counter');
    assert.equal(decide('target',impression(cues,'target',target==='pillar-west')),target==='pillar-west'?'counter':'keep');
    assert.throws(()=>decide('guard',Object.freeze({...normal,target})));
  }
  assert.throws(()=>impression(cues,'quiet','Heal'));
  assert.throws(()=>decide('guard',impression(cues,'name','Heal')));
  assert.throws(()=>decide('guard',{...normal}));
});

test('an observed response to a strike is a timing cue, not a spell declaration',()=>{
  const after=impression({...cues,afterStrike:true});
  assert.equal(decide('first',after),'counter');
  assert.equal(decide('guard',after),'keep');
  assert.equal(decide('guard',impression({...cues,guarding:false,afterStrike:true})),'counter');
  assert.equal(decide('triage',impression({...cues,anotherThreat:false})),'counter');
  for (const total of [19,20,21,30]){
    assert.equal(respond({hit:true,announced:false}),true);
    assert.equal(respond({hit:true,announced:true,total,ac:16,critical:false}),total<21);
  }
  assert.equal(respond({hit:true,announced:true,total:20,ac:18,critical:true}),false);
});
