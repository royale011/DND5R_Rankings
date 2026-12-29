// Reversible interning of repeated actor snapshots. An equal version alone
// does not count. The exact JSON text distinguishes fields, order and numbers.
function traceKey(s){
  const known=new WeakMap(), unique=new Map(), contents=[];
  function intern(row){
    if(row===null||typeof row!=='object')throw Error("bad journal element");
    if(known.has(row))return known.get(row);
    const full=JSON.stringify(row);
    let k=unique.get(full);
    if(k===undefined){k=contents.length;unique.set(full,k);contents.push(full);}
    known.set(row,k);
    return k;
  }
  const memo=new WeakMap();
  function group(obj){
    if(memo.has(obj))return memo.get(obj);
    const value=Object.entries(obj).map(([name,row])=>[name,intern(row)]);
    memo.set(obj,value);return value;
  }
  const steps=s.audit().map(row=>Object.entries(row).map(([k,v])=>
    (k==='before'||k==='after')&&v&&typeof v==='object'?[k,1,group(v)]:[k,0,v]));
  if(process.env.D5R_CHECK_LOG==='yes'){
    const back=steps.map(values=>Object.fromEntries(values.map(([k,flag,v])=>
      [k,flag?Object.fromEntries(v.map(([id,n])=>[id,JSON.parse(contents[n])])):v])));
    assert.equal(digest(back),digest(s.audit()));
  }
  return digest([steps,contents]);
}
