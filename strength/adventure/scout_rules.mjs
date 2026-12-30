// PaBTSO pp. 20-21. These rules describe *decisions*, not checks for the Hide action.
// The route aligns the leftmost point of the guard post with the existing H1 board.
import assert from 'node:assert/strict';
export const crossing=[10,12],corner=[11,13],behind=[[9,12],[9,13],[8,13]];
export function leader(members){
  assert.ok(members.length>=3&&members.length<=4&&members.every(m=>m.hp>0&&Number.isInteger(m.stealth)));
  return members.reduce((a,b)=>a.stealth>b.stealth||a.stealth===b.stealth&&
    (a.hp*b.max>b.hp*a.max||a.hp*b.max===b.hp*a.max&&a.ac>=b.ac)?a:b);
}
export function chance(guards,guide,phase,roll){
  // Distinct movement through the water on the way back. No reroll of an
  // unknown check. The enemy knows nothing about the support or the plan.
  assert.ok(['out','back'].includes(phase)&&guards.length);
  const move=j=>phase==='out'?roll(20,'move',guide.id,j):roll(20,'return-move',guide.id,j);
  const faces=[move(0),...(guide.mail?[move(1)]:[])];
  const total=Math.min(...faces)+guide.stealth;
  const watch=guards.map(g=>{
    const raw=roll(20,phase==='out'?'notice':'return-notice',g.id);
    return {id:g.id,raw,mod:g.mod,alert:raw+g.mod>=total};
  });
  return {phase,faces,total,watch,seen:watch.some(g=>g.alert)};
}
export function decide({members,report,help,light,escape,immediate}){
  assert.ok(members.length&&report.length&&[help,light,escape,immediate].every(t=>typeof t==='boolean'));
  // A finite, prearranged signal. No hidden HP, AC, DC, impending roll, or
  // next-room roster. The scout counts only the visible opposition.
  const strong=members.filter(m=>2*m.hp>m.max).length;
  const shooters=members.filter(m=>m.ranged).length;
  const unready=!light||!help||strong<report.length||shooters<Math.min(2,report.length);
  const wait=members.length<=report.length&&members.length===3;
  if(immediate||!escape)return 'commit';
  return unready||wait?'signal-back':'commit';
}
