// All reference keys are derived from a detached, single-entry copy. Read
// the complete current key list and every live field on every lookup.
function reference(saved){
  if(!saved||typeof saved!=='object')return {v:saved};
  const keys=Object.keys(saved);
  return {p:Object.getPrototypeOf(saved),keys,values:keys.map(k=>reference(saved[k])),length:Array.isArray(saved)?saved.length:-1};
}
function matches(row,shape){
  if(!shape.keys)return Object.is(shape.v,row);
  if(!row||typeof row!=='object'||Object.getPrototypeOf(row)!==shape.p||
     (shape.length>=0&&row.length!==shape.length))return false;
  const keys=Object.keys(row);
  if(keys.length!==shape.keys.length)return false;
  for(let i=0;i<keys.length;i++){
    const key=keys[i];
    if(key!==shape.keys[i]||!matches(row[key],shape.values[i]))return false;
  }
  return true;
}
const exactCheck=process.env.SIGHT_CHECK==='yes'||process.env.OBSERVE_COSTS==='check';
function accepts(input,saved){
  const result=matches(input,saved.shape);
  if(exactCheck&&result!==same(input,saved.key))throw Error('different live value');
  return result;
}
