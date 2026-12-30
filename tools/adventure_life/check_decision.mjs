// A ready hero can pass. Knowledge of previous counterspells is a separate input.
import assert from 'node:assert/strict';
import {choose} from './divine_plan.mjs';
const standard={allies:[0,1,2,3,4].map(id=>({id,hp:100,max:100,dead:false,temp:0,near:true,position:id})),owner:4,
 offered:[["Power Word Fortify","grand"],["Mass Cure Wounds","intervention"],["Divine Spark","channel"]],
 main:true,immediate:true,groupHarm:0,incoming:0,retreat:false,held:false,blessed:false,hostileReactionWitnessed:false};
const option=edit=>choose({...structuredClone(standard),...edit});
assert.equal(option({}).via,"hold");
assert.equal(option({groupHarm:4,incoming:98}).via,"grand");
assert.equal(option({groupHarm:4,incoming:98,retreat:true}).via,"hold");
assert.equal(option({groupHarm:4,incoming:98,hostileReactionWitnessed:true}).via,"hold");
assert.equal(option({groupHarm:4,incoming:98,main:false}).via,"hold");
assert.equal(option({groupHarm:4,incoming:98,offered:[["Power Word Fortify","slot"],...standard.offered]}).via,"slot");
const allies=standard.allies.map(a=>({...a,hp:70}));
assert.equal(option({allies}).via,"intervention");
assert.equal(option({allies,hostileReactionWitnessed:true}).via,"channel");
assert.equal(option({allies,offered:[["Mass Cure Wounds","slot"],...standard.offered]}).via,"slot");
assert.equal(option({allies,offered:[]}).via,"hold");
const injured=allies.map(a=>({...a,hp:a.id<2?0:70}));
assert.equal(option({allies:injured,offered:[["Preserve Life","channel"],["Mass Heal","slot"],...standard.offered]}).name,"Preserve Life");
assert.equal(option({allies:injured,offered:[["Mass Heal","slot"],...standard.offered]}).name,"Mass Heal");
console.log("12 conditional actions checked");
