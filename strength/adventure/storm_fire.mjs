// Explicit project geometry, not an invented damage/volume rule for buildings.
// Each patch is an exposed fire on fallen timber, away from rescue walking
// lanes. The central room is 40 ft long; the kitchen is a walled corner.
import {isDeepStrictEqual as equal} from 'node:util';
const need=(v,m)=>{if(!v)throw Error(m);};
const copy=x=>structuredClone(x);
const origins=Object.freeze({center:[20,7,0],front:[15,7,0],back:[25,7,0]});
function vertices([lo,hi]){
  return Array.from({length:8},(_,n)=>lo.map((v,i)=>(n>>i)&1?hi[i]:v));
}
const within=(point,[lo,hi])=>point.every((v,i)=>v>=lo[i]&&v<=hi[i]);
function crosses(a,b,axis,value,otherBounds){
  if(a[axis]===b[axis])return false;
  const t=(value-a[axis])/(b[axis]-a[axis]);
  if(t<=0||t>=1)return false;
  return Object.entries(otherBounds).every(([key,[lo,hi]])=>{
    const i=Number(key),v=a[i]+t*(b[i]-a[i]);return v>=lo&&v<=hi;
  });
}
export function createStormFire(layout='open-hall'){
  need(['open-hall','roof-and-kitchen'].includes(layout),'unbound fire layout');
  const patches=[
    {id:'front-timber',box:[[1,8,0],[4,12,4]],exposed:true,region:'hall'},
    {id:'middle-timber',box:[[25,8,0],[29,12,4]],exposed:true,region:'hall'},
    {id:'rear-timber',box:[[36,8,0],[39,12,4]],exposed:true,region:'hall'},
    ...(layout==='roof-and-kitchen'?[
      {id:'roof-fire',box:[[15,0,10.5],[20,5,12]],exposed:true,region:'roof'},
      {id:'kitchen-fire',box:[[32,0,0],[35,3,3]],exposed:true,region:'kitchen'},
      {id:'sealed-embers',box:[[15,8,0],[17,10,1]],exposed:false,region:'sealed'}]:[])
  ].map(p=>({...p,out:false}));
  let revision=0;
  // A rain cube can exist below the roof; no sky access is invented. The roof
  // still grants Total Cover to fire above it from this interior origin, and
  // the kitchen wall/closed frame blocks the corresponding origin rays.
  const cover=(from,to,kitchenOpen)=>{
    if(crosses(from,to,2,10,{0:[0,40],1:[-5,15]}))return 'roof';
    if(crosses(from,to,0,30,{1:[-5,5],2:[0,10]})){
      const t=(30-from[0])/(to[0]-from[0]),y=from[1]+t*(to[1]-from[1]),z=from[2]+t*(to[2]-from[2]);
      if(!kitchenOpen||y< -2.5||y>2.5||z>8)return 'kitchen-wall';
    }
    return null;
  };
  const canCast=(origin,caster,kitchenOpen)=>Object.hasOwn(origins,origin)&&
    Math.hypot(...origins[origin].map((v,i)=>v-caster[i]))<=30&&!cover(caster,origins[origin],kitchenOpen);
  function plan(origin,rank,caster,kitchenOpen){
    need(Number.isInteger(rank)&&rank>=1&&rank<=9&&canCast(origin,caster,kitchenOpen),'no clear in-range rain origin');
    const point=origins[origin],side=30+5*(rank-1),cube=[[point[0]-side/2,point[1]-side/2,point[2]],
      [point[0]+side/2,point[1]+side/2,point[2]+side]];
    const rows=patches.map(p=>{
      const vs=vertices(p.box),blocked=[...new Set(vs.map(v=>cover(point,v,kitchenOpen)).filter(Boolean))];
      const contained=vs.every(v=>within(v,cube));
      return {id:p.id,box:copy(p.box),exposed:p.exposed,contained,blocked,alreadyOut:p.out,
        doused:!p.out&&p.exposed&&contained&&!blocked.length};
    });
    return {revision,origin,point:copy(point),rank,side,cube,rangeFt:Math.hypot(...point.map((v,i)=>v-caster[i])),rows};
  }
  return Object.freeze({canCast,origins:()=>copy(origins),plan,
    apply(quote,origin,rank,caster,kitchenOpen){
      need(equal(quote,plan(origin,rank,caster,kitchenOpen)),'stale/forged rain geometry');
      for(const row of quote.rows)if(row.doused)patches.find(p=>p.id===row.id).out=true;
      revision++;return patches.every(p=>p.out);
    },visible:()=>copy(patches.filter(p=>p.region==='hall')),all:()=>copy(patches),
    complete:()=>patches.every(p=>p.out),
    assumptions:'Authored 40-ft hall, roof at z=10; corner kitchen wall x=30, y=-5..5, door y=-2.5..2.5, z=0..8. Three exposed floor-fire boxes span x=1..39. Rescue lanes do not enter these fire boxes. Optional roof, kitchen and sealed-ember fixtures test cover/exposure. Uncovered fire anywhere else in the printed tavern is not inferred.'});
}
