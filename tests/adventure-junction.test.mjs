import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readiness,decide,policies,profiles,dangers} from '../strength/adventure/junction.mjs';

function situation(phase='road'){
  return {phase,at:500,location:'eating-cave',dragged:true,volunteer:true,
    members:['wizard','cleric','warlock','rogue'].map((id,i)=>({
      id,able:true,hp:10,max:10,word:i===1?1:null,kit:i===3?10:0
    }))};
}
test('The room name cannot itself announce danger or force an attack',()=>{
  for(const profile of profiles)for(const danger of dangers)for(const phase of ['road','rested']){
    const x=situation(phase);
    for(const hp of [1,4,5,6,7,8,10]){
      x.members[0].hp=hp;
      const a=decide(x,danger,profile);
      assert.equal(a,decide({...x,location:null},danger,profile));
      assert.equal(a,decide({...x,dragged:false,volunteer:false},danger,profile));
    }
  }
});
test('A safety margin is not an obligation to sprint',()=>{
  const x=situation();
  assert.equal(decide(x,'unknown','regular'),'short');
  assert.equal(decide(x,'injury','regular'),'short');
  assert.equal(decide(x,'immediate','regular'),'direct');
  x.members[0].hp=5;
  assert.equal(readiness(x).bloodied,1);
  assert.equal(decide(x,'immediate','regular'),'short');
  assert.equal(decide(x,'immediate','urgent'),'direct');
  x.members[0].hp=1;
  assert.equal(decide(x,'immediate','urgent'),'short');
});
test('Use a paid emergency spell, not the class name',()=>{
  const x=situation();
  x.members[1].word=null;
  assert.equal(decide(x,'unknown','regular'),'deliver');
  assert.equal(decide(x,'unknown','urgent'),'short');
  x.phase='rested';
  assert.equal(decide(x,'unknown','regular'),'regroup');
  x.members[3].kit=0;
  assert.equal(decide(x,'unknown','urgent'),'regroup');
  x.members[1].word=1;
  assert.equal(decide(x,'unknown','regular'),'pursue');
  assert.equal(decide(x,'unknown','cautious'),'regroup');
});
test('Only consult recovery when the party has really rested',()=>{
  const pre=situation(),post=situation('rested');
  pre.members[0].hp=2;
  const rule=(a,b)=>policies(a,b).find(v=>v.profile==='regular'&&v.danger==='unknown');
  assert.deepEqual(rule(pre,post),{profile:'regular',danger:'unknown',start:'short',route:'pursue'});
  post.members[0].hp=5;
  assert.equal(rule(pre,post).route,'regroup');
  pre.members[1].word=null;
  assert.equal(rule(pre,post).route,'deliver');
  post.members[0].hp=10;
  assert.equal(rule(pre,post).route,'deliver');
  pre.members[1].able=false;
  assert.equal(decide(pre,'immediate','urgent'),'recover');
  assert.throws(()=>decide(pre,'future-hp','regular'));
});
