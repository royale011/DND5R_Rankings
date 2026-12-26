// Authored five-foot tactical grid. It preserves the project 120-foot street
// separation; it is not a claim to have reconstructed every Triboar wall.
export const unit=5;
export const centre=(x,y)=>[x,y];
export function sizeFeet(size){return {S:5,M:5,L:10,H:15,G:20}[size];}
export function overlap(a,b){return Math.abs(a.xy[0]-b.xy[0])<(a.width+b.width)/2-1e-8&&Math.abs(a.xy[1]-b.xy[1])<(a.width+b.width)/2-1e-8;}
// Distance on the chosen square grid, measured between occupied spaces.
export function range(a,b){
 if(overlap(a,b))return 0;
 return Math.max(0,Math.abs(a.xy[0]-b.xy[0])-(a.width+b.width)/2,Math.abs(a.xy[1]-b.xy[1])-(a.width+b.width)/2)+5;
}
export function routeDistance(a,b){return Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));}
export function stepToward(from,to){return from.map((n,i)=>n+Math.sign(to[i]-n)*Math.min(5,Math.abs(to[i]-n)));}
export function rectangleRay(a,b,box){
 let lo=0,hi=1;
 for(let k=0;k<2;k++){
  const d=b[k]-a[k],min=box.xy[k]-box.width/2,max=box.xy[k]+box.width/2;
  if(Math.abs(d)<1e-9){if(a[k]<=min||a[k]>=max)return false;continue;}
  const u=(min-a[k])/d,v=(max-a[k])/d;lo=Math.max(lo,Math.min(u,v));hi=Math.min(hi,Math.max(u,v));if(lo>=hi)return false;
 }
 return lo<1-1e-7&&hi>1e-7;
}
export function rayThroughBox(a,b,box){
 let lo=0,hi=1;
 for(let k=0;k<3;k++){
  const min=k===2?(box.z??0):box.xy[k]-box.width/2,max=k===2?(box.z??0)+box.height:box.xy[k]+box.width/2,d=b[k]-a[k];
  if(Math.abs(d)<1e-9){if(a[k]<=min||a[k]>=max)return false;continue;}
  const x=(min-a[k])/d,y=(max-a[k])/d;lo=Math.max(lo,Math.min(x,y));hi=Math.min(hi,Math.max(x,y));if(lo>=hi-1e-9)return false;
 }
 return lo<1-1e-7&&hi>1e-7;
}
export function sight(a,b,obstacles){
 const corners=(r,mid=false)=>[-1,1].flatMap(x=>[-1,1].flatMap(y=>(mid?[r.height/2]:[1e-6,r.height-1e-6]).map(z=>[r.xy[0]+x*(r.width/2-1e-6),r.xy[1]+y*(r.width/2-1e-6),(r.z??0)+z])));
 const target=corners(b),clear=(p,q)=>!obstacles.some(o=>o.id!==a.id&&o.id!==b.id&&rayThroughBox(p,q,o));
 if(corners(a,true).some(p=>target.every(q=>clear(p,q))))return 'clear';
 if(corners(a).some(p=>target.some(q=>clear(p,q))))return 'partial';return 'none';
}
