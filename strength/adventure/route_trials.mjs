// Referee only. The existing policies receive their usual observations.
// No scores are substituted for an unavailable or interrupted simulation.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve,basename} from 'node:path';
import {pathToFileURL} from 'node:url';

const sha=b=>createHash('sha256').update(b).digest('hex');
const [folder,study,partition,first,count]=process.argv.slice(2);
const manifest=readFileSync(resolve(folder,'manifest.json'));
const address=sha(manifest);
if(address!==basename(folder))throw Error('changed trial edition');
const files=JSON.parse(manifest);
function load(name){
  const entry='adventure/'+name+'.mjs',path=resolve(folder,entry);
  if(sha(readFileSync(path))!==files[entry])throw Error('changed trial module');
  return import(pathToFileURL(path));
}

async function setup(){
  if(study==='1E'){
    const {openMountain,playMountain}=await load('mountain');
    return settings=>{
      const t=openMountain({...settings,pace:'fast'});
      const r=playMountain(t,{until:110}),obj=r.objectives;
      return {time:r.at,faults:r.coverage.executionFaults,gaps:r.coverage.material.map(g=>g.reason),
        observed:{entry:obj.entrance.met,returned:obj.withdrawal.met},
        witnesses:{returnedAt:obj.withdrawal.last,where:r.actors.map(a=>[a.id,a.at,a.hp]),
          heals:t.referee.registry.history.filter(e=>e.action==='hp-restored').length}};
    };
  }
  if(study==='3A'){
    const {openSteading,playSteading}=await load('steading');
    return settings=>{
      const r=playSteading(openSteading(settings)),[a,b]=r.objectives.forces;
      const halted=f=>!!f.halted&&!f.passed.length;
      const gaps=r.coverage.material.map(g=>g.reason);
      if(!r.coverage.localResolved&&!gaps.length)gaps.push('unresolved local interception');
      return {time:r.at,faults:r.coverage.executionFaults,gaps,
        observed:{first:halted(a),second:halted(b),mapDelivered:!!r.objectives.locator},
        witnesses:{passed:[a.passed.length,b.passed.length],receipt:r.objectives.locator?.at??null}};
    };
  }
  if(study==='4B'){
    const {openParley,times}=await load('parley');
    const {nextParleyAction}=await load('parley_policy');
    return settings=>{
      const h=openParley(settings),calendar=new Set(Object.values(times)),choices=[];
      while(h.now()<times.end){
        for(const id of ['Wizard','Bard','Rogue','Sorcerer']){
          const seat=h.seat(id),choice=nextParleyAction(seat.view());
          if(!choice)continue;
          choices.push([h.now(),id,choice]);
          if(choice.prepare)seat.prepare(choice.prepare);
          else calendar.add(seat.start(seat.quote(choice)).due);
        }
        h.advance(Math.min(...[...calendar].filter(t=>t>h.now())));
      }
      const {objectives:o}=h.report();
      return {time:h.now(),faults:o.executionFaults,gaps:o.status==='verified'?[]:[o.status],
        observed:Object.fromEntries(o.parts.map(p=>[p.id,p.value])),
        witnesses:{decisions:sha(JSON.stringify(choices)),events:o.parts.map(p=>p.witness)}};
    };
  }
  throw Error('unreviewed study');
}

const worlds={
  '1E':{development:[{variant:'card',returnFixture:'expedition'}],
        confirmation:[{variant:'early',returnFixture:'expedition'},{variant:'early',returnFixture:'heavy'}]},
  '3A':{development:[{variant:'default',arrowCount:20}],
        confirmation:[{variant:'split',arrowCount:20},{variant:'asymmetric',arrowCount:7}]},
  '4B':{development:[{office:'delegate',release:'honor',border:'clear'}],
        confirmation:[{office:'limited',release:'renege',border:'clear'},
                      {office:'principal',release:'honor',border:'incursion'},
                      {office:'revoked',release:'honor',border:'outside',tradeTruce:'withdraw'}]}
};
const run=await setup();
if(!['development','confirmation'].includes(partition)||!Number.isSafeInteger(+first)||+first<0||
   !Number.isSafeInteger(+count)||+count<1||+first+(+count)>2**32)throw Error('invalid partition or seed interval');
for(const world of worlds[study][partition]){
  for(let seed=+first;seed<+first+(+count);seed++){
    const receipt=run({...world,seed});
    if(receipt.faults.length)throw Error(JSON.stringify(receipt.faults));
    if(receipt.gaps.length)receipt.observed=null;
    else if(Object.values(receipt.observed).some(x=>typeof x!=='boolean'))throw Error('missing adjudication');
    process.stdout.write(JSON.stringify({study,partition,address,world,seed,...receipt})+'\n');
  }
}
