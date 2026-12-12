import {test} from 'node:test';
import assert from 'node:assert/strict';
import {companionSkills} from '../strength/adventure/companion_skills.mjs';
const skills=['Athletics','Stealth','Tools','Investigation','Arcana','Perception','Survival',
  'Insight','Persuasion','Deception','Intimidation','Nature','Medicine'];
const make=(cls,level)=>({
  cls,level,pb:2+Math.floor((level-1)/4),stat:cls==='Guard'?[3,2,3,0,1,0]:[1,3,2,1,2,0],
  hp:32,speed:30,slots:[],gear:new Set(),trained:new Set(['Deception']),
  mod:Object.fromEntries(skills.map(k=>[k,19])),skills:Array(13).fill(19),
  adv:{Nature:true},floor:{Nature:10},skillTraits:[],
});

test('only own stats and actual proficiencies, across tier boundaries',()=>{
  for(const [level,pb] of [[1,2],[4,2],[5,3],[9,4],[13,5],[17,6],[20,6]]){
    for(const job of ['Guard','Guide']){
      const old=make(job,level),before=structuredClone(old);
      const pc=companionSkills(old);
      assert.deepEqual(old,before);
      assert.notStrictEqual(pc.trained,old.trained);
      assert.equal(pc.hp,old.hp);
      assert.deepEqual(pc.slots,old.slots);
      assert.equal(pc.mod.Persuasion,0);
      assert.equal(pc.mod.Arcana,job==='Guard'?0:1);
      assert.equal(pc.mod.Athletics,job==='Guard'?3+pb:1);
      assert.equal(pc.mod.Stealth,job==='Guard'?2:3+pb);
      assert.equal(pc.mod.Tools,job==='Guard'?2:3+pb);
      assert.equal(pc.mod.Perception,job==='Guard'?1:2+pb);
      assert.equal(pc.trained.size,job==='Guard'?1:4);
      assert(!pc.trained.has('Deception'));
      assert.deepEqual(pc.adv,{});
      assert(skills.every((k,i)=>pc.mod[k]===pc.skills[i]&&pc.floor[k]===1));
    }
  }
});

test('reject foreign actors, unreviewed adjustments and skill schemas',()=>{
  for(const patch of [{cls:'Ref'},{level:21},{pb:4},{skills:[0]},{stat:[1,2,2,2,2,2]},
                      {mod:{}},{skillTraits:[['skilladv','other',['Nature'],1,false]]}]){
    assert.throws(()=>companionSkills({...make('Guard',3),...patch}));
  }
});
