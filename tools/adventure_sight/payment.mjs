// The matcher is private to one signed consumer. It is not an approval
// to pay. The live source authority still enumerates and commits each cast.
const numeric = ['surge','wind','rages','channel','focus','wild','inspire','lay','quicken','psi','genius','healPool'];
export function resources(actor) {
  const known={};
  for(const key of numeric)if(Number.isFinite(actor[key]))known[key]=actor[key];
  return known;
}
const own=Object.hasOwn;
function equal(a,b) {
  if(Object.is(a,b))return true;
  if(a===null || b===null || typeof a!=='object'||typeof b!=='object')return false;
  if(Array.isArray(b)){
    if(!Array.isArray(a)||Object.getPrototypeOf(a)!==Array.prototype||
      a.length!==b.length || Object.keys(a).length!==b.length)return false;
    for(let i=0;i<b.length;i++)
      if(!own(a,i)||!own(b,i)||!equal(a[i],b[i]))return false;
    return true;
  }
  if(Object.getPrototypeOf(a)!==Object.prototype||Object.getPrototypeOf(b)!==Object.prototype)return false;
  const keys=Object.keys(a),prior=Object.keys(b);
  if(keys.length!==prior.length)return false;
  for(let i=0;i<keys.length;i++){
    const k=keys[i];
    if(k!==prior[i]||!equal(a[k],b[k]))return false;
  }
  return true;
}
export function reuse(make,issued,compare,verify) {
  let old,previous;
  return packet=>{
    // Compare against the previously issued frozen state, not a pointer
    // into the actor. Missing fields and different key order force a miss.
    if(old && Object.is(old[0],packet[0])&&Object.is(old[1],packet[1])&&
       Object.is(old[2],packet[2])&&Object.is(old[3],packet[3])&&
       equal(packet[4],previous.state)){
      if(verify)compare(previous,make(packet));
      return previous;
    }
    old=undefined;
    const next=make(packet);
    if(issued(next)&&packet.slice(0,4).every(x=>typeof x==='number'||typeof x==='string')){
      old=packet.slice(0,4);previous=next;
    }
    return next;
  };
}
