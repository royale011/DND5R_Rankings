
// All result fields and every event in its original order. Only the two
// redundant full-roster copies in the native audit are projected away.
const records=t.session.audit(), stamp=createHash('sha256');
const normalize=obj=>JSON.stringify(obj).replaceAll(folder.split(/[\\/]/).at(-1),'<edition>');
let boundaryCount=0, encounterEvents=0;
for(const row of records){
  let compared=row;
  if(row.type==='native-step'||row.nativeStep){
    const {before,after,...rest}=row;
    compared=rest;
    if(row.type==='native-step')++boundaryCount;
    ++encounterEvents;
  }
  const text=normalize(compared);
  stamp.update(String(text.length)+':'+text);
}
assert.ok(boundaryCount>0 && encounterEvents>boundaryCount);
console.log(JSON.stringify({count:records.length,encounterEvents,boundaryCount,
  events:stamp.digest('hex'),outcome:createHash('sha256').update(normalize(x)).digest('hex')}));
