// One synchronous, sealed 2E episode. The player never has access to the
// bindings, past of another party, checkpoint or alternative policy.
import assert from 'node:assert/strict';
let bindings=[];
export function reset(){ bindings=[]; }
export function register(name,read,apply) {bindings.push({name,read,apply});}
export function roots(){return bindings.map(({name,read})=>[name,read()]);}

// Keep object identity, aliasing, insertion order and the original property
// descriptors. Immutable session events and their snapshots are append-only.
export function save(){
 const registered=bindings.slice(), parts=roots(), seen=new Set(), undo=[];
 function visit(obj) {
   if(obj===null||typeof obj!=='object'||seen.has(obj))return;
   seen.add(obj);
   if(obj instanceof Map || obj instanceof Set) {
     const entries=[...obj], map=obj instanceof Map;
     undo.push(()=>{obj.clear();for(const e of entries){if(map)obj.set(e[0],e[1]);else obj.add(e);}});
     for(const e of entries){if(map){visit(e[0]);visit(e[1]);}else visit(e);}
     return;
   }
   assert(!(obj instanceof WeakMap || obj instanceof WeakSet || ArrayBuffer.isView(obj) || obj instanceof ArrayBuffer),'unregistered state');
   if(Array.isArray(obj)){
     const before=obj.slice();
     if(!Object.isFrozen(obj))undo.push(()=>{
        obj.length=0;
        for(let i=0;i<before.length;i++)if(i in before)obj[i]=before[i];
        obj.length=before.length;
     });
     for(const item of obj)visit(item);
     return;
   }
   const ds=Object.getOwnPropertyDescriptors(obj),keys=Reflect.ownKeys(ds);
   if(!Object.isFrozen(obj))undo.push(()=>{
     for(const k of Reflect.ownKeys(obj))if(!Object.hasOwn(ds,k))delete obj[k];
     for(const key of keys) {
       const prev=ds[key],live=Object.getOwnPropertyDescriptor(obj,key);
       if(!live||!('value' in prev)||!Object.is(prev.value,live.value)||
          prev.writable!==live.writable||prev.enumerable!==live.enumerable||
          prev.configurable!==live.configurable)Object.defineProperty(obj,key,prev);
     }
     assert.deepEqual(Reflect.ownKeys(obj),keys,'field order changed');
   });
   for(const k of keys)visit(ds[k].value);
 }
 for(const [name,state] of parts)visit(state);
 return {nodes:seen.size, rewind(){
   assert.equal(bindings.length,registered.length);
   for(let i=0;i<registered.length;i++)assert.equal(bindings[i],registered[i]);
   for(const fn of undo)fn();
   for(let i=0;i<parts.length;i++)registered[i].apply(parts[i][1]);
 }};
}

export function detach(){const current=bindings;bindings=[];return current;}
export function attach(previous){bindings=previous;}
