// Map 9.1. Origin at the portal, +x east and +y north, coordinates in feet.
// The trail leaves the drawn cavern to the northwest. No inferred sightline
// through rock or secret passage. The first exposed square triggers initiative.
import assert from 'node:assert/strict';
import {grid} from './grid_geometry.mjs';
import {face} from './outpost_gate.mjs';

export const mouths=[[-45,60,0],[-30,65,0],[-15,55,0],[0,65,0],[10,50,0]];
const cell=(x,y,z)=>[5*x,5*y,z];

export function trail(){
  const row=[];
  for(let x=0;x>=-6;x--)row.push(cell(x,1,150));
  for(let z=150;z>=100;z-=5)row.push(cell(-6,2,z));
  for(let y=3;y<=7;y++)row.push(cell(-6,y,100));
  for(let z=100;z>=0;z-=5)row.push(cell(-6,8,z));
  row.push(cell(-7,9,0),cell(-8,10,0));
  // The final squares beyond the drawing model the mouth of the connecting
  // passage. Do not park on a geyser or on the preceding PC.
  for(let y=11;y<=22;y++)row.push(cell(-8,y,0));
  return row;
}
const route=trail();
const free=i=>i<route.length && i>=0;
const idAt=[3,2,1,0];

export function envelope(mode){
  const rule=grid(mode);
  const gap=i=>Math.min(...mouths.map(p=>rule.distance(route[i],p)));
  const start=route.findIndex((_,i)=>gap(i)<=30);
  const out=route.findIndex((p,i)=>p[1]>=80 && gap(i)>5);
  const costs=[];
  for(let i=1;i<=start;i++){
    const a=route[i-1],b=route[i];
    assert.equal(rule.distance(a,b),5);
    costs.push(a[2]===b[2]?5:10);
  }
  const front=costs.slice(idAt[0]).reduce((x,y)=>x+y,0);
  return {start,out,front,group:idAt.map(i=>i+start-idAt[0])};
}

function order(q,team){
  return [...team].sort((a,b)=>a.id<b.id?-1:1).map(a=>{
    const rolled=[0,1].map(j=>face(q.seed,20,'outlook-order',a.id,j));
    return [a.id,Math.max(...rolled)+a.dex,rolled];
  }).sort((a,b)=>b[1]-a[1]);
}

export function traverse(q,team,tick=()=>{}){
  // Information available before coming over the lip. The line stays
  // together and doesn't overtake on the wall. No exact eruption forecasts.
  assert.equal(team.length,4);
  const rule=grid(q.mode),e=envelope(q.mode);
  const initiative=order(q,team);
  const positions=e.group.slice();
  const near=i=>mouths.some(p=>rule.distance(p,route[i])<=5);
  const events=[],orderIds=team.map(v=>v.id);
  const live=new Map(team.map(t=>[t.id,t]));
  let broken=false;
  const clock=[...initiative,['spring',20]].sort((a,b)=>b[1]-a[1]);
  for(let k=0;k<24;k++){
    tick(k);
    const first=positions.slice();
    let pending=false;
    for(const [id] of clock){
      if(id==='spring'){
        const vent=(q.phase+k)%5;
        const hits=[];
        const dice=Array.from({length:8},(_,j)=>face(q.seed,10,'outlook-damage',k,j));
        const raw=dice.reduce((a,b)=>a+b,0);
        for(const [index,t] of team.entries()){
          if(rule.distance(route[positions[index]],mouths[vent])>5)continue;
          const die=face(q.seed,20,'outlook-save',k,t.id);
          const pass=die+t.save>=18;
          const damage=t.id==='Rogue'?(pass?0:raw>>1):(pass?raw>>1:raw);
          hits.push([t.id,die,t.save,damage]);
          if(t.take(damage,k))broken=true;
        }
        events.push([k,id,vent,positions.slice(),hits,dice]);
        if(broken)break;
        continue;
      }
      const j=orderIds.indexOf(id),t=live.get(id);
      if(positions[j]>=e.out+3-j)continue;
      const from=positions[j];
      const stop=Math.min(e.out+3-j,j?positions[j-1]-1:route.length-1);
      const budget=t.speed*(q.dash?2:1);
      let spent=0,carry=0,at=from;
      while(at<stop){
        const a=route[at],b=route[at+1],v=rule.cost(a,b,carry);
        const price=v.feet*(a[2]===b[2]?1:2);
        if(spent+price>budget)break;
        spent+=price;carry=v.carry;at++;
      }
      if(q.care && near(at) && !near(from)){
        // Remain short of the first vent if the whole run is not yet clear.
        while(at>from && near(at))at--;
      }
      const path=route.slice(from,at+1);
      const walked=rule.walk(path);
      const paid=walked.feet+Math.abs(route[from][2]-route[at][2]);
      assert.ok(free(at)&&walked&&paid<=budget);
      positions[j]=at;
      assert.equal(new Set(positions).size,4);
      events.push([k,id,from,at,paid,budget]);
      pending ||= at<e.out+3-j;
    }
    if(!pending||broken||first.every((v,j)=>v===positions[j])){
      return {initiative,events,indices:positions,seconds:6*(k+1),broken,
        through:!broken&&positions.every((x,i)=>x>=e.out+3-i)};
    }
  }
  throw Error('unbounded movement');
}
