const allowHelp=process.argv[7]==='support';
const results=[];
for(const {q,slot,die,face,mode} of JSON.parse(get(process.argv[2]))){
  delta.begin(mode,q.seed,12,die);delta.arm(face);
  const spokesperson=mode==='team'||mode==='orders'?'rogue':'warlock';
  const [record,proof,owner,hit]=execute({term:'bargain',spokesperson,feet:60,seed:q.seed});
  const journal=delta.close();
  assert.equal(journal.tests[0][3][mode],spokesperson);
  assert.equal(record.price.faces[1]??0,face);
  assert.equal(journal.remaining,(mode==='team'||mode==='fixed'?12:0)-Number(record.price.die&&record.price.success||false));
  results.push([slot,face,die,{q,record,proof,journal},owner,hit]);
}
send(process.argv[8],results);
