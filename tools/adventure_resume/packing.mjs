// Entry dictionaries preserve reconstruction order, object numbers and identity.
// Repetition means an identical *layout*, never a shared mutable entity.
import assert from 'node:assert/strict';
export function arrange(doc) {
  let last=-1;
  const table=new Map(),patterns=[],code=[],refs=[];
  function token(v){
    if(!Array.isArray(v))return v;
    if(v.length===2&&v[0]==='v'&&Number.isInteger(v[1])){
      const index=v[1];
      if(index===last+1){last++;refs.push(0);}
      else refs.push(index+1);
      return {};
    }
    return v.map(token);
  }
  for(const row of doc.graph){
    const entry=token(row);
    const tag=JSON.stringify(entry);
    if(!table.has(tag)){
      table.set(tag,patterns.length);
      patterns.push(entry);
    }
    code.push(table.get(tag));
  }
  const {graph,...prefix}=doc;
  return {prefix,patterns,code,refs};
}

export function restoreLayout({prefix,patterns,code,refs}) {
  assert(code.length<400000&&refs.length<4000000&&patterns.length<=code.length);
  let count=0,last=-1;
  function token(v){
    if(v!==null&&typeof v==='object'&&!Array.isArray(v)){
      const r=refs[count++];
      assert(Number.isInteger(r)&&r>=0&&r<=code.length);
      return ['v',r?r-1:++last];
    }
    if(!Array.isArray(v))return v;
    return v.map(token);
  }
  const graph=code.map(n=>{
    assert(Number.isInteger(n)&&n>=0&&n<patterns.length);
    return token(patterns[n]);
  });
  assert.equal(count,refs.length);
  assert(last<graph.length);
  return {...prefix,graph};
}
