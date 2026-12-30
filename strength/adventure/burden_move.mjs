// All weights include both inventories; the patient's own body is added once.
// The caller owns actions, current custody, sight and the actual space on the map.
import assert from 'node:assert/strict';

export function transport({strength, speed, personal, equipment, body, hands, strict, sameSize=true}) {
  assert.ok(Number.isInteger(strength) && strength>0 && Number.isInteger(speed) && speed>=0);
  assert.ok([personal,equipment,body].every(x=>Number.isSafeInteger(x)&&x>=0) && body>0);
  assert.ok([0,1,2].includes(hands) && typeof strict==='boolean' && sameSize);
  const weight100=personal+equipment+body, normal100=1500*strength;
  const record={weight100, normal100, personal, equipment, body, hands, strict};
  // No inventory shedding, training or change of shape inferred here.
  if (!hands || personal>normal100) return {...record,method:'blocked',pace:0};
  const over=weight100>normal100;
  if (!over && hands===2) return {...record,method:'carry',pace:speed};
  if (over && strict) {
    if (weight100>2*normal100) return {...record,method:'blocked',pace:0};
    if (hands===2) return {...record,method:'drag',pace:Math.min(5,speed)};
    return {...record,method:'hold',pace:Math.min(5,speed)/2};
  }
  // Same-size unconscious target, free hand, failed Strength or Dexterity
  // save. Cost is doubled, including when movement is obtained via Dash.
  return {...record,method:'hold',pace:speed/2};
}

export function travel(stock, inventory, id) {
  const current=inventory.forActor(id).read(), bag=stock[id], spec=new Map(bag.inventory.map(x=>[x.id,x]));
  let hands=2, mass=0;
  for (const held of current.held) {
    const it=inventory.inspect(held.id);
    hands-=it.hands;
    assert.ok(it.held && it.holder===id);
  }
  for (const row of current.onPerson) {
    if(row.id===id+'-coins') {
      assert.ok(row.kind==='gold' && row.quantity<=bag.coins && row.valueCp===100);
      mass+=row.quantity*2;continue;
    }
    const it=spec.get(row.id);
    assert.ok(it && row.quantity===1 && it.hundredths>=0);
    mass+=it.hundredths;
  }
  assert.ok(hands>=0);
  return {mass,hands,shield:current.usingShield};
}

export function shopLoad(c, id, target) {
  const p=travel(c.stock,c.inventory,id);
  const t=travel(c.stock,c.inventory,target);
  const strength=c.stock[id].strength;
  const m=transport({strength,speed:c.member(id).actor.p.speed,personal:p.mass,
    equipment:t.mass,body:c.stock[target].body*100,hands:p.hands,strict:c.strict});
  return {...m,weight:m.weight100/100,capacity:m.normal100/100,grip:m.method==='hold',
    drag:m.method==='drag'||m.method==='hold'&&m.strict&&m.weight100>m.normal100};
}
