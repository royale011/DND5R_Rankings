// Private to one instance; a stored value is immutable and every source is
// checked before reuse, including balances owned by somebody else.
function sameLive(x,y) {
  if(Object.is(x,y))return true;
  if(!x||!y||typeof x!=='object'||typeof y!=='object'||Object.getPrototypeOf(x)!==Object.getPrototypeOf(y))return false;
  if(Array.isArray(x)){if(x.length!==y.length)return false;}
  else if(Object.getPrototypeOf(x)!==Object.prototype)return false;
  const keys=Object.keys(y),prior=Object.keys(x);
  if(keys.length!==prior.length)return false;
  for(let i=0;i<keys.length;i++)if(prior[i]!==keys[i]||!sameLive(x[keys[i]],y[keys[i]]))return false;
  return true;
}
function readOnly(obj){
  if(obj&&typeof obj==='object'){
    if(!Array.isArray(obj)&&Object.getPrototypeOf(obj)!==Object.prototype)throw Error('non-wire snapshot');
    for(const key of Object.keys(obj))readOnly(obj[key]);Object.freeze(obj);
  }
  return obj;
}
function forOne(){
  let key,last;
  return (row,construct)=>{
    if(process.env.D5R_ORIGINAL==='yes')return construct();
    if(key&&sameLive(key,row))return last;
    const fresh=readOnly(construct());
    key=structuredClone(row);last=fresh;return fresh;
  };
}
