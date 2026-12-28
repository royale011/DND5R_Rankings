import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFile,writeFile,mkdtemp,rm} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import {tmpdir} from 'node:os';
import {walk} from '../tools/adventure_sight/streets.mjs';
import {begin} from '../tools/adventure_sight/pool.mjs';
import {reuse,resources} from '../tools/adventure_sight/payment.mjs';
import {predict} from '../tools/adventure_sight/decisions.mjs';
import {optical,topology} from '../tools/adventure_sight/optics.mjs';
const source=resolve('strength/adventure');
let state=35164823;
function int(top){state=(Math.imul(state,1664525)+1013904223)>>>0;return state%top}
async function temp(names,rule,fn){
  const root=await mkdtemp(join(tmpdir(),'adventure-map-'));
  try{
    for(const file of names)await writeFile(join(root,file),await readFile(join(source,file)));
    await writeFile(join(root,'aftermath_config.mjs'),"export const plan='care',mode="+JSON.stringify(rule));
    return await fn(file=>import(pathToFileURL(join(root,file))));
  }finally{await rm(root,{recursive:true,force:true})}
}
const hostile=(a,b)=>a.team!==b.team;
const able=a=>a.hp>0&&!a.dead;
const overlap=(a,b)=>[0,1].every(k=>Math.abs(a.xy[k]-b.xy[k])<(a.width+b.width)/2-1e-8);
function point(r,at){return {...r,xy:at}}
function exact(r,at,known,view) {
  const p=point(r,at);
  if(view.buildings.some(b=>b.hp>0&&overlap(p,b)))return {hard:['building'],contacts:[]};
  const contacts=view.bodies.filter(b=>!view.linked.has(b.id)&&known.has(b.id)&&!b.actor.dead&&!b.departed&&overlap(p,b));
  return {contacts,hard:contacts.filter(b=>hostile(r,b)&&able(b.actor)&&Math.abs(r.width-b.width)<10)};
}
function unit(id,size,x,y,t=0){
  const width=5*size,off=size%2?0:2.5;
  return {id,team:t,actor:{hp:1},width,xy:[x+off,y+off],z:0,height:5};
}
for(const rule of ['square','alternating']){
  test('independent costs, corners, known bodies and tie order / '+rule,async()=>{
    await temp(['aftermath_distance.mjs','aftermath_street.mjs'],rule,async load=>{
      const {planWalk}=await load('aftermath_street.mjs'),{range,counts,reset}=await load('aftermath_distance.mjs');
      for(let i=0;i<360;i++){
        const r=unit('self',1+int(3),int(6)*5,int(6)*5);
        const rider=i%3===0, subject=rider?unit('rider',1,0,0):r;
        const offset=rider&&r.width===10?[2.5,-2.5]:[0,0];
        const goal=unit('goal',1+int(3),int(14)*5-15,int(14)*5-15);
        const b=Array.from({length:9},(_,k)=>unit('b'+k,1+int(3),int(10)*5-10,int(10)*5-10,int(2)));
        b[0].actor.dead=true;b[2].actor.hp=0;b[3].departed=true;
        const wall=unit('wall',2,10,0);wall.hp=i%2;
        const known=new Set(b.slice(0,-1).map(a=>a.id));
        const q={r,subject,offset,known,linked:new Set(['self','b7']),buildings:[wall],bodies:b,hostile,able,rule,
          prior:i%2,budget:[0,5,15,20,30,45,60,32][i%8],goal,desired:5*(i%6),point:i%7?goal:unit('pit',2,10,20)};
        const reference=estimate=>{
          const result=[];
          planWalk(q.r,q.known,(a,p,k)=>exact(a,p,k,q),hostile,result,q.budget,q.prior,q.goal,q.desired,estimate);
          return result;
        };
        const estimate=p=>range(point(q.subject,[p[0]+q.offset[0],p[1]+q.offset[1]]),q.point);
        for(let turn=0;turn<4;turn++){
          begin(1000+i*4+turn);
          if(turn===1){b[8].xy[0]-=5;} // unseen; never opens a new cue
          if(turn===2){known.add('b8');wall.hp=1-wall.hp;q.prior=1-q.prior;}
          if(turn===3){q.budget+=5;b[2].actor.hp=1;r.xy[1]-=5;}
          reset();const target=reference(estimate),ledger=counts();reset();
          const actual=walk({...q,estimate,reference});
          assert.deepEqual(actual,target);
          assert.deepEqual(counts(),ledger);
          if(actual.length)actual[0].p[0]=1e6;
        }
      }
    });
  });
  test('live query replay and a changed obstacle / '+rule,async()=>{
    await temp(['aftermath_distance.mjs','aftermath_crown.mjs'],rule,async load=>{
      const {walks}=await load('aftermath_crown.mjs');
      const start={x:1,y:0,w:1,zone:'F2'};
      for(let i=0;i<38;i++){
        const walkState=walks();
        const obstacles=new Set([[2,3],[1,2],[2,0],[3,1]].slice(0,i%5).map(p=>p.join('/')));
        const seen=[];
        const goal=p=>{seen.push(['goal',p.x,p.y]);return p.y===i%6};
        const free=p=>{seen.push(['free',p.x,p.y]);return Math.abs(p.x)<=3&&Math.abs(p.y)<=3&&!obstacles.has(p.x+'/'+p.y)};
        const solve=(a,b)=>walkState.next('member',start,a,b);
        const expected=solve(goal,free);const trace=seen.splice(0);
        const result=predict(start,0,rule,goal,free,solve);
        assert.deepEqual(result,expected);
        assert.deepEqual(seen,trace);
        if(result)result.y=-11;
      }
    });
  });
}
test('time, blocker height, stance, partial cover and independent doors',async()=>{
  const body=await readFile(join(source,'steading_geometry.mjs'),'utf8');
  const mod=await import('data:text/javascript;base64,'+Buffer.from(body+'\nexport {rayBox};').toString('base64'));
  const compare=optical(mod.rayBox);
  const person=(x,y,z)=>({xy:[x,y,z],width:5,height:6,actor:{prone:false}});
  const a=person(0,0,0),b=person(50,5,0),o=person(25,0,0);
  for(let i=0;i<1500;i++){
    begin(i);
    b.xy[2]=int(4)*5; b.actor.prone=i%3===0;
    o.xy[1]=int(25)-12; o.height=int(18)+1; o.bodyWidth=1+int(14);
    o.surface=int(3)*2; o.actor.prone=i%5===0;
    const bodies=[a,b,o,person(12,1,0)];
    assert.equal(compare(a,b,bodies,mod.creatureCover),mod.creatureCover(a,b,bodies).total);
    assert.equal(compare(b,a,bodies,mod.creatureCover),mod.creatureCover(b,a,bodies).total);
  }
  for(const span of [15,30,15]){
    const g=mod.makeGeometry({bridgeSpan:span});
    const route=topology(g.graph,[false,span]);
    const trip=route('road','exit',g.route),answer=g.route('road','exit');
    assert.deepEqual(trip,answer);
    assert.equal(g.route('road','exit',e=>!e.gate),null);
    assert.ok(trip.every((step,k)=>step.edge===answer[k].edge));
    trip.length=0;
    assert.ok(route('road','exit',g.route).length);
  }
});
test('one changed slot, reservation, preparation, item owner or grant forces fresh computation',()=>{
  const saved=new WeakSet();let n=0;
  const make=p=>{n++; const value=structuredClone({state:p[4]});saved.add(value);return value};
  const read=reuse(make,x=>saved.has(x),assert.deepEqual,false);
  const p=[0,0,0,0,{slots:[1,3],inventory:{holder:'x'},prepared:['Light'],resources:resources({channel:2}),reserve:true}];
  const a=read(p);assert.equal(read(p),a);assert.equal(n,1);
  for(const edit of [
    t=>{t[4].slots[0]--}, t=>{t[4].reserve=false}, t=>{t[4].prepared.push('Healing Word')},
    t=>{t[4].inventory.holder='y'}, t=>{t[4].resources.channel--}, t=>{t[2]++},
    t=>{t[4].newField=true},t=>{t[4].slots.extra='unsupported'}
  ]){
    const before=read(p);edit(p);const after=read(p);
    assert.notEqual(before,after);assert.deepEqual(after.state,p[4]);
  }
});
