// Rebuild the two existing template companions. Only ability checks change.
// Keep the five explicit training choices; do not inherit a replacement's floor,
// bonuses, or proficiency. Tools is the legacy Dexterity-based lockwork column.
const ABILITIES=Object.freeze({Athletics:0,Stealth:1,Tools:1,Investigation:3,Arcana:3,
  Perception:4,Survival:4,Insight:4,Persuasion:5,Deception:5,Intimidation:5,Nature:3,Medicine:4});
const JOBS=Object.freeze({
  Guard:{stats:[3,2,3,0,1,0],trained:['Athletics']},
  Guide:{stats:[1,3,2,1,2,0],trained:['Tools','Perception','Survival','Stealth']},
});

export function companionSkills(p) {
  if(!Object.hasOwn(JOBS,p?.cls))throw Error('companion role required');
  const job=JOBS[p.cls], keys=Object.keys(ABILITIES);
  if(!Number.isSafeInteger(p.level)||p.level<1||p.level>20||
     p.pb!==2+Math.floor((p.level-1)/4)||!Array.isArray(p.stat)||p.stat.length!==6||
     job.stats.some((n,j)=>n!==p.stat[j])||!Array.isArray(p.skills)||p.skills.length!==keys.length||
     keys.some(k=>!Number.isSafeInteger(p.mod?.[k]))||p.skillTraits?.length){
    throw Error('review companion template or skill set');
  }
  const trained=new Set(job.trained);
  const skills=keys.map(k=>p.stat[ABILITIES[k]]+(trained.has(k)?p.pb:0));
  const mod=Object.fromEntries(keys.map((k,i)=>[k, skills[i]]));
  const floor=Object.fromEntries(keys.map(k=>[k,1]));
  return {...p,skills,trained,mod,floor,adv:{}};
}
