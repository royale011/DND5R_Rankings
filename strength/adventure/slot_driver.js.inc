// One immutable case, one fresh native party per actual continuation.
// Reuse a finished history only when the entire input path prescribes
// exactly the same actions; no hit, reward or final state is inspected.
const {plans,choose}=await load('adventure/slot_policy');
function equivalent(candidate,acted,costs,q){
  if(q.day==='1B'&&q.key==='reference')return true;
  if((candidate==='bare')!==(acted==='bare'))return false;
  return costs.choices.every(record=>{
    const action=choose(candidate,record);
    return (action==='conserve'?'Ray of Frost':action==='dodge'?'Dodge':'Magic Missile')===record.spell;
  });
}

async function issue(q){
  const rows={},reuse={};
  for(const plan of day==='2A'?plans:plans.slice(0,6)){
    const donor=Object.keys(rows).find(s=>equivalent(plan,s,rows[s].budget,q));
    if(donor){reuse[plan]=donor;continue;}
    process.env.ADVENTURE_RESERVE=plan;
    rows[plan]=day==='1B'?await runCave(q):await town(q);
  }
  return {input:q,rows,reuse,edition:folder.split('/').at(-1),rankEligible:false};
}
for (const { where, ...input } of JSON.parse(raw)){
  const result=await issue(input);
  writeFileSync(where,gzipSync(JSON.stringify(result),{level:2}),{flag:'wx'});
}
