import test from 'node:test';
import assert from 'node:assert/strict';
import {assess,influence} from '../strength/adventure/terms.mjs';

const base={
  able:true,canTalk:true,seen:['wizard','warlock'],threatenedBy:['wizard'],
  exits:[{id:'gatehouse',possible:true}],openKey:true,confident:false,
  injury:{bloodied:false,repeatedCouldDrop:false},terms:true,breach:false,strict:false
};
const assessWith=x=>assess({...base,...x});
test('The same perceived risk has three distinct outcomes',()=>{
  const expected={danger:true,route:'gatehouse'};
  assert.deepEqual(assessWith({}),{...expected,answer:'hesitant',clear:false});
  assert.deepEqual(assessWith({terms:false}),{...expected,answer:'no assurance',clear:false});
  assert.deepEqual(assessWith({breach:true}),{...expected,answer:'no assurance',clear:false});
  assert.deepEqual(assessWith({confident:true}),{...expected,answer:'prefer flight',clear:true});
  assert.deepEqual(assessWith({openKey:false}),{...expected,answer:'prefer flight',clear:true});
});
test('No imagined route, sight or inherited effect',()=>{
  assert.equal(assessWith({confident:true,exits:[{id:'gatehouse',possible:false}]}).clear,false);
  assert.equal(assessWith({threatenedBy:['outside']}).danger,false);
  assert.equal(assessWith({seen:['wizard']}).danger,false);
  assert.equal(assessWith({canTalk:false}).answer,'unheard');
  assert.equal(assessWith({able:false}).answer,'incapacitated');
  assert.equal(assessWith({strict:true}).answer,'no urgent bargain');
  assert.equal(assessWith({strict:true,injury:{bloodied:true}}).answer,'hesitant');
  assert.equal(assessWith({seen:['wizard'],injury:{repeatedCouldDrop:true}}).answer,'hesitant');
  assert.deepEqual(assessWith({score:100,willSurvive:true,roll:20}),assessWith({}));
});
test('A promise is checked only when the other party is hesitant',()=>{
  const check=(faces,x={})=>influence({answer:'hesitant',hostile:true,assist:false,intelligence:17,modifier:9,minimum:1,faces,...x});
  for(const answer of ['no assurance','prefer flight','unheard','incapacitated','no urgent bargain']){
    assert.equal(check([],{answer}).trust,false);
    assert.throws(()=>check([20],{answer}));
  }
  assert.throws(()=>check([14]));
  assert.throws(()=>check([12,3],{assist:true}));
  assert.throws(()=>check([0,9]));
  assert.equal(check([8,7]).trust,false);
  assert.equal(check([8],{assist:true}).trust,true);
  assert.equal(check([18,4],{minimum:10,modifier:4}).total,14);
  assert.equal(check([20,20],{modifier:-5}).trust,false);
});
test('Exact checks, kept separate from measured exits and route receipts',()=>{
  for(const [modifier,minimum,assisted,alone]of [[9,1,260,169],[4,10,160,64]]){
    const roll=(faces,assist)=>Number(influence({answer:'hesitant',hostile:true,intelligence:17,modifier,minimum,faces,assist}).trust);
    let a=0,b=0;
    for(let i=1;i<=20;i++)for(let j=1;j<=20;j++){ a+=roll([i],true); b+=roll([i,j],false); }
    assert.equal(a,assisted);assert.equal(b,alone);
  }
});
