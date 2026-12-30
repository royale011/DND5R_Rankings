// H1, H2 and H3 use one fixed map frame. Only the connectors and the
// position of the shackle are rulings. Distances entering the engine are feet.
import assert from 'node:assert/strict';
const pos=p=>p.join(',');
const equal=(a,b)=>pos(a)===pos(b);
const zone=new Map(),points=new Map(),links=new Map();
const put=(kind,x,y)=>{
  const k=pos([x,y]);
  assert.ok(!zone.has(k));zone.set(k,kind);points.set(k,[x,y]);
};
for(const [y,x,last] of [[12,7,10],[13,5,10],[14,5,9],[15,5,8],[16,5,8],[17,5,8],[18,5,8]])
  for(let i=x;i<=last;i++)put('bank',i,y);
for(const [y,x,last] of [[13,11,12],[14,11,15],[15,10,17],[16,10,18],[17,10,18],[18,10,18]])
  for(let i=x;i<=last;i++)put('post',i,y);
for(const [x,y]of [[11,12],[10,11],[11,11],[12,11]])put('walk',x,y);
for(const [x,y]of [[13,11],[14,11],[15,11],[16,11],[13,10],[14,10],[15,10],[16,10],[13,9],[14,9],[15,9],[14,8],[15,12],[16,12],[17,11]])put('kennel',x,y);
export const tiles=()=>[...points].map(([k,p])=>[zone.get(k),...p]);
export const inside=p=>zone.get(pos(p));
export const atPost=p=>inside(p)==='post';
export const stairs=p=>equal(p,[12,11]);
export const mouth=p=>inside(p)==='walk'&&p[0]<=11&&p[1]===11;
export const rally=p=>inside(p)==='bank'&&p[0]<=6&&p[1]>=16;
export function range(grid,p,q){
  assert.ok(grid==='square'||grid==='alternating');
  const x=Math.abs(p[0]-q[0]),y=Math.abs(p[1]-q[1]);
  return 5*(Math.max(x,y)+(grid==='alternating'?Math.floor(Math.min(x,y)/2):0));
}
function adjacent(p,q){
  if(Math.max(...p.map((x,i)=>Math.abs(x-q[i])))!==1)return false;
  const left=inside(p),right=inside(q);
  if(p[0]!==q[0]&&p[1]!==q[1]&&
      (!inside([p[0],q[1]])||!inside([q[0],p[1]])))return false;
  if(left===right)return true;
  if(right==='kennel'||left==='kennel')return (stairs(p)||stairs(q))&&p[1]===11&&q[1]===11;
  if(right==='post'||left==='post'){
    const [b,c]=left==='post'?[p,q]:[q,p];
    return b[0]===11&&b[1]===13&&c[0]>=10&&c[1]>=12&&c[1]<=13;
  }
  return true;
}
for(const [k,p] of points)links.set(k,[...points.values()].filter(q=>adjacent(p,q)));
export const brush=p=>equal(p,[11,13])||equal(p,[11,14]);
export function cover(p,q){
  return (atPost(q)&&p[0]<=8)?5:0;
}
export function line(p,q,light,sun=false){
  if(inside(q)==='kennel'||inside(p)==='kennel'){
    const outer=inside(q)==='kennel'?p:q;
    if(inside(outer)!=='kennel'&&!(inside(outer)==='walk'&&outer[1]===11))return false;
    return light||sun;
  }
  if(stairs(p)&&atPost(q)||stairs(q)&&atPost(p))return false;
  return true;
}
// A shortest route stores the diagonal phase, even through allied squares.
// No terminal overlap, diagonal shortcut through the kennel wall or second
// movement allowance when a creature takes Dash.
export function walk({grid,start,budget,occupied,blocked,goal,costly=true,allowed=()=>true}){
  const begins={point:start,feet:0,diag:0,path:[]};
  const queue=[begins],seen=new Set();
  let best=begins;
  const occupiedSet=new Set(occupied.map(pos)),walls=new Set(blocked.map(pos));
  while(queue.length){
    const v=queue.shift(),k=pos(v.point)+'/'+(v.diag%2);
    if(seen.has(k))continue;
    seen.add(k);
    if(!occupiedSet.has(pos(v.point))&&goal(v.point)){best=v;break;}
    for(const n of links.get(pos(v.point))){
      if(walls.has(pos(n))||!allowed(n))continue;
      const diag=Number(n[0]!==v.point[0]&&n[1]!==v.point[1]);
      const step=5+5*Number(grid==='alternating'&&diag&&v.diag%2===1)+5*Number(costly&&brush(n));
      const after={point:n,feet:v.feet+step,diag:v.diag+diag,path:[...v.path,{point:n,step}]};
      queue.push(after);
    }
    queue.sort((x,y)=>x.feet-y.feet||x.path.length-y.path.length);
  }
  const reached=goal(best.point)&&!occupiedSet.has(pos(best.point));
  let used=0,path=[],finish=begins;
  for(const s of best.path){
    if(used+s.step>budget)break;
    used+=s.step;path.push(s);
    if(!occupiedSet.has(pos(s.point)))finish={point:s.point,feet:used,path:path.slice()};
  }
  return {start,end:finish.point,paid:finish.feet,path:finish.path,need:reached?best.feet:null};
}
