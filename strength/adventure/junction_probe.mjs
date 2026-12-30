import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {begin,receipt} from './well_dice.mjs';
import {gzipSync} from 'node:zlib';
import {openAmbush,playAmbush} from './ambush.mjs';
import {during} from './field_picker.mjs';
import {policies} from './junction.mjs';
const [folder,mode,requests]=process.argv.slice(2);
function run(q){
  const {seed,level}=q;begin(seed,mode);
  const t=openAmbush({seed,level,policy:'parley',deal:q,returnMode:'adaptive'});
  const end=playAmbush(t,{finish:false,returnGuide:true});
  assert.deepEqual(end.coverage.executionFaults,[]);
  const c=t.referee.registry.custody.observed;
  const a=end.trip.pre,b=end.trip.rested;
  const won=c.clear!==null;
  assert.equal(!!a&&!!b,won);
  const rules=won?policies(a,b):[];
  return {q,won,pre:a,rested:b,rules,coverage:end.coverage.rankEligible,
    clock:end.at,location:c.location??null,escort:c.escort??null,tracks:c.tracks??null,
    dice:receipt(),history:t.party.rests.history().filter(v=>v.type==='recovery-applied').map(v=>[v.actorId,v.at,v.event.kind])};
}
for(const q of JSON.parse(requests)){
  try{
    const {result}=during(q.seed,'1A',()=>run(q));
    console.log(JSON.stringify(gzipSync(JSON.stringify(result)).toString('base64')));
  }catch(err){throw Error(JSON.stringify(q)+' '+err.stack);}
}
