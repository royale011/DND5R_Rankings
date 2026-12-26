// One declared choice at the instant an existing, legal attack is considered.
// No forecasts from the simulator, scores, seeds, or private monster data.
import assert from 'node:assert/strict';

export const plans = ['bare','spend','last','two','protect','press','shelter','screen'];
export function choose(plan, {first, higher, cantrip, bloodied, adjacent, wounded, fallen, isCarrier}) {
  assert.ok(plans.includes(plan));
  assert.ok([first,higher,adjacent,wounded,fallen].every(n=>Number.isSafeInteger(n)&&n>=0));
  assert.ok(first+higher>0 && wounded+fallen<=adjacent);
  assert.ok([cantrip,bloodied,isCarrier].every(b=>typeof b==='boolean'));
  const keep=plan==='bare'||plan==='spend'?0:plan==='last'?1:2;
  // Reserve the least expensive remaining slots. Once the first rank is
  // exhausted, avoid paying a higher rank if a legal free shot exists.
  if(!keep||first>keep)return 'ordinary';
  const defend=plan==='shelter'||plan==='screen';
  if(!cantrip&&!defend)return 'no-fallback';
  if(plan==='protect'||plan==='press'||plan==='screen'){
    if(isCarrier)return 'custody';
    const risk=wounded+fallen>0;
    if(risk&&bloodied)return 'rescue';
    if(plan==='press'&&risk)return 'pressure';
  }
  return cantrip?'conserve':'dodge';
}

export function response(plan,slots,cantrip,target,contacts,isCarrier=false){
  const facts={
    first:slots[0],higher:slots.slice(1).reduce((s,n)=>s+n,0),cantrip,
    bloodied:target.bloodied,adjacent:contacts.length,
    wounded:contacts.filter(p=>p.bloodied&&!p.down).length,
    fallen:contacts.filter(p=>p.down).length,isCarrier,
  };
  const reason=choose(plan,facts);
  return {...facts,reason,spell:reason==='conserve'?'Ray of Frost':reason==='dodge'?'Dodge':'Magic Missile'};
}
