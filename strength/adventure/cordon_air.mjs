// A declared lane in 11a, not a ray through the unfinished central scorpion.
// Tiny creatures occupy the same distinct 2.5-foot cubes as at enclosure.
import assert from 'node:assert/strict';
export const lane = [[-4,10],[-5,9],[-6,8],[-6,7],[-6,6],[-6,5],[-6,4],[-6,3],
  [-5,3],[-5,2],[-5,1],[-5,0],[-5,-1],[-4,-2],[-3,-3],[-2,-4],[-1,-4]];
export const post=7, corner=10, panel=lane.length-1;
export const pads={wizard:[-5,2], cleric:[-5,3],warlock:[-4,3],rogue:[-4,2]};
export const centre=[1,-3];
const floor=(x,y)=>x>=-8 && x<0 && y>=-8 && y<0 ||
 y>=0 && y<2 && [-4,-5].includes(x) ||
 y>=2 && y<=7 && x>=-8 && x<0 && !(y>=4 && y<=6 && x>=-5 && x<=-3) ||
 y>7 && y<=10 && x>=-6 && x<=-3;
export function advance(grid,place,target){
  assert.ok(['square','alternating'].includes(grid));
  assert.ok([place,target].every(x=>Number.isInteger(x)&&x>=0&&x<=panel));
  let cost=0,odd=0;
  const start=place;
  while(place!==target){
    const next=place+Math.sign(target-place);
    const [x,y]=lane[place],[u,v]=lane[next];
    assert.ok(Math.max(Math.abs(x-u),Math.abs(y-v))===1&&floor(x,y)&&floor(u,v)&&floor(x,v)&&floor(u,y));
    const alt=x!==u&&y!==v&&grid==='alternating';
    const step=5*(1+(alt?odd:0));
    if(cost+step>40)break;
    cost+=step;odd^=Number(alt);
    place=next;
  }
  return {start,place,cost};
}
export function observe(place,site,id,open,grid){
  // High windows are absent. The stair blocks an early view into the lab.
  let at;
  if(site==='11a'&&place>=post&&place<=corner)at=pads[id];
  else if(site==='11c'&&place===panel&&open&&id==='rogue')at=centre;
  else return null;
  const [x,y]=lane[place];
  const a=Math.abs(x-at[0]),b=Math.abs(y-at[1]);
  // 11a uses the high lane, out of melee reach. At the low aperture
  // the party is two cells away from the leading square.
  const feet=5*Math.max(site==='11a'?2:0,Math.max(a,b)+(grid==='alternating'?Math.floor(Math.min(a,b)/2):0));
  assert.ok(feet>=10&&feet<=30);
  return feet;
}

export function destination({plan,place,seenLeaving,spotted,room}){
  // The only entries are witnessed movement, a lit open stair and,
  // in the search contrast, a panel seen open on the way to the stair.
  if(seenLeaving||spotted||plan==='guard')return post;
  if(plan==='search' && room==='open')return panel;
  return place<post?post:place;
}

export function target(visible){
  return visible.filter(v=>v.standing).sort((a,b)=>Number(b.knownCaster)-Number(a.knownCaster)||
    Number(b.bloodied)-Number(a.bloodied)||a.feet-b.feet||a.id.localeCompare(b.id))[0];
}
export function method({rays,room,flames,charges,ward,crowd}){
  if(!rays&&room==='11a'&&crowd>=2&&flames)return 'Fireball';
  if(!rays&&charges>0&&!ward)return 'Magic Missile';
  return 'Fire Ray';
}
