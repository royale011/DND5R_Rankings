const fast=process.env.D5R_ORIGINAL!=='yes';
const normalized=new WeakSet();
function equivalent(a,b){
  if(Object.is(a,b))return true;
  if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false;
  if(!Array.isArray(b)&&Object.getPrototypeOf(b)!==Object.prototype&&Object.getPrototypeOf(b)!==null)return false;
  const ks=Object.keys(b);
  return ks.length===Object.keys(a).length&&(!Array.isArray(b)||a.length===b.length)&&
    ks.every(k=>Object.hasOwn(a,k)&&equivalent(a[k],b[k]));
}
function data(x){
  if(!fast)return original(x);
  if(x===null||typeof x==='boolean'||typeof x==='string'||Number.isFinite(x)||normalized.has(x))return x;
  let v;
  if(Array.isArray(x)||x instanceof Set){
    v=Array.from(x,data);
  }else{
    requireThat(x&&[Object.prototype,null].includes(Object.getPrototypeOf(x)),'expected plain data');
    v={};
    for(const k of Object.keys(x).sort()){
      if(k==='__proto__')Object.defineProperty(v,k,{value:data(x[k]),enumerable:true});
      else v[k]=data(x[k]);
    }
  }
  Object.freeze(v);
  normalized.add(v);
  return v;
}
