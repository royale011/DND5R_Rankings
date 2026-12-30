// Authored five-foot approaches. The existing H8 map uses tile indices;
// the front maps use feet. No conversion between the two coordinate spaces.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
const code=p=>p.join('/');
const maps=new Map();

export function reach(rule,p,q){
  assert.ok(p.length===3&&q.length===3&&['square','alternating'].includes(rule));
  const [a,b]=p.map((x,i)=>Math.abs(x-q[i])).sort((x,y)=>y-x);
  return a+(rule==='alternating'?5*Math.floor(b/10):0);
}
function floor(room){
  if(maps.has(room))return maps.get(room);
  const grid=new Map();
  const add=p=>grid.set(code(p),{p,edges:[]});
  assert.ok(room==='road'||room==='h6');
  const last=room==='road'?60:20;
  for(let x=-10;x<=last;x+=5)for(let y=-15;y<=15;y+=5)add([x,y,0]);
  // Same ten-foot rise, two steep five-foot steps. The lip of the upper
  // ledge borders the stair. No extra access across the escarpment.
  if(room==='h6'){
    add([25,0,5]);
    for(let y=-5;y<=5;y+=5)add([30,y,10]);
  }
  for(const a of grid.values())for(const b of grid.values()){
    const offsets=a.p.map((v,i)=>Math.abs(v-b.p[i]));
    if(Math.max(...offsets)!==5)continue;
    if(offsets[2]&&[a.p,b.p].some(t=>!t[2]&&t[1]!==0))continue;
    a.edges.push({next:b,diag:offsets.filter(Boolean).length>=2,stair:!!offsets[2]});
  }
  maps.set(room,grid);return grid;
}
export function validatePosition(room,point,people){
  const g=floor(room);
  assert.ok(g.has(code(point)));
  assert.equal(new Set(people.map(x=>code(x.xy))).size,people.length);
  assert.ok(people.every(x=>g.has(code(x.xy))&&code(point)!==code(x.xy)));
}
export function plan(room,rule,start,goal,people,limit,desired,disengage,seed,when,id){
  const g=floor(room),here=g.get(code(start));
  validatePosition(room,start,people);
  const bodies=new Map(people.map(unit=>[code(unit.xy),unit]));
  const threats=disengage?[]:people.filter(v=>v.block);
  const origin={cell:here,cost:0,phase:0,path:[start],steps:[]};
  const price=new Map([[code(start)+'/0',0]]);
  const queue=[origin];
  let best=Infinity,expense=Infinity,choices=new Map();
  while(queue.length){
    queue.sort((x,y)=>x.cost-y.cost);
    const u=queue.shift(),at=u.cell.p;
    if(best===0&&u.cost>expense)break;
    if(price.get(code(at)+'/'+u.phase)!==u.cost)continue;
    if(!bodies.has(code(at))){
      const delta=Math.max(0,reach(rule,at,goal)-desired);
      if(delta<best||(delta===best&&u.cost<expense)){
        best=delta;expense=u.cost;choices.clear();
      }
      if(delta===best&&u.cost===expense&&!choices.has(code(at)))choices.set(code(at),u);
    }
    if(!best||u.cost>=limit)continue;
    for(const edge of u.cell.edges){
      const p=edge.next.p,target=bodies.get(code(p));
      if(target?.block||target?.hostage)continue;
      if(threats.some(h=>reach(rule,at,h.xy)<=5&&reach(rule,p,h.xy)>5))continue;
      const diagonal=edge.diag&&rule==='alternating';
      const extra=diagonal&&u.phase?5:0;
      const cost=5+extra+5*Number(!!target?.rough||edge.stair);
      const total=u.cost+cost,phase=diagonal?1-u.phase:u.phase;
      const key=code(p)+'/'+phase;
      if(total>limit||total>=(price.get(key)??Infinity))continue;
      price.set(key,total);
      queue.push({cell:edge.next,cost:total,phase,path:[...u.path,p],steps:[...u.steps,cost]});
    }
  }
  const peers=[...choices.keys()].sort();
  const pick=face(seed,peers.length,'front-landing',room,when,id,goal);
  const selected=choices.get(peers[pick-1]);
  validatePosition(room,selected.cell.p,people);
  return {point:selected.cell.p,feet:selected.cost,path:selected.path,steps:selected.steps,peers,pick};
}
