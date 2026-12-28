// Compare the proposed reads independently of the simulation runners.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {test} from 'node:test';
import {lengthOf,proposals,totals,visible} from '../tools/adventure_dispatch/terrain.mjs';
import {prefixAudit,sameData} from '../tools/adventure_dispatch/history.mjs';

test('an intact tent blocks a different view from a destroyed one',()=>{
 const a={id:'lead',xy:[0,0],z:0,width:5,height:6,actor:{prone:false}};
 const b={...a,id:'target',actor:{prone:false},xy:[5,5]};
 const walls=['western-tent','eastern-tent'].map((id,i)=>({id,xy:[i?62.5:-62.5,2.5],width:10,height:8,z:0,hp:1}));
 const query=()=>visible(a,b,walls,()=>[...a.xy,...b.xy,b.actor.prone,a.height,b.width,walls[0].hp].join('/'));
 const first=query();
 assert.equal(query(),first);
 assert.equal(totals().sightReuse,1);
 for(const change of [()=>b.xy[1]+=5,()=>b.actor.prone=true,()=>a.height=8,()=>b.width=15,()=>walls[0].hp=0]){
    const old=query();
    change();
    assert.notEqual(query(),old);
 }
 const previous=totals().sightNew;
 walls[1].width=20;
 query();assert.equal(totals().sightNew,previous);
});
test('reapply every range query, never share mutable route points',()=>{
 let n=0;
 const lengths=xy=>{n++;return xy[0];};
 const gen=estimate=>{estimate([5,5]);estimate([15,5]);return [{p:[5,5],cost:10}];};
 const terms=[1,15,5];
 const first=proposals(terms,lengths,gen);
 first[0].p[0]=35;
 const again=proposals(terms,lengths,gen);
 assert.equal(n,4);
 assert.equal(again[0].p[0],5);
 assert.throws(()=>proposals(terms,()=>0,gen));
 assert.deepEqual(proposals([0,15,5],lengths,()=>[]),[]);
});
test('new observations are isolated by measurement rule and altitude',()=>{
 const a=[0,0,0],b=[10,10,0];
 assert.equal(lengthOf('square',a,b,()=>10),10);
 assert.equal(lengthOf('alternating',a,b,()=>15),15);
 b[2]=20;
 assert.equal(lengthOf('square',a,b,()=>20),20);
 assert.equal(lengthOf('square',b,a,()=>20),20);
 assert.throws(()=>lengthOf('unreviewed',b,a,()=>{throw Error('use reference')}));
});
test('the short prefix, different last events and a different history all produce the exact original digest',()=>{
 const allowed=new WeakSet();
 const issue=i=>{const entry=Object.freeze({i,k:'local'});allowed.add(entry);return entry;};
 const check=prefixAudit(x=>allowed.has(x),'local','original');
 const original=x=>createHash('sha256').update(JSON.stringify(x).replaceAll('local','original')).digest('hex');
 const log=Array.from({length:257},(_,i)=>issue(i));
 for(const x of [[],log,log.slice(0,128),log.slice(0,73),log.slice(0,13),
   [...log.slice(0,204),issue(300)],log.slice(0,251),log.map((v,i)=>i===42?issue(430):v),log]){
   assert.equal(check.digest(x),original(x));
 }
 const note=Object.freeze({a:{v:1}});
 const first=check.digest([note]);note.a.v++;
 assert.notEqual(check.digest([note]),first);
 assert.ok(check.stats().reused>0);
});
test('same revision alone never validates changed slots or observations',()=>{
 const a={version:3,state:{slots:[2,1],moving:0,seen:['ridge']}};
 assert.equal(sameData(a,structuredClone(a)),true);
 for(const alter of [x=>x.state.slots.reverse(),x=>x.state.seen.push('guard'),x=>x.state.moving=-0,x=>delete x.state.slots[1]]){
   const shadow=structuredClone(a);alter(shadow);assert.equal(sameData(a,shadow),false);
 }
 assert.equal(sameData(new Set([1]),new Set([2])),false);
});
