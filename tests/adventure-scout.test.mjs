import test from 'node:test';
import assert from 'node:assert/strict';
import {leader, chance, decide} from '../strength/adventure/scout_rules.mjs';
import {ordinaryRecovery} from '../strength/adventure/reference_rest.mjs';

const guide={id:'guide',hp:7,max:8,stealth:4,ranged:true,ac:14,mail:false};
const crew=[guide,...['a','b','c'].map(id=>({...guide,id,stealth:2}))];
const report=[{at:[12,14]},{at:[13,15]},{at:[16,16]}];
const atBank={members:crew,report,help:true,light:true,escape:true,immediate:false};

test('earlier signs do not reveal the encounter behind the brush',()=>{
  assert.throws(()=>decide({...atBank,report:[]}));
  assert.equal(leader(crew).id,'guide');
  assert.equal(leader([guide,{...guide,id:'injured',hp:2,ac:20},crew[1]]).id,'guide');
  assert.equal(decide(atBank),'commit');
  assert.equal(decide({...atBank,members:crew.slice(1)}),'signal-back');
  assert.equal(decide({...atBank,members:crew.slice(1),report:report.slice(1)}),'commit');
  for(const k of ['light','help']){
    assert.equal(decide({...atBank,[k]:false}),'signal-back');
    assert.equal(decide({...atBank,[k]:false,escape:false}),'commit');
  }
  const hurt=crew.map((m,j)=>({...m,hp:j<2?4:8}));
  assert.equal(decide({...atBank,members:hurt}),'signal-back');
  assert.equal(decide({...atBank,members:hurt,immediate:true}),'commit');
  assert.equal(decide({...atBank,members:crew.map(m=>({...m,ranged:false}))}),'signal-back');
});

test('each guard checks separately and equality gives warning',()=>{
  const guards=[{id:'a',mod:-1},{id:'b',mod:-1}];
  const values=[9,13,14],back=[20,5,7,10],roll=(...args)=>{
    const [size,phase]=args;
    assert.equal(size,20);
    return phase.startsWith('return-')?back.shift():values.shift();
  };
  const first=chance(guards,guide,'out',roll);
  assert.equal(first.total,13);
  assert.deepEqual(first.watch.map(t=>t.alert),[false,true]);
  const last=chance(guards,{...guide,mail:true},'back',roll);
  assert.equal(last.total,9);
  assert.equal(last.seen,true);
  assert.equal(values.length+back.length,0);
});

function fixture(){
  const actor={hp:1,hd:2,p:{cls:'Ref',adventureActorId:'slot',hitDieFaces:8,hitDieCount:2,level:2,hp:14,stat:[1,2,2]}};
  const row={reference:true,actor,sel:{identity:'Ref',martial:{resources:[]}},io:{recover:q=>q.refused?{ok:false}:{ok:true,evidence:{hitDiceSpent:0}}}};
  const cfg={seed:2,episode:'den',site:()=> 'bend',decision:()=> 'usual'};
  return {row,cfg,actor};
}

test('refusal, no declared choice, and a second payer cannot create HP',()=>{
  const {row,cfg,actor}=fixture();
  ordinaryRecovery(row,cfg);
  const give=row.io.recover;
  assert.equal(give({kind:'short',refused:true}).ok,false);
  assert.deepEqual([actor.hp,actor.hd],[1,2]);
  assert.throws(()=>ordinaryRecovery(row,cfg));
  const v=give({kind:'short'}).evidence;
  assert.equal(v.hitDice.place,'bend');
  assert.equal(v.hitDice.visit,1);
  assert.equal(v.hitDiceSpent,2-actor.hd);
  assert.equal(v.hitDice.hp,actor.hp);
  assert.ok(actor.hp>=4);
  const missing=fixture();
  ordinaryRecovery(missing.row,{...cfg,decision:()=>null});
  assert.throws(()=>missing.row.io.recover({kind:'short'}));
  assert.equal(missing.actor.hp,1);
  const paid=fixture();
  paid.row.io.recover=()=>({ok:true,evidence:{hitDiceSpent:1}});
  ordinaryRecovery(paid.row,cfg);
  assert.throws(()=>paid.row.io.recover({kind:'short'}));
  assert.equal(paid.actor.hp,1);
  const wrong=fixture();
  wrong.actor.p.cls='Fighter';
  assert.throws(()=>ordinaryRecovery(wrong.row,cfg));
});
