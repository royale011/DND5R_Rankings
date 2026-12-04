import assert from 'node:assert/strict';
import {mobileControl} from './field_control.mjs';
import {taskCantrip,callWildScout,hasScout} from './task_permissions.mjs';
import {preparedFormulas} from '../tier-adventure-days/trial/actors.mjs';

function actor(cls,weapons=[]){
  return {p:{cls,level:20,pb:6,stat:[2,5,2,0,2,0],prime:2,flags:{},atts:2,
    known:new Set(),ritual:new Set(),mastery:new Set(),publication:{weapon:weapons}},
    bonus:true,react:true,hp:100,spent:0,used:new Set(),special:{},slots:[]};
}
const target={size:'M',ac:22,str:4,dex:4,dc:19,dexFail:.7};
const bow={name:'Longbow',range:150,longRange:600,hit:11,mastery:'Slow'};
const result=(a,gap,roll=11,enemySaves=true,foe=target)=>mobileControl({party:[a],r:{}},foe,gap,()=>roll,()=>enemySaves);
assert.equal(result(actor('Blood Hunter',[bow]),60),true);
assert.equal(result(actor('Unrelated chassis',[bow]),60),true);
assert.equal(result(actor('Unrelated chassis',[{...bow,mastery:'Vex'}]),60),false);
assert.equal(result(actor('Unrelated chassis',[bow]),60,1),false);
assert.equal(result(actor('Unrelated chassis',[bow]),60,20),true);
assert.equal(result(actor('Unrelated chassis'),5,12,false),true);
assert.equal(result(actor('Unrelated chassis'),30,12,false),false);
assert.equal(result(actor('Unrelated chassis'),5,12,false,{...target,size:'G'}),false);

const d=actor('Druid');d.wild=1;d.p.level=3;d.prepared=new Set();
assert.equal(hasScout(d),false);
assert.equal(callWildScout(d),true);
assert.equal(d.wild,0);assert.equal(d.spent,1);assert.equal(hasScout(d),true);
const noFunds=actor('Druid');noFunds.wild=0;
assert.equal(callWildScout(noFunds),false);
const mage=actor('Psion');mage.p.known.add('Mending');
assert.equal(taskCantrip(mage.p,'Mending',0),true);
assert.equal(taskCantrip(mage.p,'Guidance',0),false);

const p={formulaBook:{chosen:{Heal:6,Resurrection:7},shelf:{Heal:6,'Chain Lightning':6,Resurrection:7,'Plane Shift':7}},
  arcanum:new Set(['Heal','Resurrection'])};
const initial=new Set(['Shield','Heal','Resurrection']);
const [cold]=preparedFormulas(p,0,0,initial,['Chain Lightning','Plane Shift']);
assert.deepEqual([...cold],['Heal','Resurrection']);
const [ready,known]=preparedFormulas(p,0,3,initial,['Chain Lightning','Plane Shift']);
assert.deepEqual([...ready].sort(),['Chain Lightning','Resurrection']);
assert.equal(known.has('Heal'),false);assert.equal(initial.has('Heal'),true);
console.log('Common mobile/immobile target, natural rolls, named cantrip, paid scout and one-formula preparation controls passed.');
