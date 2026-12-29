// The snapshot creator has already detached its state from the world.
function fixedKey(row,fresh){
  if(process.env.D5R_SNAPSHOT==="prior")return structuredClone(row);
  if(Array.isArray(row)&&row.length>0&&row.slice(0,-1).every(x=>x===null||typeof x!=='object')
    &&sameLive(fresh.state,row.at(-1))){
    const key=row.slice();key[key.length-1]=fresh.state;return Object.freeze(key);
  }
  if(sameLive(fresh.state,row))return fresh.state;
  return structuredClone(row);
}
