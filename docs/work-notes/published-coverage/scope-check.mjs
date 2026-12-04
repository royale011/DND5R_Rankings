import assert from 'node:assert/strict';
import {setConcentration,concentrateAfterDamage,holds,siteChange} from './concentration.mjs';
import {healChoice} from './typed_actions.mjs';
import {Actor} from '../tier-adventure-days/trial/actors.mjs';
import {permittedSpell} from './spell_permissions.mjs';
const dice=(...faces)=>({die:()=>faces.shift(),sum:()=>faces.shift(),test:(dc,mod)=>faces.shift()+mod>=dc});
const start=(rules=[],moonList=[])=>({p:{cls:'Wizard',level:14,prime:4,pb:5,save:[0,0,3,7,4,1],publication:{rules,moonList,chassis:{}}},
    special:{pubUsed:{}},used:new Set(),hp:50,channel:1,spent:0,bonus:true,con:'',can:()=>null});
const n=start([{kind:'concentration',maximum:2}],['Moonbeam','Greater Invisibility']);
setConcentration(n,'Moonbeam');setConcentration(n,'Greater Invisibility');
assert.equal(n.channel,0);assert.ok(holds(n,'Moonbeam')&&holds(n,'Greater Invisibility'));
concentrateAfterDamage(n,12,dice(15,3));assert.equal(n.con,'');assert.equal(n.special.secondCon,undefined);
const wrong=start([{kind:'concentration',maximum:2}],['Moonbeam']);
setConcentration(wrong,'Moonbeam');setConcentration(wrong,'Fly');assert.equal(wrong.channel,1);assert.ok(!holds(wrong,'Moonbeam'));
const tech=start([{task:'externalConcentration'}]);siteChange(tech,{kit:true});
setConcentration(tech,'Fly');setConcentration(tech,'Web');concentrateAfterDamage(tech,20,dice(1));
assert.ok(!holds(tech,'Fly')&&holds(tech,'Web'));siteChange(tech,{deviceLost:true});assert.ok(!holds(tech,'Web'));
const p=start();p.can=n=>n==='Flawed Reconstruction'?['slot',5]:null;p.pay=()=>true;
const dying={p:{hp:4},hp:0};
let q=healChoice(p,5,4,true,false,dice(22,29),4,0);assert.ok(q);
let h=q.run(dying);dying.hp+=h;assert.deepEqual([dying.hp,dying.p.hp],[1,1]);
assert.equal(healChoice(p,5,12,true,false,dice(25,32),30,18),null);
const other={p:{hp:30},hp:18};p.can=n=>n==='Flawed Reconstruction'?['slot',2]:null;
q=healChoice(p,5,12,true,false,dice(7,20),30,18);other.hp+=q.run(other);assert.deepEqual([other.hp,other.p.hp],[23,23]);
const record={level:1,time:{unit:'action'},material:false,conc:false,ritual:false};
const book='ValdaPlayerPack2',spell='Flawed Reconstruction';
const a=Object.assign(Object.create(Actor.prototype),{p:{cls:'Wizard',publication:{books:[],conditionalSlot:[],rules:[],chassis:{}},
  free:new Set(),arcanum:new Set(),mastery:new Set(),ritual:new Set(),gear:new Set(),stored:''},
  w:{spells:{[spell]:{...record,permissionBooks:{[book]:record}}},clericSet:new Set()},hp:20,slots:[0,0,0,0,0,0,0,0,1],
  used:new Set(),prepared:new Set(['Wish']),special:{}});
assert.equal(permittedSpell(a,spell),null);assert.equal(a.can(spell),null);
a.p.publication.books=[book];assert.deepEqual(a.can(spell),['wish',1]);
a.p.publication.books=[];a.prepared.add(spell);a.slots=[0,0,0,0,1];assert.deepEqual(a.can(spell),['slot',5]);
console.log('同书施法、两份合法专注、维持失败与设备丢失、按实际环级治疗的控制全部通过。');
