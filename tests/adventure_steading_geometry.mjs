import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const actual=process.argv[2]?pathToFileURL(process.argv[2]+'/adventure/steading_geometry.mjs'):new URL('../strength/adventure/steading_geometry.mjs',import.meta.url);
const {makeGeometry,distance,intersects,gap,otherSpaceCost,passageCost,creatureCover,approachPoint,reachDistance}=await import(actual);
const g=makeGeometry();
for(const e of g.edges){assert(Math.abs(e.points.slice(1).reduce((s,p,i)=>s+distance(e.points[i],p),0)-e.length)<1e-8);assert.deepEqual(g.along(e,0),e.points[0]);assert.deepEqual(g.along(e,e.length),e.points.at(-1));assert.deepEqual(g.along(e,e.length,true),e.points[0]);}
assert(Math.abs(g.route('camp','junction2').reduce((n,x)=>n+x.edge.length,0)-1200)<1e-8);
for(const e of g.edges.filter(e=>e.gate&&!['bridge','pit-cover'].includes(e.gate)))assert(e.length<=10+1e-8,'door throat spread across its whole approach corridor');
assert(g.points.pitWest[0]+2.5<=-100,'safe near-side stand overlaps the actual pit');
assert(distance(g.points.pitWest,g.points.cask)<=30);
assert(g.route('camp','cask').some(x=>x.edge.gate==='d33-secret'));
const npc={size:'H',team:'fort'},other={size:'M',team:'party',actor:{hp:8,dead:false}};
assert.deepEqual(otherSpaceCost(npc,other),{pass:true,extra:1});assert.equal(passageCost(npc,{width:10}),2);
assert.equal(otherSpaceCost({size:'M',team:'party'},{...other,team:'party'}).extra,0);
assert.equal(otherSpaceCost({size:'M',team:'party'},{...other,team:'party',actor:{hp:0,dead:true}}).extra,1);
const tall={xy:[0,0,0],width:15,height:16},high={xy:[0,0,10],width:5,height:6};assert(intersects(tall,high));assert.equal(gap(tall,high),0);
assert.equal(gap(tall,{...high,xy:[0,0,18]}),2);
for(const width of [5,10,15])for(const xy of [[40,10,0],[40,40,0],[-17,51,0]]){const a={xy:[0,0,0],width:5,height:6,actor:{hp:1}},b={xy,width,height:9,actor:{hp:1}};for(const desired of [5,10,50]){const p=approachPoint(a,b,desired);assert(p);assert(!intersects({...a,xy:p},b));assert(reachDistance({...a,xy:p},b)<=desired+1e-7);}}
const g15=makeGeometry({bridgeSpan:15});assert.equal(g15.edges.find(e=>e.gate==='bridge').length,15);
console.log('Source geometry primitives: actual polyline length/endpoint, size-based passage, ally exception/dead terrain and height intervals verified; no scene execution claimed.');
