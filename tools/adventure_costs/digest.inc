const normalize=obj=>JSON.stringify(obj).replaceAll(editionTag,'<edition>');
let boundaryCount=0, encounterEvents=0,first=0;
if(prefixHash&&prefixHash.rows.every((v,i)=>records[i]===v)){
   first=prefixHash.rows.length;
   stamp=prefixHash.value.copy();
   boundaryCount=prefixHash.steps;
   encounterEvents=prefixHash.n;
}
function add(row){
  let compared=row;
  if(row.type==='native-step'||row.nativeStep){
    if(Object.hasOwn(row,'before')||Object.hasOwn(row,'after')){
      const {before,after,...rest}=row;
      compared=rest;
    }
    if(row.type==='native-step')++boundaryCount;
    ++encounterEvents;
  }
  const body=normalize(compared);
  stamp.update(String(body.length)+':'+body);
}
for(let i=first;i<records.length;i++){
   add(records[i]);
   // This reference-only cache exists for the scope of one paired request.
   // The authority admits normalized, frozen events before both paths.
   if(!prefixHash&&fork&&i+1===events){
     const rows=records.slice(0,events);
     if(rows.every(v=>Object.isFrozen(v)))
       prefixHash={value:stamp.copy(),rows,steps:boundaryCount,n:encounterEvents};
   }
}
