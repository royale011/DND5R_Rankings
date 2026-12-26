import test from 'node:test';
import assert from 'node:assert/strict';
import {command,face,shoot,stealth} from '../strength/adventure/outpost_gate.mjs';

test('doorway decisions do not read exact HP, seed, target number or outcome',()=>{
  const seen={arrows:3,ready:true,canSee:true,hasLight:true,guard:'west',found:false};
  assert.equal(command(seen),'aim');
  assert.equal(command({...seen,guard:null}),'search');
  assert.equal(command({...seen,guard:null,found:true}),'open');
  assert.equal(command({...seen,arrows:0}),'spent');
  assert.equal(command({...seen,canSee:false}),'unseen');
  assert.equal(command({...seen,hasLight:false}),'wait');
  for(const k of ['hp','net','wizardSlots','reference','roll','seed','dc'])assert.throws(()=>command({...seen,[k]:1}));
});

test('an extra attempt in the gallery cannot displace another die',()=>{
  const card={modifier:0,advantage:false,armor:true,floor:1};
  const before=stealth(42,'cleric',1,card);
  const roll=shoot(42,4,'east',5,6,false,0);
  for(let n=1;n<=99;n++)stealth(42,'wizard',n,card);
  assert.deepEqual(stealth(42,'cleric',1,card),before);
  assert.equal(before.total,Math.min(...before.faces));
  assert.deepEqual(shoot(42,4,'east',5,6,false,0),roll);
  assert.equal(stealth(42,'cleric',1,{...card,advantage:true}).faces.length,1);
  assert.equal(stealth(42,'rogue',1,{...card,modifier:17,floor:10}).hidden,true);
  assert.throws(()=>face(-1,20,'future'));
});

test('when Dodge cancels Steady Aim the lone archer gets no Sneak Attack',()=>{
  for(let i=0;i<200;i++){
    const vigilant=shoot(i,1,'west',5,6,true,0);
    const normal=shoot(i,1,'west',5,6,false,0);
    assert.equal(normal.faces[0],vigilant.faces[0]);
    assert.equal(vigilant.faces.length,1);assert.equal(normal.faces.length,2);
    for(const [result,n]of [[vigilant,1],[normal,10]]){
      assert.equal(result.dice.length,result.hit?n*(result.critical?2:1):0);
      assert.equal(result.damage,Math.floor(result.raw/2));
    }
  }
});
