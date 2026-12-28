// Checkpoints contain data only. Functions and live class instances are
// addressed relative to a new, independently checked opening. Never revive
// code, prototypes, active callbacks or handles from untrusted input.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {zstdCompressSync,zstdDecompressSync,constants} from 'node:zlib';
import {arrange,restoreLayout} from './packing.mjs';
import {readFileSync,writeFileSync} from 'node:fs';

const digest=b=>createHash('sha256').update(b).digest('hex');
const MAX=64<<20;
function atom(v) {
  switch(typeof v) {
    case 'undefined':return ['u'];
    case 'bigint':return ['i',String(v)];
    case 'number':return Number.isFinite(v)&&!Object.is(v,-0)?v:['n',Object.is(v,-0)?'-0':String(v)];
    case 'boolean':case 'string':return v;
  }
  if(v===null)return null;
  throw Error('unknown literal');
}

function leaf(v){return v===null||!['object','function','symbol'].includes(typeof v);}
function tag(v) {
  if(typeof v==='function'||typeof v==='symbol')return 'anchor';
  if(Array.isArray(v))return 'list';
  if(v instanceof Set)return 'set';
  if(v instanceof Map)return 'map';
  const p=Object.getPrototypeOf(v);
  if(p===Object.prototype)return 'record';
  if(p===null)return 'dictionary';
  if(p.constructor?.name==='Dice')return 'dice';
  assert(!(v instanceof WeakMap||v instanceof WeakSet||ArrayBuffer.isView(v)),'volatile state');
  return 'instance';
}
function state(obj,ref) {
  const t=tag(obj);
  if(t==='anchor')return [t,typeof obj==='function'?obj.name:String(obj)];
  if(t==='set')return [t,Array.from(obj,ref)];
  if(t==='map')return [t,Array.from(obj,([k,v])=>[ref(k),ref(v)])];
  const closed=Object.isFrozen(obj)?1:0;
  assert(closed||Object.isExtensible(obj));
  if(t==='list'){
    assert(Object.keys(obj).length===obj.length);
    return [t,closed,obj.map(ref)];
  }
  const keys=Reflect.ownKeys(obj);
  const vals=keys.map(k=>{
    const d=Object.getOwnPropertyDescriptor(obj,k);
    const code=+d.enumerable+2*Number(!!d.writable)+4*Number(d.configurable);
    if(!('value'in d))return [code+8,ref(d.get),ref(d.set)];
    if(code===(closed?1:7))return ref(d.value);
    return ['d',code,ref(d.value)];
  });
  return [t,closed,keys.map(ref),vals];
}

export function registry(roots){
  const anchors=[],ids=new Map();
  let dicePrototype;
  const base=v=>{
    if(leaf(v))return atom(v);
    if(!ids.has(v)){ids.set(v,anchors.length);anchors.push(v);}
    return ['a',ids.get(v)];
  };
  const original=roots();
  for(const [,fields] of original)for(const f of fields)base(f);
  const initial=[];
  for(let i=0;i<anchors.length;i++){
    if(tag(anchors[i])==='dice')dicePrototype=Object.getPrototypeOf(anchors[i]);
    initial.push(JSON.stringify(state(anchors[i],base)));
  }
  const sign=digest(JSON.stringify([original.map(([k])=>k),initial]));
  function pack(extra){
    const additions=new Map(),nodes=[];
    const ref=x=>{
      if(leaf(x))return atom(x);
      if(ids.has(x))return ['a',ids.get(x)];
      if(!additions.has(x)){additions.set(x,nodes.length);nodes.push(x);}
      return ['v',additions.get(x)];
    };
    const fields=roots().map(([name,r])=>[name,r.map(ref)]);
    const entry=ref(extra),edits=[];
    for(let i=0;i<anchors.length;i++){
      const stmt=state(anchors[i],ref);
      if(JSON.stringify(stmt)!==initial[i])edits.push([i,stmt]);
    }
    const graph=[];
    for(let i=0;i<nodes.length;i++){
      const n=state(nodes[i],ref);
      if(n[0]==='anchor'||n[0]==='instance')throw Error('new dynamic object: '+String(nodes[i]?.constructor?.name)+' '+String(nodes[i]?.name));
      graph.push(n);
    }
    return {version:1,sign,fields,edits,entry,graph};
  }
  function restore(doc,apply){
    assert(doc.version===1&&sign===doc.sign&&doc.graph.length<400000,'unrecognised starting graph');
    const nodes=doc.graph.map(([t])=>{
      if(t==='list')return [];
      if(t==='map')return new Map();
      if(t==='set')return new Set();
      if(t==='dictionary')return Object.create(null);
      if(t==='dice'){assert(dicePrototype);return Object.create(dicePrototype);}
      assert.equal(t,'record');return {};
    });
    function ref(x){
      if(!Array.isArray(x)){assert(leaf(x));return x;}
      const [k,y]=x;
      if(k==='a'||k==='v'){
        const group=k==='a'?anchors:nodes;
        assert(Number.isSafeInteger(y)&&y>=0&&y<group.length);
        return group[y];
      }
      if(k==='u')return undefined;
      if(k==='i')return BigInt(y);
      assert(k==='n'&&['-0','Infinity','-Infinity','NaN'].includes(y));
      return Number(y);
    }
    function hydrate(obj,[t,closed,ks,vals],creating){
      assert(tag(obj)===t && t!=='anchor','incompatible object');
      if(t==='set'){obj.clear();for(const v of closed)obj.add(ref(v));return;}
      if(t==='map'){obj.clear();for(const [k,v] of closed)obj.set(ref(k),ref(v));return;}
      assert(creating||!Object.isFrozen(obj),'write to constant');
      if(t==='list'){
        obj.length=0;
        for(const a of ks)obj.push(ref(a));
      }else{
        const keys=ks.map(ref);
        assert(keys.length===vals.length);
        if(!creating)for(const k of Reflect.ownKeys(obj))if(!keys.includes(k))delete obj[k];
        for(const [i,k]of keys.entries()){
          assert(typeof k==='string'||typeof k==='symbol');
          const v=vals[i];
          let c=closed?1:7,d;
          if(Array.isArray(v)&&typeof v[0]==='number'){
            c=v[0];d={get:ref(v[1]),set:ref(v[2])};
          }else{
            const custom=Array.isArray(v)&&v[0]==='d';
            if(custom)c=v[1];
            d={value:ref(custom?v[2]:v),writable:Boolean(c&2)};
          }
          Object.defineProperty(obj,k,{...d,enumerable:Boolean(c&1),configurable:Boolean(c&4)});
        }
        assert.deepEqual(Reflect.ownKeys(obj),keys);
      }
      if(closed)Object.freeze(obj);
    }
    doc.graph.forEach((spec,i)=>hydrate(nodes[i],spec,true));
    for(const [i,spec] of doc.edits)hydrate(anchors[i],spec,false);
    apply(doc.fields.map(([name,vs])=>[name,vs.map(ref)]));
    return ref(doc.entry);
  }
  return {pack,restore};
}

export function writePart(file,header,data) {
  const raw=Buffer.from(JSON.stringify({header,data}));
  assert(raw.length<=MAX);
  const grouped=arrange(data);
  const encoded=Buffer.from(JSON.stringify({header,data:grouped}));
  assert(encoded.length<=MAX);
  const packet=zstdCompressSync(encoded,{params:{[constants.ZSTD_c_compressionLevel]:6}});
  const decoded=readBytes(packet,header);
  assert(Buffer.from(JSON.stringify({header,data:decoded})).equals(raw),'non-invertible representation');
  writeFileSync(file,packet,{flag:'wx',mode:0o600});
  return {address:digest(packet),raw:raw.length,stored:packet.length};
}
export function readPart(file,header,address){
  const packet=readFileSync(file);
  assert(packet.length<=MAX&&digest(packet)===address,'changed recovery file');
  return readBytes(packet,header);
}
function readBytes(packet,header){
  const obj=JSON.parse(zstdDecompressSync(packet,{maxOutputLength:MAX}));
  assert.deepEqual(obj.header,header,'different input packet');
  return restoreLayout(obj.data);
}
