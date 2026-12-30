// Co-locate related packets for storage only. A block cannot substitute one
// roll, lane, opening or object graph for another.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {zstdCompressSync, zstdDecompressSync, constants} from 'node:zlib';
import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import {resolve} from 'node:path';

const sign = bytes => createHash('sha256').update(bytes).digest('hex');
const inflate = bytes => zstdDecompressSync(bytes, {maxOutputLength:64<<20});
const encode = (bytes, group=false) => zstdCompressSync(bytes, {params:{
  [constants.ZSTD_c_compressionLevel]:6,
  ...(group ? {[constants.ZSTD_c_windowLog]:25} : {})
}});
const here = (dir, file) => resolve(dir, file);
function slice(bytes,at,len,signature) {
  assert(Number.isSafeInteger(at) && at>=0 && Number.isSafeInteger(len) && len>0);
  const chunk=bytes.subarray(at,at+len);
  assert.equal(chunk.length,len);
  assert.equal(sign(chunk),signature);
  return chunk;
}
function series(){
  const groups=[];
  // Four positions of each seed, two seeds per block.
  for(let i=244;i<308;i+=2){
    groups.push([0,64,128,192,1,65,129,193].map(k=>k+i));
  }
  for(let i=192;i<244;i+=8){
    groups.push(Array.from({length:Math.min(8,244-i)},(_,k)=>k+i));
  }
  return groups;
}
function inputs(index){
  return new Map(index.items.map(([i,,row])=>[i,row.packet]));
}
function save(dir,out) {
  const manifest=readFileSync(here(dir,'manifest.json'));
  const meta=JSON.parse(manifest);
  const data=readFileSync(here(dir,'frames.bin'));
  assert(data.length<=64<<20 && data.length===meta.bytes);
  assert.equal(sign(data),meta.data);
  const catalog=inputs(meta.index),parts=new Map();
  let offset=0;
  for(const [i,row] of catalog){
    parts.set(i,slice(data,offset,row.stored,row.address));
    offset+=row.stored;
  }
  assert.equal(offset,data.length);
  const blocks=[],book=[];
  for(const ids of series()){
    const raw=ids.map(i=>inflate(parts.get(i)));
    const lengths=raw.map(x=>x.length);
    assert(lengths.reduce((a,b)=>a+b,0)<=(64<<20));
    const packet=encode(Buffer.concat(raw),true);
    blocks.push(packet);
    book.push({ids,lengths,size:packet.length,address:sign(packet)});
  }
  const payload=Buffer.concat(blocks);
  const descr=Buffer.from(JSON.stringify({v:1,source:sign(manifest),data:sign(payload),book}));
  mkdirSync(out,{mode:0o700});
  for(const [key,bytes] of [['blocks.bin',payload],['directory.json',descr],['manifest.json',manifest]]){
    writeFileSync(here(out,key),bytes,{flag:'wx',mode:0o600});
  }
  console.log(sign(descr));
}

function extract(dir,out,pin){
  const descr=readFileSync(here(dir,'directory.json'));
  assert.equal(sign(descr),pin);
  const info=JSON.parse(descr);
  const manifest=readFileSync(here(dir,'manifest.json'));
  assert.equal(info.source,sign(manifest));
  const meta=JSON.parse(manifest),catalog=inputs(meta.index);
  const data=readFileSync(here(dir,'blocks.bin'));
  assert.equal(info.v,1);
  assert.equal(info.data,sign(data));
  assert.deepEqual(info.book.map(x=>x.ids),series());
  let offset=0;
  const fresh=new Map();
  for(const {ids,lengths,address,size} of info.book){
    const block=inflate(slice(data,offset,size,address));
    offset+=size;
    let pos=0;
    assert.equal(ids.length,lengths.length);
    for(let k=0;k<ids.length;k++){
      const i=ids[k],n=lengths[k];
      const part=encode(block.subarray(pos,pos+n));
      const original=catalog.get(i);
      assert.equal(part.length,original.stored);
      assert.equal(sign(part),original.address);
      fresh.set(i,part);
      pos+=n;
    }
    assert.equal(pos,block.length);
  }
  assert.equal(offset,data.length);
  const payload=Buffer.concat(Array.from(catalog.keys(),id=>fresh.get(id)));
  assert.equal(sign(payload),meta.data);
  mkdirSync(out,{mode:0o700});
  writeFileSync(here(out,'frames.bin'),payload,{flag:'wx',mode:0o600});
  writeFileSync(here(out,'manifest.json'),manifest,{flag:'wx',mode:0o600});
}
const [op,dir,out,pin]=process.argv.slice(2);
if(op==='save')save(dir,out);
else {assert.equal(op,'extract');extract(dir,out,pin);}
