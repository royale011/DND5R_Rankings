// Exact footprint of a single, read-only movement proposal. Coordinates in
// the search are offsets from the mover. Execution always consults live bodies.
import assert from 'node:assert/strict';
import {check,count,pool} from './pool.mjs';
const proposals=pool('plan',8192);
const templates=new Map();
const HARD=4, TAKEN=1, SLOW=2, WALL=8;
const half=x=>Number.isSafeInteger(x*2)&&Math.abs(x)<4096;
function geometry(n) {
  let g=templates.get(n);
  if(g)return g;
  const width=2*n+1, size=width*width, edges=new Array(size), dx=[],dy=[];
  for(let i=0;i<size;i++){
    const x=Math.floor(i/width),y=i%width;
    dx.push(5*(x-n));dy.push(5*(y-n));
    const links=edges[i]=[];
    for(let u=-1;u<=1;u++)for(let v=-1;v<=1;v++){
      if(!(u||v)||x+u<0||y+v<0||x+u>=width||y+v>=width)continue;
      links.push(i+u*width+v, u&&v ? i+u*width : -1, i+v);
    }
  }
  g={n,width,size,edges,dx,dy,centre:n*(width+1)};
  templates.set(n,g);
  return g;
}

// Walls block passage. An ally may be crossed but not occupied. Enemy passage
// and extra cost have separate bits. A dead or unseen body never enters here.
function project(g,r,known,buildings,bodies,linked,hostile,able){
  const mask=new Uint8Array(g.size);
  const {n,width}=g;
  function add(b,building){
    if(!half(b.xy[0])||!half(b.xy[1])||!half(b.width)||b.width<=0)return false;
    const x=b.xy[0]-r.xy[0],y=b.xy[1]-r.xy[1],a=(b.width+r.width)/2;
    // Strict inequality reproduces the sealed overlap() for half-foot inputs.
    const lo=Math.max(-n,Math.floor((x-a)/5)+1),hi=Math.min(n,Math.ceil((x+a)/5)-1);
    const low=Math.max(-n,Math.floor((y-a)/5)+1),high=Math.min(n,Math.ceil((y+a)/5)-1);
    if(lo>hi||low>high)return true;
    const enemy=!building&&hostile(r,b);
    const flag=building?HARD|WALL:TAKEN|(enemy?SLOW:0)|
      (enemy&&able(b.actor)&&Math.abs(b.width-r.width)<10?HARD:0);
    for(let i=lo;i<=hi;i++)for(let j=low;j<=high;j++){
      const at=(i+n)*width+j+n;
      if(!(mask[at]&WALL))mask[at]|=flag;
    }
    return true;
  }
  for(const b of buildings)if(b.hp>0&&!add(b,true))return null;
  for(const b of bodies)
    if(!linked.has(b.id)&&known.has(b.id)&&!b.actor.dead&&!b.departed&&!add(b,false))return null;
  return mask;
}
const ascending=(a,b)=>a-b;
// An independent target may ask about the same movement envelope. Build
// each layer only if someone actually has to look that far. The scratch
// belongs to the worker and stores distances, not a prior turn or a plan.
const fields=pool('field',384);
const share=process.env.SIGHT_WAVE==='yes';
function create(g,initial){
  const {n,centre}=g;
  const costs=new Uint8Array(2*g.size).fill(255);
  const parents=new Uint16Array(2*g.size);
  const layers=Array.from({length:n+1},()=>[]);
  const start=2*centre+initial;
  costs[start]=0;layers[0].push(start);
  return {costs,parents,layers,start,last:0};
}
function grow(g,mask,rule,front,spent){
  const {edges,n}=g;
  const {costs,parents,layers}=front;
  for(const here of layers[spent]){
    if(costs[here]!==spent)continue;
    const i=here>>1,carry=here&1;
    const choices=edges[i];
    for(let q=0;q<choices.length;q+=3){
      const j=choices[q],side=choices[q+1];
      if(mask[j]&HARD || side>=0 && ((mask[side]|mask[choices[q+2]])&HARD))continue;
      const alternate=rule==='alternating'&&side>=0;
      const next=2*j+(alternate?1-carry:carry);
      const amount=(alternate&&carry?2:1)*(mask[j]&SLOW?2:1);
      const cost=spent+amount;
      if(cost>n||cost>=costs[next])continue;
      parents[next]=here;costs[next]=cost;layers[cost].push(next);
    }
  }
  layers[spent+1].sort(ascending);
  front.last=spent+1;
}
function search(g,mask,rule,initial,goalX,goalY,desired,price,terrain){
  const {n,dx,dy}=g;
  const front=share&&g.size<=841?fields(terrain,()=>create(g,initial)):create(g,initial);
  const {costs,parents,layers,start}=front;
  const queries=[];
  let best=-1,score=Infinity,tie=Infinity;
  for(let spent=0;spent<=n;spent++){
    const layer=layers[spent];
    for(const here of layer){
      if(costs[here]!==spent)continue;
      const i=here>>1;
      queries.push(i);
      const err=Math.max(0,price(dx[i],dy[i])-desired);
      if(!(mask[i]&TAKEN)){
        const d=Math.abs(dx[i]-goalX)+Math.abs(dy[i]-goalY);
        if(err<score || (err===score && (spent<costs[best] ||
            spent===costs[best] && (d<tie || d===tie && here<best)))){
          best=here;score=err;tie=d;
        }
      }
    }
    if(!score)break;
    if(spent===front.last&&spent<n)grow(g,mask,rule,front,spent);
  }
  const steps=[];
  for(let v=best;v>=0&&v!==start;v=parents[v]){
    const i=v>>1;
    steps.push([dx[i],dy[i],5*(costs[v]-costs[parents[v]])]);
  }
  return {steps:steps.reverse(),queries};
}

export function walk({r,known,linked,buildings,bodies,hostile,able,prior,budget,desired,goal,point,subject,offset,rule,estimate,reference}){
  const x=r.xy[0],y=r.xy[1],n=Math.floor(budget/5);
  const terms=[x,y,r.width,goal.xy[0],goal.xy[1],point.xy[0],point.xy[1],point.width,point.z??0,subject.width,subject.z??0,offset[0],offset[1]];
  if(!Number.isFinite(budget)||n<0||n>24||!Number.isFinite(desired)||!terms.every(half)||
      (prior!==0&&prior!==1)||(rule!=='square'&&rule!=='alternating')){
    count('unbound');return reference(estimate);
  }
  const g=geometry(n),mask=project(g,r,known,buildings,bodies,linked,hostile,able);
  if(!mask){count('unbound');return reference(estimate);}
  const gx=goal.xy[0]-x,gy=goal.xy[1]-y;
  const terrain=rule+prior+'/'+n+':'+String.fromCharCode(...mask);
  const sig=[desired,gx,gy,point.xy[0]-x,point.xy[1]-y,point.width,point.z??0,
             r.width,subject.width,subject.z??0,offset[0],offset[1]].join('/')+':'+terrain;
  const pos=[x,y];
  let created=false;
  const plan=proposals(sig,()=>{
    created=true;
    return search(g,mask,rule,prior,gx,gy,desired,(a,b)=>{
      pos[0]=x+a;pos[1]=y+b;
      return estimate(pos);
    },terrain);
  });
  // Range measurements are part of the observed trace, even if identical.
  if(!created)for(const i of plan.queries){
    pos[0]=x+g.dx[i];pos[1]=y+g.dy[i];estimate(pos);
  }
  const path=plan.steps.map(([a,b,cost])=>({p:[x+a,y+b],cost}));
  if(check){
    let k=0;
    const expected=reference(p=>{
      const i=plan.queries[k++];
      assert.deepEqual([x+g.dx[i],y+g.dy[i]],p);
      // The caller supplies a side-effect-free twin for this verification.
      return pointRange(subject,offset,p,point,rule);
    });
    assert.equal(k,plan.queries.length);
    assert.deepEqual(path,expected);
  }
  return path;
}
function pointRange(body,offset,p,b,rule){
  const extra=(body.width+b.width)/2-5;
  const x=Math.max(0,Math.abs(p[0]+offset[0]-b.xy[0])-extra);
  const y=Math.max(0,Math.abs(p[1]+offset[1]-b.xy[1])-extra);
  const z=Math.abs((body.z??0)-(b.z??0)),far=Math.max(x,y,z);
  return far+(rule==='square'?0:5*Math.floor((x+y+z-far-Math.min(x,y,z))/10));
}
