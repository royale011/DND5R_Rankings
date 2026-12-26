// Only role observations and current declarations cross into these decisions.
// No coordinates of unseen actors, job/branch/tier, hidden events or RNG.
export const feet = (a,b) => Math.max(Math.abs(a.x-b.x), Math.abs(a.y-b.y));
export function pathToward(from, to, budget, stopWithin = 0) {
  const path=[];
  let p=from;
  while (budget>=5 && feet(p,to)>stopWithin) {
    p={x:p.x+5*Math.sign(to.x-p.x),y:p.y+5*Math.sign(to.y-p.y)};
    path.push(p);
    budget-=5;
  }
  return path;
}

function triage(a,b) {
  return Number(b.down)-Number(a.down) || b.missing-a.missing || a.feet-b.feet || a.id.localeCompare(b.id);
}
const eligible=(p,wakeOnly)=>p.missing>0 && (!wakeOnly || p.down);

export function approach({people,origin,movement,wakeOnly}) {
  const target=people.filter(p=>p.feet>0 && eligible(p,wakeOnly)).sort(triage)[0];
  if(!target)return [];
  const path=pathToward(origin,target.place,movement,5);
  while(path.length && people.some(p=>feet(p.place,path.at(-1))===0))path.pop();
  return path;
}

export function chooseCare({people,attempts,ability}, {spellOnly=false,wakeOnly=false,priority='potion'}={}) {
  const ordered=people.filter(p=>eligible(p,wakeOnly)).sort(triage);
  for(const p of ordered){
    const options=attempts.filter(a=>a.target===p.id);
    const vial=!spellOnly&&options.find(a=>a.kind==='administer');
    if(vial&&priority==='potion')return vial;
    // Triage heuristic, not a rolled result. Cap the mean at the visible
    // deficit, and preserve higher slots if the smaller one is sufficient.
    const touch=a=>Number(a.spell==='Cure Wounds');
    const expected=a=>Math.min(p.missing,Math.max(0,a.rank*(touch(a)?9:5)+ability));
    const guaranteed=a=>a.rank*2+ability>0;
    const benefit=a=>wakeOnly?Number(guaranteed(a)):expected(a);
    const spell=options.filter(a=>a.kind==='cast').sort((a,b)=>benefit(b)-benefit(a) ||
      a.rank-b.rank || touch(b)-touch(a))[0];
    if(spell)return spell;
    if(vial)return vial;
  }
  return null;
}

export function choosePatientMove({origin,destination,walk,dash,prone}) {
  if(!destination)return null;
  const need=feet(destination,origin);
  const spendDash=need>walk && dash>walk;
  const path=pathToward(origin,destination,spendDash?dash:walk);
  return (path.length || prone)?{path,dash:spendDash,stand:prone}:null;
}
