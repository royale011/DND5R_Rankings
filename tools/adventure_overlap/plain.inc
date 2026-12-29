// Values returned here are the only ones entitled to skip normalization.
// Sort property *names* on a cache miss. Read the current values every time.
const vetted=new WeakSet();
const shapes=new Map();
function ordered(row){
  const keys=Object.keys(row);
  if(keys.length<2)return keys;
  const prev=shapes.get(keys[0]);
  if(prev&&prev.input.length===keys.length){
    let i=1;
    while(i<keys.length&&keys[i]===prev.input[i])i++;
    if(i===keys.length)return prev.names;
  }
  const names=keys.slice().sort();
  if(shapes.size<256||prev)shapes.set(keys[0],{input:keys,names});
  return names;
}
function data(x){
  if(x===null||typeof x==='string'||typeof x==='boolean'||Number.isFinite(x))return x;
  if(vetted.has(x))return x;
  let out;
  if(Array.isArray(x)||x instanceof Set){
    out=[];
    for(const v of x)out.push(data(v));
  }else{
    const proto=x&&Object.getPrototypeOf(x);
    requireThat(x&&(proto===Object.prototype||proto===null),'expected plain data');
    out={};
    for(const k of ordered(x)){
      if(k==='__proto__')Object.defineProperty(out,k,{value:data(x[k]),enumerable:true});
      else out[k]=data(x[k]);
    }
  }
  Object.freeze(out);
  vetted.add(out);
  return out;
}
