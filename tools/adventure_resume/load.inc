
export function hydrate(fields){
  assert.equal(fields.length,bindings.length);
  for(let i=0;i<bindings.length;i++){
    assert.equal(bindings[i].name,fields[i][0]);
    assert.equal(bindings[i].read().length,fields[i][1].length);
    bindings[i].apply(fields[i][1]);
  }
}
