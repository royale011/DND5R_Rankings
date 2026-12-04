import assert from 'node:assert/strict';
import * as steel from './steel_runtime.mjs';

const dice={die:s=>s,sum:(n,s)=>n*s};
function actor(level=15){return {p:{cls:'Artificer',short:'Battle Smith',level,stat:[0,3,3,5,0,0],pb:5,hp:95,gear:new Set()},
  special:{ownerTurns:1},hp:95,bonus:true,slots:[2,1],spells:[],prepared:new Set(),can:()=>null,dead:false};}
const harm=(target,hp)=>{target.hp=Math.max(0,target.hp-hp);};
const heal=(target,hp)=>{target.hp=Math.min(target.p.hp,target.hp+hp);};
const owner=actor(),target={m:{ac:17,type:'creature'},hp:250},party=[owner];
const day={party,rd:[dice],battleIds:[0],combatReach:55,w:{}};
steel.encounter(day,{ids:[0],reach:55},[target],[]);steel.approach(owner);
assert.equal(steel.command(day,0,target,false,'bonus',()=>2,harm,heal),false);
assert.equal(owner.bonus,true);assert.equal(target.hp,250);
steel.approach(owner);assert(steel.command(day,0,target,false,'replace',()=>2,harm,heal));
assert.equal(owner.bonus,true);assert.equal(owner.special.jolt,1);assert.equal(target.hp,250-(2*8+7)-8*6);
assert.equal(steel.command(day,0,target,false,'bonus',()=>2,harm,heal),false);
steel.jolt(day,0,target,2,true,harm,heal);assert.equal(owner.special.jolt,1);
const patient={p:{hp:90},hp:0,dead:false};party.push(patient);
steel.approach(owner);assert(steel.command(day,0,target,true,'bonus',()=>2,harm,heal,patient));
assert.equal(patient.hp,24);assert.equal(owner.special.jolt,2);assert.equal(owner.bonus,false);
const old=target.hp;assert(steel.deflect(day,target,harm));assert.equal(target.hp,old-9);assert(!steel.deflect(day,target,harm));
steel.approach(owner);assert.equal(steel.command(day,0,target,false,'replace',()=>0,harm,heal),true);assert.equal(owner.special.jolt,2);
const named=actor();named.p.named={subclass:{Artificer:'Battle Smith'},class_levels:{Fighter:2,Artificer:9}};
named.p.gear.add('enhanced');named.p.publication={weapon:[{name:'Hand Crossbow'},{name:'Rapier'}]};steel.prepare(named.p);
assert.equal(steel.level(named.p),9);assert(steel.paidWeapon(named,false,named.p.publication.weapon[0]));assert(!steel.paidWeapon(named,true,named.p.publication.weapon[1]));
named.prepared.add('Shining Smite');named.can=()=>['slot',2];assert.equal(steel.smite(named,target,false,named.p.publication.weapon[0]),null);
assert.equal(steel.smite(named,target,true,named.p.publication.weapon[1])?.[0],'Shining Smite');named.bonus=false;assert.equal(steel.smite(named,target,true,named.p.publication.weapon[1]),null);
const art=actor();art.p.short='';assert.equal(steel.level(art.p),0);assert.equal(steel.position(art,5,null,0),null);
console.log(JSON.stringify({checked:['40-foot approach','one defender action','one shared Jolt','attack critical doubles damage only','actual missing HP','separate defender reaction','miss preserves the pool','magical crossbow and ordinary rapier','named component levels','melee BA Smite','unqualified base Artificer']}));
