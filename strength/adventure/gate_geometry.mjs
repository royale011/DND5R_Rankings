// Pure AUTHORED geometry. No cast, actor, admission history, or implied RAW
// people/round here. Portal existence permits one edge, not all movement.
const check=(v,m)=>{if(!v)throw new Error(m);};
const nat=n=>Number.isSafeInteger(n)&&n>=0;
export const roundSeconds=6;
export const assumptions = 'Two level, clear, finite platforms terminate at the vertical portal faces. Each front looks down its platform; backs are not routes. The disk is in clear air at the lip (including below deck); decks are flush with the marked crossing height. The guide sees the unoccupied opening from a separate overlook 30 ft away. Parallel 5-ft files, 6-ft head clearance, centered rectangular passage inscribed in the disk. Each file continues to the matching nearest free front cell; if that cell is occupied, wait rather than try another landing. No squeeze, diagonal, passing or merging. Files hold for the first six mission seconds, then walk on the fixed mission +7,+13,... grid, whether or not a portal exists. Each cooperative round the leading end moves first. Intake starts one square beyond the arrival cell. Fully blocked files wait until the route or orders change. This is a marked walking drill, not mass initiative.';
export const zone=x=>x<0?'approach':x===0?'landing':'received';
const defaults={lanes:2,diameter:20,originDepth:1000,havenDepth:128,setback:0,spacing:1};
export function laneMap(options={}){
  check(Object.keys(options).every(k=>Object.hasOwn(defaults,k)),'unreviewed approach geometry');
  const m={...defaults,...options};
  check(Object.values(m).every(nat)&&m.lanes>0&&m.originDepth>0&&m.havenDepth>=2&&m.spacing>0,'invalid lane dimensions');
  check(m.diameter>=5&&m.diameter<=20,'Gate diameter outside spell limits');
  // Width alone is not enough: the top AND bottom corners must fit. The
  // circle is centered halfway up the usable rectangle, not tangent to it.
  check((5*m.lanes)**2+6**2<=m.diameter**2,'unsupported geometry: usable rectangle does not fit disk');
  return Object.freeze(m);
}
export function stage(map,demand){
  check(nat(demand)&&demand>0&&map.setback+1+Math.floor((demand-1)/map.lanes)*map.spacing<=map.originDepth,'demand does not fit authored approach');
  return Array.from({length:demand},(_,i)=>({id:`evacuee-${i+1}`,lane:i%map.lanes,x:-1-map.setback-Math.floor(i/map.lanes)*map.spacing}));
}

// An iterator of global round boundaries, not a clock. No method to reset it
// on cast, closure, refusal or change of direction. World time belongs to Session.
export function fileTurns(firstAt,deadlineAt){
  check(nat(firstAt)&&nat(deadlineAt)&&firstAt<deadlineAt,'invalid file schedule');
  let round=0;
  return function* through(to){
    check(nat(to)&&to<=deadlineAt,'outside task horizon');
    for(let at=firstAt+round*roundSeconds;at<=to&&at<deadlineAt;at+=roundSeconds)yield {at,round:round++};
  };
}

/** A turn consumes each walked cell (including entering the seam). -1 and 0
 * are the two front cells. Grid tie-break: matching lane, front side. Never
 * teleport farther down the line to bypass a blockage. Reception is a later
 * checkpoint transition, with capacity returned when someone walks back out.
 * Coordinates increase outward; direction -1 turns around on BOTH platforms.
 */
export function laneRound({map,positions,speed,dash,direction,capacity,portalOpen}){
  check(typeof portalOpen==='boolean','need actual seam state');
  check(nat(speed)&&speed>0&&speed%5===0&&typeof dash==='boolean'&&[1,-1].includes(direction)&&nat(capacity),'invalid bounded turn plan');
  const rows=positions.map(r=>({...r})),occupied=new Set(),ids=new Set();
  const cell=(lane,x)=>lane+':'+x;
  for(const {id,lane,x} of rows){
    const k=cell(lane,x);
    check(typeof id==='string'&&id&&!ids.has(id)&&nat(lane)&&lane<map.lanes&&Number.isSafeInteger(x)&&x>=-map.originDepth&&x<map.havenDepth&&!occupied.has(k),'invalid or occupied passenger position');
    occupied.add(k);ids.add(id);
  }
  let received=rows.filter(r=>r.x>0).length;
  check(received<=capacity,'invalid initial intake occupancy');
  const turns=[],entries=[],intakes=[],transitions=[];
  for(const r of [...rows].sort((a,b)=>direction*(b.x-a.x)||a.lane-b.lane)){
    const from=r.x;
    let action=1,remaining=speed,stop=null;
    if(dash){action--;remaining+=speed;} // their only action; no carry between turns
    const budget=remaining;
    while(remaining>=5){
      const next=r.x+direction,k=cell(r.lane,next),crossing=(next<0)!==(r.x<0);
      if(next < -map.originDepth || next>=map.havenDepth){stop='lane-end';break;}
      if(crossing&&!portalOpen){stop='closed-seam';break;}
      if(occupied.has(k)){stop='occupied';break;}
      if(r.x===0&&next===1){
        const accepted=received<capacity;
        intakes.push({id:r.id,accepted});
        if(!accepted){stop='receiver-refused';break;}
        received++;
      }
      if(r.x===1&&next===0)received--;
      if(crossing)entries.push({id:r.id,direction,lane:r.lane,from:r.x,to:next});
      if(zone(r.x)!==zone(next))transitions.push({id:r.id,from:zone(r.x),to:zone(next),crossing});
      occupied.delete(cell(r.lane,r.x));occupied.add(k);r.x=next;remaining-=5;
    }
    turns.push({id:r.id,lane:r.lane,from,to:r.x,budget,moved:budget-remaining,action:dash?'Dash':null,actionLeft:action,stop});
  }
  return {positions:rows,turns,entries,intakes,transitions};
}
