// Triboar, 5 ft grid. The spell point must be on grid lines in both axes.
// The creature occupies squares, not just its centre or token art.
import assert from 'node:assert/strict';
const distance=(x,y,mode)=>Math.max(x,y)+(mode==='alternating'?5*Math.floor(Math.min(x,y)/10):0);
export function toVertex(xy,origin,mode){
  const [dx,dy]=xy.map((x,i)=>Math.abs(origin[i]-x));
  // Conservative: charge the far cell for a half-step in each axis.
  return distance(Math.ceil(dx/5)*5,Math.ceil(dy/5)*5,mode);
}
export function covers(area,unit){
  const [u,v]=area.centre;
  const extra=unit.width/2-2.5;
  const x=Math.max(0,Math.abs(u-unit.xy[0])-extra);
  const y=Math.max(0,Math.abs(v-unit.xy[1])-extra);
  if(area.kind==='pattern')return x<15&&y<15;
  assert.ok(area.kind==='fire');
  // On this grid the half-covered cells on planes at z=2.5 and 7.5
  // are exactly these offsets (independently integrated by verification).
  return x*x+y*y+6.25<=400;
}
function points(kind,unit){
  const result=[];
  const radius=kind==='fire'?20:15;
  const [x,y]=unit.xy;
  const low=(k)=>5*Math.ceil((k-radius-2.5)/5)+2.5;
  for(let a=low(x);a<=x+radius;a+=5)for(let b=low(y);b<=y+radius;b+=5){
    const centre=[a,b];
    if(covers({kind,centre},unit))result.push(centre);
  }
  return result;
}
export function candidates({origin,kind,foes,allies,tents,mode,line}){
  assert.ok(['square','alternating'].includes(mode));
  const fire=kind==='fire',max=fire?150:120;
  const anchor=foes.filter(t=>fire?t.kind==='Orc'||t.kind==='Orog':t.kind==='Fire Giant');
  const tried=new Set();
  let best=null,considered=0;
  for(const u of anchor)for(const centre of points(kind,u)){
    const k=centre.join('/');
    if(tried.has(k))continue;
    tried.add(k);
    const shape={kind,centre};
    const [x,y]=centre;
    const vertices=fire?[[x,y]]:[[x-15,y],[x,y-15],[x+15,y],[x,y+15]];
    const options=vertices.map(point=>({point,cost:toVertex(origin,point,mode)})).filter(v=>v.cost<=max&&line(v.point));
    if(!options.length)continue;
    const intersects=t=>covers(shape,t);
    if(allies.some(intersects)||tents.some(intersects))continue;
    const targets=foes.filter(intersects);
    // No judgement about an unseen immunity or secret saving throw.
    // Crowd control here is for dismounted targets only.
    if(!fire&&targets.some(t=>t.mounted))continue;
    const useful=targets.filter(t=>!fire||!['Fire Giant','Magmin'].includes(t.kind));
    const giants=useful.filter(t=>t.kind==='Fire Giant').length;
    const guards=useful.filter(t=>t.kind==='Orog'||t.kind==='Orc').length;
    if(fire?guards<2:!giants)continue;
    const risk=useful.filter(t=>t.threat).length;
    const activity=useful.filter(t=>t.working).length;
    const value=fire?[risk,guards,useful.length]:[activity,giants,risk,guards,useful.length];
    const {point,cost}=options.sort((a,b)=>a.cost-b.cost)[0];
    value.push(-cost);
    const plan={...shape,point,cost,value,expected:targets.map(t=>t.id).sort()};
    considered++;
    const diff=best?value.findIndex((q,i)=>q!==best.value[i]):-1;
    if(!best||diff>=0&&value[diff]>best.value[diff])best=plan;
  }
  return {best,tried:tried.size,considered};
}
