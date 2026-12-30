// This part accepts only frozen data properties. Freezing a mutable
// container or an accessor is not enough. Keep the previous structural check.
const immutableBooks=new WeakSet();
function deeplyFixed(x){
  if(!x||typeof x!=='object')return typeof x!=='function';
  if(immutableBooks.has(x))return true;
  const proto=Object.getPrototypeOf(x);
  if(!Object.isFrozen(x)||!(proto===Object.prototype||proto===null||
      (Array.isArray(x)&&proto===Array.prototype)))return false;
  for(const k of Object.keys(x)){
    const d=Object.getOwnPropertyDescriptor(x,k);
    if(!d||!('value' in d)||!deeplyFixed(d.value))return false;
  }
  immutableBooks.add(x);
  return true;
}
const fixedSnapshot=fast&&process.env.D5R_SNAPSHOT!=="prior";
