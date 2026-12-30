// Verifiable public information only. The failed party's character sheets
// and the future outcomes of the mission are never decision inputs.
import assert from 'node:assert/strict';

export function offer({mode,chief,hostage,standing,seenLosses,recovered,refused}){
  assert.ok(['none','willing','evidence','strict'].includes(mode));
  assert.ok([standing,seenLosses,recovered].every(n=>Number.isInteger(n)&&n>=0));
  if(!chief||!hostage||!standing||mode==='none')return false;
  if(mode==='willing')return true;
  // Two visible incapacitations are also the existing H6 alarm threshold.
  // A second offer is conditional. A refusal alone never vetoes it.
  if(standing<2 || seenLosses<2)return false;
  if(mode==='strict')return standing>=3&&recovered>=2&&(!refused||seenLosses>=3);
  return true;
}

export function purse(coins,frog){
  assert.ok(Number.isInteger(coins)&&coins>=0&&coins<=3200);
  return coins+(frog?4000:0);
}

// Prices are independent referee controls, not new text in the adventure.
export function bargain({coins,frog,demand,stance,check}){
  assert.ok(Number.isInteger(demand)&&demand>=0&&['firm','hesitant','hostile'].includes(stance));
  const funds=purse(coins,frog);
  if(funds>=demand){
    const statue=coins<demand;
    return {accepted:true,coins:Math.max(0,demand-(statue?4000:0)),statue,attempt:false};
  }
  if(stance==='firm'||!funds)return {accepted:false,coins:0,statue:false,attempt:false};
  const roll=check(stance==='hostile');
  const accepted=roll.total>=15;
  return {accepted,coins:accepted?coins:0,statue:accepted&&frog,attempt:true,roll};
}

export function climb(total){
  assert.ok(Number.isInteger(total));
  return total>=10?'advance':total>=6?'slow':'fall';
}

export function cost(mode,a,b,prior=0){
  assert.ok(['square','alternating'].includes(mode));
  const x=Math.abs(a[0]-b[0]),y=Math.abs(a[1]-b[1]);
  const steps=Math.min(x,y);
  return 5*(Math.max(x,y)+(mode==='alternating'?Math.floor((steps+prior)/2)-Math.floor(prior/2):0));
}
const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
export function route(room,mode,from,to,occupied,budget,reach=5){
  // Bounded Dijkstra. The diagonal phase belongs to the mover, and
  // a goal beyond today's movement still yields a legal partial move.
  const key=p=>p.join(',');
  const floor=new Set(room.map(key)),blocked=new Set(occupied.map(key));
  blocked.delete(key(from));
  assert.ok(floor.has(key(from))&&floor.has(key(to))&&budget>=0);
  const ok=p=>floor.has(key(p))&&!blocked.has(key(p));
  const q=[{p:from,used:0,phase:0,path:[from]}],done=new Set();
  let best=q[0];
  while(q.length){
    q.sort((a,b)=>a.used-b.used||cost(mode,a.p,to)-cost(mode,b.p,to));
    const u=q.shift(),tag=key(u.p)+'/'+u.phase;
    if(done.has(tag))continue;
    done.add(tag);
    if(cost(mode,u.p,to)<cost(mode,best.p,to))best=u;
    if(cost(mode,u.p,to)<=reach){best=u;break}
    for(let x=-1;x<=1;x++)for(let y=-1;y<=1;y++){
      const v=[u.p[0]+x,u.p[1]+y];
      if(same(v,u.p)||!ok(v))continue;
      if(x&&y&&(!floor.has(key([v[0],u.p[1]]))||!floor.has(key([u.p[0],v[1]]))))continue;
      const used=u.used+cost(mode,u.p,v,u.phase);
      if(used<=budget)q.push({p:v,used,phase:(u.phase+Number(!!(x&&y)))%2,path:[...u.path,v]});
    }
  }
  return best;
}

// Only cross friendly spaces. The optional second step must not leave
// an enemy's reach, cut a rock corner or end in another creature's space.
export function deployment(area,mode,top,preferred,occupied,foes,extend){
  const near=(a,b)=>cost(mode,a,b)<=5;
  const open=p=>!occupied.some(q=>same(p,q));
  const enemy=p=>foes.some(q=>same(p,q));
  const choose=plans=>plans.sort((a,b)=>a.used-b.used||
     cost(mode,a.path.at(-1),preferred)-cost(mode,b.path.at(-1),preferred))[0];
  if(enemy(top))return null;
  const possible=(a,b)=>near(a,b)&&(
    a[0]===b[0]||a[1]===b[1]||
    [[a[0],b[1]],[b[0],a[1]]].every(c=>area.some(p=>same(c,p))));
  const first=area.filter(p=>possible(top,p)&&!enemy(p));
  const one=first.filter(open).map(p=>({path:same(top,p)?[top]:[top,p],used:cost(mode,top,p)}));
  if(one.length||!extend)return choose(one)??null;
  const two=[];
  for(const via of first){
    if(same(via,top))continue;
    for(const p of area){
      if(!open(p)||!possible(via,p))continue;
      if(foes.some(f=>near(f,top)&&!near(f,via)||near(f,via)&&!near(f,p)))continue;
      const phase=Number(top[0]!==via[0]&&top[1]!==via[1]);
      two.push({path:[top,via,p],used:5+cost(mode,via,p,phase)});
    }
  }
  return choose(two)??null;
}
