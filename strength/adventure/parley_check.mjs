// The policy is already in the frozen edition. Variation, comparison and
// inspection of objective witnesses below are confined to the referee.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const plan=JSON.parse(readFileSync(0,'utf8'));
const load=n=>import(pathToFileURL(process.argv[2]+'/adventure/'+n+'.mjs'));
const {openParley,times}=await load('parley');
const {runParleyPlan}=await load('parley_policy');
for(const {visitor,...settings} of plan.cases){
  const h=openParley(settings);
  const actions=runParleyPlan(h,times,{visitor});
  const {objectives,positions}=h.report();
  if(objectives.status!=='verified'||objectives.executionFaults.length)
    throw Error('incomplete 4B episode');
  const parts=Object.fromEntries(objectives.parts.map(p=>[p.id,p.value]));
  const release=h.audit().filter(e=>e.type==='completion'&&e.effects.some(
    r=>r.subject==='hostage'&&r.field==='custody'&&r.value==='released'));
  if(release.length>1)throw Error('duplicate release');
  const partyAtSafety=['Iri','Fen'].every(id=>positions[id]==='refuge');
  console.log(JSON.stringify({settings,visitor,actions,parts,partyAtSafety,
    releasedBy:release[0]?.actorId??null,at:release[0]?.at??null,deadline:times['hostage-window'],
    firstMeeting:times.dawn,secondMeeting:times.second,events:objectives.parts.map(p=>p.witness)}));
}
