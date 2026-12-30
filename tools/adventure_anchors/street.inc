// One call to planWalk, with no actions, reactions or new observations.
// Populate in bodies() order. Never pass this index to movement execution.
function streetPlan(r,known,budget) {
  const [x,y]=r.xy, cells=Math.floor(budget/5);
  if (!Number.isInteger(cells)||cells<0||cells>48) return blockAt;
  const width=cells*2+1;
  const index=new Array(width*width);
  const empty={hard:[],contacts:[]}, wall={hard:['building'],contacts:[]};
  const linked=new Set([r.id,r.rider,r.mount,aid.patient(r)?.id].filter(Boolean));
  const moving={xy:[0,0],width:r.width};
  function add(b,building){
    const reach=(r.width+b.width)/2;
    const west=Math.max(-cells,Math.ceil((b.xy[0]-reach-x)/5));
    const east=Math.min(cells,Math.floor((b.xy[0]+reach-x)/5));
    const south=Math.max(-cells,Math.ceil((b.xy[1]-reach-y)/5));
    const north=Math.min(cells,Math.floor((b.xy[1]+reach-y)/5));
    for(let i=west;i<=east;++i)for(let j=south;j<=north;++j){
      moving.xy[0]=x+i*5;
      moving.xy[1]=y+j*5;
      if(!overlap(moving,b))continue;
      const at=(i+cells)*width+(j+cells);
      if(building){index[at]=wall;continue;}
      if(index[at]===wall)continue;
      const cell=index[at]??={hard:[],contacts:[]};
      cell.contacts.push(b);
      if(hostile(r,b)&&able(b.actor)&&!(r.width>=b.width+10||b.width>=r.width+10))
        cell.hard.push(b);
    }
  }
  for(const b of buildings)if(b.hp>0)add(b,true);
  for(const b of bodies())if(!linked.has(b.id)&&known.has(b.id)&&!b.actor.dead&&!b.departed)add(b,false);
  const verify=process.env.RECHECK_STREET==='true';
  return (actor,p,facts)=>{
    const i=(p[0]-x)/5+cells, j=(p[1]-y)/5+cells;
    if(actor!==r||facts!==known||!Number.isInteger(i)||!Number.isInteger(j)||
       i<0||i>=width||j<0||j>=width)return blockAt(actor,p,facts);
    const row=index[i*width+j]??empty;
    if(verify){
      const other=blockAt(actor,p,facts);
      for(const k of ['contacts','hard'])
        if(other[k].length!==row[k].length||other[k].some((v,t)=>v!==row[k][t]))throw Error('changed tile');
    }
    return row;
  };
}
