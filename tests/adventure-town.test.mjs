import test from 'node:test';
import assert from 'node:assert/strict';
import {retain,catalogue,basket} from '../strength/adventure/town_goods.mjs';
const prices=Object.fromEntries(Object.entries({
  'Torch':1,'Tinderbox':50,'Dagger':200,'Sickle':100,'Arrows (20)':100,'Quiver':100,
  'Shortbow':2500,'Shield':1000,'Amulet':500,"Healer's Kit":500,'Leather Armor':1000,'Component Pouch':2500
}).map(([id,cp])=>[id,{cp,lb:1}]));

test('A dropped weapon is not a worn or safely stowed item',()=>{
  for(const theft of ['strip','loose']){
    assert.equal(retain({id:'ref-bow',holder:null},theft),false);
    assert.equal(retain({id:'spellbook',holder:'wizard'},theft),false);
    assert.equal(retain({id:'wizard-pouch',holder:'wizard'},theft),false);
    assert.equal(retain({id:'Shield',holder:'cleric'},theft),theft==='loose');
  }
  assert.throws(()=>retain({id:'Shield',holder:'cleric'},'automatic'));
});

test('New gear must be financed; no credit, no replacement',()=>{
  for(const ref of [true,false]){
    const all=catalogue(prices,ref);
    assert.equal(all.some(t=>t.id==='ref-dagger'),ref);
    assert.deepEqual(basket(all,()=>false,0).cart,[]);
    assert.throws(()=>basket(all,()=>false,-1));
    assert.throws(()=>basket(all,()=>false,5.5));
    const full=basket(all,()=>false,4000);
    assert.equal(full.cp,ref?3904:3704);
    assert.ok(!full.cart.some(x=>x.id==='spellbook'));
    assert.equal(full.cart.find(t=>t.id==='sickle').shop,'linene');
    assert.equal(full.cart.find(t=>t.id==='symbol').shop,'barthen');
    assert.equal(full.cart.find(t=>t.id==='Dagger').shop,'linene');
  }
});

test('Bundled ammunition, a retained weapon and credit are each counted once',()=>{
  const all=catalogue(prices,true);
  const retained=new Set(['Rapier','ref-bow','ref-ammo','ref-quiver','Shield']);
  for(const cp of [0,50,51,1000,4000,12000]){
    const pack=basket(all,id=>retained.has(id),cp);
    assert.equal(pack.cart.reduce((c,v)=>c+v.cp,0),pack.cp);
    assert.equal(pack.cp+pack.unspent,cp);assert.ok(pack.unspent>=0);
    const names=new Set(pack.cart.map(t=>t.id));
    assert.equal(names.size,pack.cart.length);
    assert.equal(names.has('Shortbow'),names.has('Arrows (20)'));
    assert.equal(names.has('priest-fire-steel'),names.has('cleric-tinderbox'));
    assert.ok(!names.has('Dagger')&&![...names].some(t=>retained.has(t)));
  }
});
