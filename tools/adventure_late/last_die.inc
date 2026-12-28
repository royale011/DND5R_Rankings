// Controlled 4C question. The first d20 is owned by the live seed. Only
// the optional help die and the conditional talent die are varied here.
// After the controller has decided to bargain, the unmodified authority
// consumes its own action, price, resource, roster, time and custody.
const allowHelp=process.argv[7]==='support', allowFaces=process.env.CROSS_FACES==='yes';
const choices=new Map(), exact=new Map(), ordered=[];
let count=0;
function live(q,face,die){
  delta.begin('team',q.seed,12,die);
  delta.arm(face);
  const [record,proof,owner,hit,evidence]=execute({term:'bargain',spokesperson:'rogue',feet:60,seed:q.seed});
  const journal=delta.close();
  assert.equal(journal.tests[0][3].team,'rogue');
  assert.equal(record.price.faces[1]??0,face);
  assert.equal(journal.remaining,12-Number(record.price.die&&record.price.success||false));
  assert.equal(!!record.price.die,!!journal.paid.length);
  assert.equal(journal.paid.length,journal.tests.length-1);
  count++;
  return {q,record,proof,owner,hit,journal,evidence};
}
function quote(basis,face,die){
  const prior=basis.record.price;
  const faces=allowHelp?[prior.faces[0],face]:[prior.faces[0]];
  const raw=Math.max(prior.minimum,...faces)+prior.modifier-2*prior.exhaustion;
  const paid=raw<prior.dc ? die : 0;
  const total=raw+paid;
  const price={...prior,faces,total,success:total>=prior.dc};
  if(paid)price.die=paid;
  else delete price.die;
  return {raw,paid,price};
}
function category(p){return p.die?(p.success?'spend':'return'):'none'}
function recover(src,quote){
  const {raw,paid,price}=quote;
  const {record,journal,proof,evidence}=src;
  const restored=structuredClone(journal);
  assert.equal(category(record.price),category(price));
  if(paid){
    const [what,at,seen]=restored.tests[1];
    assert.equal(what,'failed-check');assert.equal(seen.who,'rogue');
    assert.equal(restored.paid[0].kind,'knack');
    assert.equal(restored.paid[0].cost,Number(price.success));
    seen.sum=raw;restored.paid[0].die=paid;
  }
  if(!paid)assert.equal(restored.tests.length,1);
  const branch=evidence.log.map(e=>{
    if(e.adapterId!=='bargain'||!e.information?.length)return e;
    return {...e,information:e.information.map(r=>r.skill==='Charisma (Persuasion)'?price:r)};
  });
  const value=createHash('sha256').update(rows(branch)).update(evidence.tail).digest('hex');
  return {...src,record:{...record,price},proof:[proof[0],value],journal:restored};
}
for(const {q,slot,die,face,mode} of JSON.parse(get(process.argv[2]))){
  assert.equal(mode,'team');
  assert.ok(Number.isInteger(die)&&die>=1&&die<=12);
  assert.ok(Number.isInteger(face)&&(allowHelp?face>=1&&face<=20:face===0));
  const key=JSON.stringify([q,slot,mode,allowHelp,allowFaces?null:face]);
  // A successful d20 never read the optional d12. Within the same offer,
  // same two d20 faces and same authorization, no statement or fee depends
  // on its unused face. Preserve all original labels on the sealed output.
  const leaf=JSON.stringify([q,slot,mode,allowHelp,face]);
  if(process.env.SHARE_UNUSED==='yes'&&exact.has(leaf)){
    ordered.push([slot,face,die,exact.get(leaf),'unused']);
    continue;
  }
  let same=choices.get(key);
  if(!same){same=new Map();choices.set(key,same);}
  const basis=same.values().next().value;
  let entry,role='live';
  if(basis){
    const q2=quote(basis,face,die);
    const prior=same.get(category(q2.price));
    if(prior){
      // Use the shape issued by this actual payment category. When the
      // first scene was a natural success its price has no die field.
      // Appending one later changes the original event serialization.
      const actual=quote(prior,face,die);
      assert.deepEqual(actual.price,q2.price);
      assert.deepEqual(Object.keys(actual.price),Object.keys(prior.record.price));
      entry=recover(prior,actual);
      role=category(q2.price);
    }
  }
  if(!entry){
    entry=live(q,face,die);
    const calc=quote(entry,face,die);
    assert.deepEqual(calc.price,entry.record.price);
    same.set(category(calc.price),entry);
  }
  const {record,proof,journal}=entry;
  const data={q,record,proof,journal};
  if(process.env.SHARE_UNUSED==='yes'&&!record.price.die){
    assert.equal(journal.paid.length,0);
    assert.equal(journal.tests.length,1);
    assert.ok(record.price.success);
    exact.set(leaf,data);
  }
  ordered.push([slot,face,die,data,role]);
}
send(process.argv[8],ordered);
console.log('runs '+count);
