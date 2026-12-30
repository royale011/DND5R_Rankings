// Authored metric realization of the reviewed AtG topology. Raw room IDs and
// these complete coordinates belong to the referee, never the choice policy.
export const EPS=1e-8;
export const point=(x,y,z=0)=>[x,y,z];
export const distance=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
export const sizeRank=s=>({T:0,S:1,M:2,L:3,H:4,G:5}[s]);
export const spaceFeet=s=>({T:2.5,S:5,M:5,L:10,H:15,G:20}[s]);
export function intersects(a,b){return Math.abs(a.xy[0]-b.xy[0])<(a.width+b.width)/2-EPS&&Math.abs(a.xy[1]-b.xy[1])<(a.width+b.width)/2-EPS&&a.xy[2]<b.xy[2]+(b.height??6)-EPS&&b.xy[2]<a.xy[2]+(a.height??6)-EPS;}
export function gap(a,b){const dx=Math.max(0,Math.abs(a.xy[0]-b.xy[0])-(a.width+b.width)/2),dy=Math.max(0,Math.abs(a.xy[1]-b.xy[1])-(a.width+b.width)/2),dz=Math.max(0,a.xy[2]-b.xy[2]-(b.height??6),b.xy[2]-a.xy[2]-(a.height??6));return Math.hypot(dx,dy,dz);}
// Creature range uses the nearest occupied five-foot cell, not zero range
// merely because two control spaces touch. Ground object reach uses clearance.
export const reachDistance=(a,b)=>a.actor&&b.actor&&!intersects(a,b)?gap(a,b)+5:gap(a,b);
export const nodes=Object.freeze({
 camp:point(600,-900),junction:point(600,0),exit:point(660,0),bridgeE:point(330,0),bridgeW:point(300,0),road:point(150,0),gateOut:point(15,0),gateIn:point(-15,0),
 foyerMain:point(-60,30),foyerNE:point(-5,25),eastLower:point(-5,75),eastCorner:point(55,75),eastGallery:point(55,160),northGallery:point(55,220),diningEast:point(5,220),dining:point(-30,210),hide:point(-59,196),secretUpper:point(-70,200),stairTop:point(-70,220),
 secretLower:point(-117,225,-30),lowerNorth:point(-117,255,-30),secretDoorWest:point(-114,255,-30),secretDoorEast:point(-106,255,-30),pitWest:point(-102.5,255,-30),pitEast:point(-87.5,255,-30),treasure:point(-80,250,-30),cask:point(-75,245,-30),
 hallSouth:point(-60,110),hall:point(-60,165),hallEast:point(-5,160),service:point(-125,160),store:point(-140,235),frontWest:point(-115,25),
 yardSouth:point(55,235),yardAisle:point(55,244),yard:point(55,270),yardGateIn:point(100,252),yardEast:point(110,252),yardOut:point(120,252),ridge:point(410,252),junction2:point(710,252),exit2:point(770,252),towerBase:point(-105,-5),tower:point(-105,-5,20),
});
const baseEdges=[
 ['camp','junction',10],['camp','junction2',10],['junction','exit',20],['junction','bridgeE',20],['bridgeE','bridgeW',15,'bridge'],['bridgeW','road',20],['road','gateOut',20],['gateOut','gateIn',14,'front-gate'],
 ['gateIn','foyerNE',20],['foyerNE','eastLower',10,'foyer-east-door'],['eastLower','eastCorner',10],['eastCorner','eastGallery',10],['eastGallery','northGallery',20],['northGallery','diningEast',20],['diningEast','dining',20,'dining-door'],['dining','hide',20],['hide','secretUpper',7,'u10-secret'],['secretUpper','stairTop',10],
 ['secretLower','lowerNorth',10],['lowerNorth','secretDoorWest',10],['secretDoorWest','secretDoorEast',7,'d33-secret'],['secretDoorEast','pitWest',10],['pitWest','pitEast',10,'pit-cover'],['pitEast','treasure',10],['treasure','cask',10],
 ['gateIn','foyerMain',35],['foyerMain','hallSouth',35,'foyer-main-door'],['hallSouth','hall',35],['hall','hallEast',35,'hall-east-door'],['hallEast','eastGallery',20],['hall','service',35,'hall-west-door'],['service','store',10,'store-door'],['service','frontWest',10],['frontWest','gateIn',7,'foyer-west-door'],
 ['northGallery','yardSouth',20,'yard-south-door'],['yardSouth','yard',25],['yardSouth','yardAisle',25],['yardAisle','yardGateIn',25],['yard','yardGateIn',25],['yardGateIn','yardOut',20,'yard-east-door'],['yardOut','ridge',20],['ridge','junction2',20],['junction2','exit2',20],
 ['gateIn','towerBase',20],
];
export function makeGeometry({split=false,bridgeSpan=30}={}){
 if(![15,30].includes(bridgeSpan))throw Error('unbound bridge span');
 const pts=Object.fromEntries(Object.entries(nodes).map(([k,v])=>[k,[...v]]));pts.bridgeE=[300+bridgeSpan,0,0];
 let edges=baseEdges.map(([a,b,width,gate])=>({id:`${a}>${b}`,a,b,width,gate:gate??null,points:[pts[a],pts[b]],length:distance(pts[a],pts[b])}));
 const shaped={'camp>junction2':[pts.camp,point(1960996/2620,252),pts.junction2], 'diningEast>dining':[pts.diningEast,point(0,220),point(-10,220),pts.dining],
  'service>store':[pts.service,point(-125,230),point(-140,230),pts.store],
  'service>frontWest':[pts.service,point(-125,70),point(-115,70),pts.frontWest]};
 for(const e of edges)if(shaped[e.id]){e.points=shaped[e.id];e.length=e.points.slice(1).reduce((n,p,i)=>n+distance(e.points[i],p),0);}
 const stair=[pts.stairTop,point(-70,235,-10),point(-95,235,-20),pts.secretLower];
 const tower=[pts.towerBase,point(-115,-5,5),point(-115,-15,10),point(-105,-15,15),pts.tower];
 for(const [a,b,path] of [['stairTop','secretLower',stair],['towerBase','tower',tower]])edges.push({id:`${a}>${b}`,a,b,width:10,gate:null,points:path,length:path.slice(1).reduce((n,p,i)=>n+distance(path[i],p),0),enclosed:true});
 // Only the ten-foot approach/clearance segment is the door throat.
 // A long corridor is never opened from its far end. Exact internal door
 // positions here are declared metric conditions, preserving printed links.
 const parents={},splitEdges=[];
 const slicePoint=(e,d)=>{let left=d;for(let i=1;i<e.points.length;i++){const n=distance(e.points[i-1],e.points[i]);if(left<=n+EPS)return e.points[i-1].map((x,k)=>x+(e.points[i][k]-x)*Math.min(1,left/n));left-=n;}return [...e.points.at(-1)];};
 const subPath=(e,lo,hi)=>{const out=[slicePoint(e,lo)];let d=0;for(let i=1;i<e.points.length;i++){d+=distance(e.points[i-1],e.points[i]);if(d>lo+EPS&&d<hi-EPS)out.push([...e.points[i]]);}out.push(slicePoint(e,hi));return out;};
 for(const e of edges){
  if(!e.gate||['bridge','pit-cover'].includes(e.gate)||e.length<=10+EPS){if(e.gate&&!['bridge','pit-cover'].includes(e.gate)){e.corridorWidth=e.width;e.width=['front-gate','dining-door'].includes(e.gate)?14:7;}splitEdges.push(e);continue;}
  const corridorWidth=['front-gate','foyer-west-door'].includes(e.gate)?20:Math.max(10,e.width);
  const mid=e.length/2,lo=mid-5,hi=mid+5,a='door:'+e.gate+':a',b='door:'+e.gate+':b';pts[a]=slicePoint(e,lo);pts[b]=slicePoint(e,hi);parents[a]=e.a;parents[b]=e.b;
  for(const [from,to,start,end,width,gate] of [[e.a,a,0,lo,corridorWidth,null],[a,b,lo,hi,['front-gate','dining-door'].includes(e.gate)?14:7,e.gate],[b,e.b,hi,e.length,corridorWidth,null]])splitEdges.push({id:from+'>'+to,a:from,b:to,width,gate,points:subPath(e,start,end),length:end-start,doorSourceEdge:e.id});
 }
 edges=splitEdges;
 const graph=new Map(Object.keys(pts).map(id=>[id,[]]));
 for(const e of edges){graph.get(e.a).push({to:e.b,edge:e,reverse:false});graph.get(e.b).push({to:e.a,edge:e,reverse:true});}
 function route(from,to,allow=()=>true){
  if(from===to)return [];
  const best=new Map([[from,0]]),prev=new Map(),todo=new Set([from]);
  while(todo.size){const at=[...todo].sort((a,b)=>best.get(a)-best.get(b)||a.localeCompare(b))[0];todo.delete(at);if(at===to)break;
   for(const q of graph.get(at)??[]){if(!allow(q.edge,at,q.to))continue;const d=best.get(at)+q.edge.length;if(d<(best.get(q.to)??Infinity)-EPS){best.set(q.to,d);prev.set(q.to,{from:at,...q});todo.add(q.to);}}
  }
  if(!prev.has(to))return null;const out=[];let at=to;while(at!==from){const q=prev.get(at);out.push(q);at=q.from;}return out.reverse();
 }
 function along(edge,d,reverse=false){
  const path=reverse?[...edge.points].reverse():edge.points;if(d<=EPS)return [...path[0]];if(d>=edge.length-EPS)return [...path.at(-1)];let remain=Math.min(edge.length,Math.max(0,d));
  for(let i=1;i<path.length;i++){const n=distance(path[i-1],path[i]);if(remain<=n+EPS)return path[i-1].map((x,k)=>x+(path[i][k]-x)*Math.min(1,remain/n));remain-=n;}return [...path.at(-1)];
 }
 return {points:pts,edges,graph,route,along,nodeParents:parents,split,bridgeSpan,sourceScope:'Project corridor centre lines/widths follow the reviewed printed connectivity. Internal lengths, stair elevations and exterior extensions are explicit P2 geometry, not pixel-perfect map or generic creature rigid-cube rules.'};
}
export function passageCost(mover,edge){
 if(edge.gate&&edge.width===7&&['H','L'].includes(mover.size))return mover.size==='H'?2:1; // Explicit P2: source giant doors count as Large clearance, Huge occupants squeeze. Not a universal 7-foot RAW rule.
 const occupied=spaceFeet(mover.size),smaller=spaceFeet(({G:'H',H:'L',L:'M',M:'S',S:'T',T:'T'})[mover.size]);
 if(edge.width+EPS>=occupied)return 1;
 if(edge.width+EPS>=smaller)return 2;
 return null; // unresolved smaller opening; not a blanket RAW prohibition
}
export function otherSpaceCost(mover,other){
 if(other.actor?.dead||other.dead)return {pass:true,extra:1,terrain:true};
 if(other.size==='T'||mover.team===other.team)return {pass:true,extra:0};
 const pass=other.incapacitated||other.actor?.hp===0||Math.abs(sizeRank(mover.size)-sizeRank(other.size))>=2;
 return {pass:!!pass,extra:1};
}
export function segmentSphere(a,b,centre,radius){
 const d=b.map((x,i)=>x-a[i]),w=a.map((x,i)=>x-centre[i]),aa=d.reduce((s,x)=>s+x*x,0);if(aa<EPS)return distance(a,centre)<=radius;
 const t=Math.max(0,Math.min(1,-d.reduce((s,x,i)=>s+x*w[i],0)/aa));return distance(a.map((x,i)=>x+t*d[i]),centre)<=radius+EPS;
}
// Explicit local silhouette realization. Control-space collision and physical
// silhouette are distinct. Origins range over the attacker's controlled space;
// one obstacle's best protective degree is used, never summed cover bonuses.
function rayBox(a,b,body){let lo=0,hi=1;const w=body.bodyWidth??(body.size==='H'?6:body.size==='L'?4.5:2.5),height=body.actor?.prone?1:body.height;
 for(let k=0;k<3;k++){const low=k===2?body.xy[2]:body.xy[k]-w/2,high=k===2?body.xy[2]+height:body.xy[k]+w/2,d=b[k]-a[k];if(Math.abs(d)<EPS){if(a[k]<=low||a[k]>=high)return false;continue;}const u=(low-a[k])/d,v=(high-a[k])/d;lo=Math.max(lo,Math.min(u,v));hi=Math.min(hi,Math.max(u,v));if(lo>=hi)return false;}return lo<1-EPS&&hi>EPS;
}
export function creatureCover(a,b,bodies){
 const width=b.bodyWidth??(b.size==='H'?6:b.size==='L'?4.5:2.5),height=b.actor?.prone?1:b.height;
 const ends=[-1,1].flatMap(x=>[-1,1].flatMap(y=>[.01,height-.01].map(z=>[b.xy[0]+x*width/2,b.xy[1]+y*width/2,b.xy[2]+z])));
 const starts=[-1,1].flatMap(x=>[-1,1].map(y=>[a.xy[0]+x*a.width/2,a.xy[1]+y*a.width/2,a.xy[2]+(a.actor?.prone?1:a.height)*.9]));
 const possible=bodies.filter(o=>o!==a&&o!==b&&[0,1].every(k=>o.xy[k]+8>=Math.min(a.xy[k],b.xy[k])-a.width/2&&o.xy[k]-8<=Math.max(a.xy[k],b.xy[k])+a.width/2));
 let best=3;
 for(const start of starts){let degree=0;for(const body of possible){const blocked=ends.filter(end=>rayBox(start,end,body)).length;degree=Math.max(degree,blocked===8?3:blocked>=6?2:blocked>=4?1:0);}best=Math.min(best,degree);}
 return {degree:best,bonus:best===2?5:best===1?2:0,total:best===3,basis:'declared silhouette ray samples and best single obstruction; XPHB cover thresholds'};
}
// Choose an endpoint in the same measured range convention used by attacks.
// A Euclidean centre-radius is wrong for rectangular control spaces: on a
// diagonal it enters the target's space and then gets stopped just out of reach.
export function approachPoint(a,b,desired){
 if(Math.abs(a.xy[2]-b.xy[2])>EPS)return null;
 if(reachDistance(a,b)<=desired+EPS)return [...a.xy];
 if(!Number.isFinite(desired)||desired<5)throw Error('unbound approach reach');
 const delta=a.xy.map((x,i)=>x-b.xy[i]),half=(a.width+b.width)/2;
 let scale;
 if(desired===5)scale=Math.min(1,half/Math.max(Math.abs(delta[0]),Math.abs(delta[1])));
 else{let lo=0,hi=1;for(let i=0;i<55;i++){const mid=(lo+hi)/2,p=b.xy.map((x,k)=>x+delta[k]*mid),range=reachDistance({...a,xy:p},b);if(range>desired)hi=mid;else lo=mid;}scale=(lo+hi)/2;}
 return b.xy.map((x,i)=>x+delta[i]*scale);
}
