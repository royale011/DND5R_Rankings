// Exact, process-local comparison. Hashes in reports are witnesses, not the
// predicate for sharing. Different callable identities fail closed.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
export function stamp(text) {return createHash("sha256").update(text).digest('hex');}
export function identity() {
  const symbols=new Map();
  function token(x) {
    if(!symbols.has(x))symbols.set(x,symbols.size);
    return symbols.get(x);
  }
  return (root)=>{
    const ids=new Map();
    function value(x){
      if(x===null||typeof x==='boolean'||typeof x==='string')return x;
      if(typeof x==='number')return Number.isFinite(x)&&!Object.is(x,-0)?x:['number',Object.is(x,-0)?'-0':String(x)];
      if(typeof x==='undefined')return ['void'];
      if(typeof x==='bigint')return ['bigint',x.toString()];
      if(typeof x==='symbol'||typeof x==='function')return [typeof x,token(x)];
      if(ids.has(x))return ['ref',ids.get(x)];
      ids.set(x,ids.size);
      if(x instanceof Map)return ['map',Array.from(x,([k,v])=>[value(k),value(v)])];
      if(x instanceof Set)return ['set',Array.from(x,value)];
      assert(!(x instanceof WeakMap||x instanceof WeakSet||ArrayBuffer.isView(x)||x instanceof ArrayBuffer||x instanceof Date),'opaque external state');
      const proto=Object.getPrototypeOf(x);
      const fields=Reflect.ownKeys(x).map(k=>{
        const desc=Object.getOwnPropertyDescriptor(x,k);
        return [value(k),+desc.enumerable,+desc.configurable,'value' in desc?[+desc.writable,value(desc.value)]:[value(desc.get),value(desc.set)]];
      });
      return [proto===null?'null':token(proto),Object.isExtensible(x),fields];
    }
    return JSON.stringify(value(root));
  };
}
