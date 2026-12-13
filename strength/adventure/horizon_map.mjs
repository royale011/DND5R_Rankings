// Project trace over the fine 5 ft grid in the public player map, not the
// viewer metadata for the GM map. Coordinates increase east and south.
// Picks inside the large areas and the cover between them are conditional.
import assert from 'node:assert/strict';

const trace = [
  ['cove',75,94],['B1',68,89],['B1-turn',59,85],['B2',48,82],['B2-stairs',44,75],
  ['B2-landing',44,69],['B2-turn',49,71],['B5-step',54,70],['B5-lock',58,66],
  ['B6-gap',62,63],['B6-entry',64,58],['B6-cover',59,56],['B6-side',58,50],
  ['B6-door',60,46],['B6-room',63,46],
];
// Only the sensor flies north above the acid. The eastern spur and the
// central channel are not joined through the wall behind the mold.
const north = [['B6-north',59,41],['B9-elbow',60,36],['B9',51,32],
  ['B9-fork',50,26],['B12',50,20],['B12-turn',45,16],['B12-west',42,10],
  ['B12-exit',38,10],['B13-neck',35,16],['B13-entry',32,18]];
const treasure = [north.at(-1),['B13-cover',31,20],['B13-hoard',30,22]];
const feet=([name,x,y])=>[name,x*5,y*5,0];
const point=([,x,y,z])=>[x,y,z];
const delta=(a,b)=>b.map((x,i)=>x-a[i]);
const magnitude=v=>Math.hypot(...v);

function lanes(route){
  const steps=[feet(route[0])];
  for(const target of route.slice(1)){
    const start=steps.at(-1),end=feet(target);
    const d=delta(point(start),point(end));
    const n=Math.ceil(magnitude(d)/30);
    assert.ok(n>0);
    for(let i=1;i<n;i++){
      steps.push([end[0]+'~'+i,...point(start).map((x,j)=>x+d[j]*i/n)]);
    }
    steps.push(end);
  }
  return steps;
}
const ground=lanes(trace), cave=lanes(treasure);
const eye=[...ground.slice(0,ground.findIndex(x=>x[0]==='B6-side')+1),
  ...lanes([trace.find(x=>x[0]==='B6-side'),...north]).slice(1)];
const coords=new Map([...ground,...cave,...eye].map(row=>[row[0],point(row)]));
function edges(seq){
  return seq.slice(1).map((stop,i)=>{
    const start=seq[i], cost=Math.ceil(magnitude(delta(point(start),point(stop)))-1e-9);
    assert.ok(cost>0&&cost<=30);
    return {from:start[0],to:stop[0],feet:cost};
  });
}
export const segments=edges(eye);
export const threshold=segments.findIndex(x=>x.from==='B5-lock');
export const offset=delta(coords.get('cove'),coords.get('B13-entry'));
export const inverse=offset.map(x=>-x || 0);
export function layout(zones,paths){
  for(let i=paths.length-1;i>=0;i--){
    if(paths[i].slice(0,2).some(k=>/^B\d/.test(k)))paths.splice(i,1);
  }
  for(const seq of [ground,cave]){
    for(const node of seq)zones[node[0]]=point(node);
    for(const {from,to,feet} of edges(seq))paths.push([from,to,feet]);
  }
}
export function walkLeg(from,to){
  for(const seq of [ground,cave]){
    const a=seq.findIndex(z=>z[0]===from), b=seq.findIndex(z=>z[0]===to);
    if(a>=0&&b>=0){
      return (a<=b?seq.slice(a+1,b+1):seq.slice(b,a).reverse()).map(x=>x[0]);
    }
  }
  return [to]; // e.g. village; the executor still checks each live offer
}
export const passageEdge=(from,to)=>[from,to].includes('B5-lock')&&
  [from,to].includes(segments[threshold].to);
export const checkpoint=id=>id.startsWith('B1-')||id.startsWith('B1~')?'B1':
  id.startsWith('B2-')||id.startsWith('B2~')?'B2':id;
export const lookouts={
  pirates:[[52,53],[52,54],[53,54],[54,54],[54,53],[55,53],[54,52]].map(([x,y])=>[5*x,5*y,0]),
  dragon:[100,50,40], mantles:[[135,75,80],[150,85,80],[160,95,80]],
};

function nearest(a,b,c){
  const ab=delta(a,b),ac=delta(a,c), dot=(v,w)=>v.reduce((n,x,i)=>n+x*w[i],0);
  const t=Math.max(0,Math.min(1,dot(ab,ac)/dot(ab,ab)));
  return magnitude(ac.map((x,i)=>x-t*ab[i]));
}

// A sensor is not a creature entering the ambush. Resolve detection along
// the entire segment, including its start. The caster never learns this log.
export function seen(step,condition){
  const record=[];
  for(const [name,point] of [['west',[215,54,0]],['east',[277,107,0]]]){
    const d=nearest(coords.get(step.from),coords.get(step.to),point);
    if(d>60)continue;
    // The bend below the junction screens the B9 pool. The observer
    // placement assumes an open throat only inside B12, not through rock.
    if(!step.from.startsWith('B12')&&!step.to.startsWith('B12'))continue;
    const sight=condition==='unmeasured'?null:condition!=='screened';
    record.push({name,feet:d,range:60,totalCover:sight===null?null:!sight,sight,
      response:sight===null||condition==='investigate'?'unresolved':sight?'hold-ambush':'unaware'});
  }
  return record;
}
