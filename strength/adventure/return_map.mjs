// H4 has two ends, a ledge and a distinct stream. A passed member
// is in the western queue until they actually return.
import assert from 'node:assert/strict';

export const mouth=[10,12],slope=[10,6],lip=[9,6];
export const passage=[[6,5],[7,5],[8,6],lip,slope,[11,6],[11,7],[11,8],[11,9],[11,10],[11,11],mouth];
const same=(p,q)=>p[0]===q[0]&&p[1]===q[1];
export function inFall(point,edge){
  assert.ok(['single','slope','mouth'].includes(edge));
  return same(point,lip)||edge!=='single'&&same(point,slope)||edge==='mouth'&&same(point,[11,6]);
}
export const near=(p,q)=>Math.max(Math.abs(p[0]-q[0]),Math.abs(p[1]-q[1]))===1;

// A single-file corridor. The x=6 coordinates represent a queue beyond
// the top, never multiple creatures at the same combat position.
export function trail(p,q){
  const pieces=pt=>{
    const n=passage.findIndex(x=>same(x,pt));
    if(n>=0)return [n,[]];
    if(same(pt,[12,7]))return [6,[[12,7]]];
    assert.ok([8,9].includes(pt[0])&&[12,13].includes(pt[1]),'unknown slope tile '+pt);
    const extra=[pt.slice(0,2)];
    if(pt[1]===13)extra.push([pt[0],12]);
    if(pt[0]===8)extra.push([9,12]);
    return [11,extra];
  };
  const [a,s]=pieces(p),[b,t]=pieces(q);
  const section=a<=b?passage.slice(a,b+1):passage.slice(b,a+1).reverse();
  return [...s,...section,...t.reverse()];
}

export function distance(grid,path,queue=0){
  assert.ok(['alternating','square'].includes(grid)&&path.length&&Number.isInteger(queue)&&queue>=0);
  let feet=5*queue,phase=0;
  for(let i=1;i<path.length;i++){
    const a=path[i-1],b=path[i];
    assert.ok(near(a,b),'crossed rock');
    if(a[0]!==b[0]&&a[1]!==b[1])phase++;
    feet+=5+5*Number(grid==='alternating'&&a[0]!==b[0]&&a[1]!==b[1]&&phase%2===0)
       +5*Number(same(b,[8,6])||same(b,slope));
  }
  return feet;
}

export function connect(location,patient,grid,rank=0){
  const path=trail(location,patient);
  // End within reach, not on the patient. No payment based on bird's-eye distance.
  if(path.length>1)path.pop();
  return {path,rank,paid:distance(grid,path,rank),end:path.at(-1)};
}

export function coverPlan(members,grid){
  const patients=members.filter(p=>p.stable);
  const hands=members.filter(p=>p.up&&p.hand);
  if(members.some(p=>!p.up&&!p.stable)||patients.length>hands.length||!hands.length)return null;
  const pairs=[];
  for(const p of patients){
    const options=hands.map(m=>({by:m.id,...connect(m.point,p.point,grid,m.rank)}))
      .sort((a,b)=>a.paid-b.paid);
    const move=options[0],m=hands.find(x=>x.id===move.by);
    pairs.push({...move,patient:p.id,from:m.point,to:p.point,pace:m.pace,
      reach:6*Math.ceil((move.paid+m.rise)/m.pace),hold:6});
    hands.splice(hands.indexOf(m),1);
  }
  const costs=members.filter(m=>m.up).map(m=>{
    const pair=pairs.find(q=>q.by===m.id);
    const path=trail(pair?pair.end:m.point,mouth);
    const feet=distance(grid,path,pair?0:m.rank)+120;
    const seconds=6*Math.ceil((feet*(pair?2:1)+(pair?0:m.rise))/m.pace);
    return {id:m.id,path,feet,seconds,rank:pair?0:m.rank,hauling:!!pair};
  });
  // Allow time for everyone to leave the narrow exit before the next
  // bearer enters. No simultaneous movement claimed for multiple pairs.
  return {pairs,costs,travel:costs.reduce((v,m)=>v+m.seconds,0)};
}

export function shuttle(members,grid,watch){
  const helpers=members.filter(m=>m.up&&m.hand);
  const patients=members.filter(m=>m.stable);
  if(helpers.length!==1||patients.length<2||patients.length+1!==members.length||watch.length!==2)return null;
  const pairs=[],legs=[];
  let m=helpers[0];
  while(patients.length){
    const sorted=patients.map(p=>({p,move:connect(m.point,p.point,grid,m.rank)}))
      .sort((a,b)=>a.move.paid-b.move.paid);
    const {p,move}=sorted[0];
    patients.splice(patients.indexOf(p),1);
    const pair={by:m.id,...move,patient:p.id,from:m.point,to:p.point,pace:m.pace,
                reach:6*Math.ceil((move.paid+m.rise)/m.pace),hold:6};
    const path=trail(move.end,mouth);
    const feet=distance(grid,path)+120;
    const people=[m.id,p.id];
    if(!pairs.length)people.push(watch[0]);
    if(!patients.length)people.push(watch[1]);
    pairs.push(pair);
    legs.push({by:m.id,patient:p.id,path,feet,seconds:6*Math.ceil(2*feet/m.pace),people,
                back:patients.length?6*Math.ceil(120/m.pace):0});
    m={...m,point:mouth,rise:0,rank:0};
  }
  return {pairs,legs,travel:legs.reduce((a,e)=>a+e.seconds+e.back,0)};
}
