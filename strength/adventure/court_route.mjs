// A route along the uncovered perimeter avoids the raised tiers. We do not
// use the GM's cell letters, fixtures, occupancy or book locations for choices.
// Costs are in feet. Two pairs of positions share a 10-foot corner approach.
export const ring=['north','d1','d2','d3','d4','d5','d6','d7','south','d8','d9','d10','d11','d0'];
export const lengths=[20,10,10,15,15,15,10,20,15,10,15,15,35,15];
export const roomNumber=id=>Number(id.slice(1));
export function circuit(start,clockwise){
  const k=ring.indexOf(start);
  if(k<0)throw Error('not at an entrance');
  return Array.from({length:ring.length-1},(_,i)=>ring[(k+(clockwise?1:-1)*(i+1)+ring.length)%ring.length]);
}
export function travel(from,to){
  const a=ring.indexOf(from),b=ring.indexOf(to);
  if(a<0||b<0)throw Error('no perimeter');
  if(a===b)return [from];
  const candidates=[1,-1].map(step=>{
    const route=[from];let cost=0;
    for(let p=a;p!==b;){
      const next=(p+step+ring.length)%ring.length;
      cost+=lengths[step===1?p:next];
      route.push(ring[next]);p=next;
    }
    return {cost,route};
  });
  return candidates.sort((x,y)=>x.cost-y.cost)[0].route;
}
// The occupant of an already observed room does not reveal the contents of
// its neighbours. A lead can put a specific door first; it grants no result.
export function order(clockwise,lead){
  const ids=circuit('north',clockwise).filter(n=>n.startsWith('d'));
  return ids.includes(lead)?[lead,...ids.filter(n=>n!==lead)]:ids;
}
