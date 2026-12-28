// Bounded tables hold numbers and proposals only. No observer, character or event
// is shared. Every movement still runs the live obstruction and reaction checks.
import assert from 'node:assert/strict';

const audit = process.env.VERIFY_TERRAIN === 'yes';
const counters = Object.create(null);
const sightTable = new Map(), plans = new Map(), lengths = new Map();
export function totals() { return {...counters}; }
function add(k){ counters[k]=(counters[k]??0)+1; }
function remember(table,k,v,limit){
  if(table.size>=limit)table.delete(table.keys().next().value);
  table.set(k,v);
  return v;
}

// Each sealed street instance has its own module. Each silhouette is
// indexed by occupied coordinates, height (including prone) and width.
// Only two signed building boxes can obstruct these rays. If that changes
// or a building is itself an endpoint we compute the original sight line.
const silhouettes = new Map();
function shape(r){
  const x=r.xy[0]*2, y=r.xy[1]*2, w=r.width, h=r.actor?.prone?1:r.height,z=r.z??0;
  if(!Number.isInteger(x)||Math.abs(x)>8191||!Number.isInteger(y)||Math.abs(y)>8191||
      !Number.isInteger(w)||w<1||w>=32||!Number.isInteger(h)||h<1||h>=32||
      !Number.isInteger(z)||z<0||z>=256)return -1;
  const k=((((x+8192)*16384+y+8192)*32+w)*32+h)*256+z;
  let i=silhouettes.get(k);
  if(i===undefined){
    if(silhouettes.size>=65536)return -1;
    i=silhouettes.size;
    silhouettes.set(k,i);
  }
  return i;
}
function fixed(r,x,id){
  return r.id===id&&r.xy[0]===x&&r.xy[1]===2.5&&r.z===0&&r.width===10&&r.height===8;
}
export function visible(a,b,buildings,slow){
  const u=buildings[0],v=buildings[1];
  if(buildings.length!==2||!fixed(u,-62.5,'western-tent')||!fixed(v,62.5,'eastern-tent')||
     a.id===u.id||a.id===v.id||b.id===u.id||b.id===v.id)return slow();
  const start=shape(a),end=shape(b);
  if(start<0||end<0)return slow();
  const key=(start*65536+end)*4+Number(u.hp>0)+2*Number(v.hp>0);
  const prior=sightTable.get(key);
  if(prior===undefined){
    add('sightNew');
    return remember(sightTable,key,slow(),32768);
  }
  add('sightReuse');
  if(audit)assert.equal(slow(),prior,'sight changed');
  return prior;
}

export function proposals(terms,estimate,generate){
  // terms are supplied by the existing known-occupant planner. The argument
  // to estimate must be replayed in order to preserve the range ledger.
  const key=JSON.stringify(terms);
  if(plans.has(key)){
    const {way,queries}=plans.get(key);
    add('planReuse');
    if(audit){
      let i=0;
      const now=generate(point=>{
        const [x,y,v]=queries[i++];
        assert.deepEqual(point,[x,y]);
        const actual=estimate(point);
        assert.equal(v,actual);
        return actual;
      });
      assert.equal(queries.length,i);
      assert.deepEqual(way,now,'different walking costs');
    } else {
      for(const [x,y,v] of queries)assert.equal(estimate([x,y]),v);
    }
    return way.map(s=>({p:s.p.slice(),cost:s.cost}));
  }
  add('planNew');
  const queries=[];
  const way=generate(point=>{
    const cost=estimate(point);
    queries.push([point[0],point[1],cost]);
    return cost;
  });
  if(queries.length<=1024)remember(plans,key,{way:structuredClone(way),queries},512);
  return way;
}

// A range starts with no diagonal debt. Budgeted movement, changing zones,
// actual occupancy, height, visibility and damage are not distance queries.
export function lengthOf(mode,a,b,compute){
  const x=Math.abs(a[0]-b[0]),y=Math.abs(a[1]-b[1]),z=Math.abs(a[2]-b[2]);
  if(![a,b].every(v=>Array.isArray(v)&&v.length===3&&v.every(n=>Number.isSafeInteger(n)&&n%5===0))
      || Math.max(x,y,z)>4095 || !['square','alternating'].includes(mode))return compute();
  const key=(((x*4096)+y)*4096+z)*2+Number(mode==='alternating');
  if(!lengths.has(key)){
    add('rangeNew');
    return remember(lengths,key,compute(),8192);
  }
  const result=lengths.get(key);
  add('rangeReuse');
  if(audit)assert.equal(result,compute(),'different range');
  return result;
}
