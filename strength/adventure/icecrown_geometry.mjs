// Map 4 (1700x1070), north up. Centre of local cell (0,0) ≈ pixel (552,380),
// pitch ≈17–18 pixels. Dais ≈(552,578), i.e. 11–12 cells from the sill.
// A conservative subset of floor, NOT a claim that the rest is impassable.
export const D='Valithria', L=['lich-west','lich-east'], ids=['Wizard','Cleric','Warlock','Rogue'];
export const real='F2',dream='Dream';
const rect=(x,y,w=1)=>({x,y,w});
export const portal=Object.freeze(rect(0,6));
const dist=(a,b)=>5*Math.max(0,a.x-b.x-b.w+1,b.x-a.x-a.w+1,a.y-b.y-b.w+1,b.y-a.y-a.w+1);
const supported=(p,z)=>z===dream? Math.abs(p.x)<=3&&Math.abs(p.y)<=4:
  (p.y>=1&&p.y<=13&&Math.abs(p.x)<=(p.y===1?1:4));
export function board(){
  const seats=[[-1,2],[0,1],[0,2],[-1,1]];
  const at=new Map(ids.map((id,i)=>[id,{...rect(...seats[i]),zone:real}]));
  at.set(L[0],{...rect(-4,11),zone:real});at.set(L[1],{...rect(4,11),zone:real});
  const body={[real]:rect(-1,10,3),[dream]:rect(-1,0,3)}; // Huge 3x3, not illustration extent
  const pos=(id,z)=>id===D?body[z]:at.get(id)?.zone===z?at.get(id):null;
  const zone=id=>at.get(id)?.zone??real;
  const distance=(a,b,z=zone(a))=>{const x=pos(a,z),y=pos(b,z);return x&&y?dist(x,y):Infinity;};
  // In the supported central strip the raised lines and rune rings are floor
  // decoration, not opaque walls. No inference about corners beyond the strip.
  const targets=(id,range,z=zone(id))=>[...ids,D,...L].filter(other=>distance(id,other,z)<=range);
  const free=(p,z,id)=>supported(p,z)&&dist(p,body[z])>0&&[...at].every(([other,q])=>id===other||q.zone!==z||dist(p,q)>0);
  function move(id,x,y,remaining){const p=at.get(id),q=rect(x,y);
    if(remaining<5||dist(p,q)!==5||!free(q,p.zone,id))return false;
    at.set(id,{...q,zone:p.zone});return true;
  }
  function through(id,to,preferred){const p=at.get(id);
    if(to===dream&&(p.zone!==real||dist(p,portal)!==0))throw Error('not at open doorway');
    if(p.zone===to)throw Error('not crossing planes');
    // Deterministic nearest free landing in supported region; no overlap.
    const cells=[];for(let y=-4;y<=13;y++)for(let x=-4;x<=4;x++)if(free(rect(x,y),to,id))cells.push(rect(x,y));
    cells.sort((a,b)=>dist(a,preferred)-dist(b,preferred)||Math.abs(a.x-preferred.x)-Math.abs(b.x-preferred.x)||Math.abs(a.y-preferred.y)-Math.abs(b.y-preferred.y));
    if(!cells.length)throw Error('landing not bound');at.set(id,{...cells[0],zone:to});return {...p};
  }
  // Find one legal 5-foot step of a shortest stationary-board route. Occupied
  // creature squares are conservatively excluded; never jump past a blocker.
  function next(id,goal){const z=zone(id),q=[[at.get(id),null]],seen=new Set();
    for(let i=0;i<q.length;i++){const [p,first]=q[i];if(goal(p,z))return first;
      for(const [dx,dy] of [[0,1],[-1,1],[1,1],[-1,0],[1,0],[0,-1],[-1,-1],[1,-1]]){
        const n=rect(p.x+dx,p.y+dy),k=n.x+','+n.y;if(seen.has(k)||!free(n,z,id))continue;
        seen.add(k);q.push([n,first??n]);}}
    return null;
  }
  return {zone,pos,distance,targets,move,through,stepToDoor:id=>next(id,p=>dist(p,portal)===0),
    stepToTouch:id=>next(id,(p,z)=>dist(p,body[z])===5),atDoor:id=>!!pos(id,real)&&dist(at.get(id),portal)===0,
    copy:id=>({...pos(id,zone(id)),zone:zone(id)}),portalReach:dist(portal,body[real])};
}
