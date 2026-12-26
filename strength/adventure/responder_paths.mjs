// Map 1.2. Connector cells and starting ranks are declared scenario choices.
// No player state, future checks or scores are accepted by dispatch().
import assert from 'node:assert/strict';

export const posts={
  'den-goblin-1':[5,5], 'den-goblin-2':[4,5], 'den-goblin-3':[3,5],
  'den-goblin-4':[2,5], 'den-goblin-5':[1,5],
  'pool-b':[22,4],'pool-a':[24,7],courier:[23,6],
  'guard-a':[24,15],'guard-b':[25,13],
  'patrol-1':[13,5],'patrol-2':[14,4],'patrol-3':[15,3],'patrol-4':[16,3],
};
const west=['den-goblin-1','den-goblin-2','den-goblin-3','den-goblin-4','den-goblin-5'];
const east=['pool-b','pool-a','courier'], high=['guard-a','guard-b'];
export const priority={
  call:['pool-b','guard-a',west[0],'pool-a',...west.slice(1),'courier'],
  listen:['pool-b','guard-a',west[0],'pool-a',...west.slice(1),'courier'],
  barracks:[...west,...east,'guard-a'],
  pools:[...east,west[0],'guard-a',...west.slice(1)],
  avoid:[...east,'guard-a'],
  delay:['pool-b','guard-a',west[0],'pool-a',...west.slice(1),'courier'],
};
export function home(id){
  assert.ok(Object.hasOwn(posts,id));
  return west.includes(id)?'h6':east.includes(id)?'h7':high.includes(id)?'h8':'patrol';
}
export const landing=[[11,9],[12,9],[11,8],[12,8]];
const run=[[17,3],[16,3],[15,3],[14,4],[13,5],[12,6],[12,7],[12,8]];
const paths={
  'pool-a':[[24,7],[23,7],[22,7],[21,6],[20,6],[19,5]],
  'pool-b':[[22,4],[21,4],[20,4],[19,4]],
  courier:[[23,6],[22,6],[21,6],[20,6],[19,5]],
  'guard-a':[[24,15],[23,15],[22,14],[21,14],[20,13],[19,12],[19,11]],
  'guard-b':[[25,13],[24,13],[23,12],[22,12],[21,12],[20,12],[19,12],[19,11]],
};
export function pathTo(id,slot){
  const source=home(id),[x,y]=posts[id];
  if(source==='h8')return [...paths[id],[17,11]];
  const [gx,gy]=landing[slot];
  if(source==='h6'){
    const list=Array.from({length:7-x},(_,i)=>[x+i,y]);
    return [...list,[7,5],[8,6],[9,6],[10,6],[11,6],[11,7],[gx,8],...(gy===8?[]:[[gx,9]])];
  }
  const prefix=source==='patrol'?[]:[...paths[id],...(id==='pool-b'?[]:[[19,4]]),[19,3],[18,3]];
  const i=source==='patrol'?run.findIndex(p=>p[0]===x&&p[1]===y):0;
  assert.ok(i>=0);
  return [...prefix,...run.slice(i),...(gy===8&&gx===12?[]:[[gx,gy]])];
}
export function cost(grid,a,b,phase){
  assert.ok(['square','alternating'].includes(grid));
  if(a[0]===19&&a[1]===11&&b[0]===17&&b[1]===11)return {feet:60,phase,kind:'shaft'};
  const dx=Math.abs(a[0]-b[0]),dy=Math.abs(a[1]-b[1]);
  assert.equal(Math.max(dx,dy),1);
  const diag=dx*dy;
  const rubble=b[0]===7&&b[1]===5||b[0]===10&&b[1]===6;
  const fee=5+5*Number(rubble)+5*Number(grid==='alternating'&&diag&&phase%2===1);
  return {feet:fee,phase:phase+diag,kind:rubble?'rubble':'walk'};
}
export function dispatch({policy,wanted,grid,heard,available}){
  assert.ok(Number.isInteger(wanted)&&wanted>=1&&wanted<=4&&Object.hasOwn(priority,policy));
  let next=0;
  const line=[];
  for(const id of priority[policy]){
    if(line.length>=wanted)break;
    if(!available.includes(id)||!heard.includes(id))continue;
    const slot=home(id)==='h8'?-1:next;
    const path=pathTo(id,slot);
    let travel=0,phase=0,turn=1;
    for(let i=1;i<path.length;i++){
      let t=cost(grid,path[i-1],path[i],phase);
      if(t.feet+travel>60){turn++;travel=0;t=cost(grid,path[i-1],path[i],0);}
      travel+=t.feet;phase=t.phase;
    }
    if(turn>2)continue;
    line.push({id,slot,path});
    if(slot!==-1)next++;
  }
  return line;
}
// The original nine seats keep their relative order, including tied seconds.
export function clock(){
  let round=0,old=0;
  return b=>{
    assert.equal(b.count,23);
    if(b.round!==round){round=b.round;old=0;}
    if(b.index>=19)return Math.max(0,old-1);
    return old++;
  };
}
export function approach(p){return p[1]<11&&p[0]<=12;}
export function mouth(p){return p[1]===11&&p[0]>=10&&p[0]<=12;}
export function link(p,q){
  if(!approach(p)&&!approach(q))return true;
  if(approach(p)&&approach(q))return true;
  const near=approach(p)?p:q,far=approach(p)?q:p;
  return near[1]===10&&mouth(far);
}
// From the stream bend the sentry sees the lip but not the far bank.
// Coming around the corner to inspect more is a distinct movement.
export function sight(p,q,illuminated){
  if(approach(p)&&approach(q))return illuminated;
  const far=approach(p)?q:p;
  return mouth(far)&&illuminated;
}
