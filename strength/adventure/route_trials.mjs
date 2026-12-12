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
    if(partition==='crossed'){
      const {openSteadingGuide}=await load('steading_guide');
      const {EPOCH}=await load('steading_turns');
      return settings=>{
        const t=openSteadingGuide(settings), p=t.player;
        p.prepare();p.enter();
        let ordered=false;
        const deadline=EPOCH+10800, depart=EPOCH+6600;
        while(p.active()&&p.now()<deadline){
          p.wait(Math.min(deadline,p.now()+6));
          // The same public fallback time in every world. No knowledge of
          // the second force's actual route or the referee's interception log.
          if(p.active()&&!ordered&&(p.now()>=depart||
              p.view('wizard').observation.visible.local.knowledge.haltedForces.length===2)){
            p.order('wizard',{goal:'explore'});ordered=true;
          }
        }
        const r=t.result(),[a,b]=r.objectives.forces,receipt=r.objectives.locator;
        const gaps=r.coverage.material.map(g=>g.reason);
        if(![a,b].every(f=>f.halted||f.passed.length))gaps.push('interception still open');
        if(!receipt&&r.at<deadline&&r.state.stopReason!=='party-dead')gaps.push('no terminal locator observation');
        return {time:r.at,faults:r.coverage.executionFaults,gaps,
          observed:{first:a.halted,second:b.halted,mapDelivered:receipt?.reliable===true},
          witnesses:{passed:[a.passed.length,b.passed.length],receipt:receipt?.at??null,stop:r.state.stopReason}};
      };
    }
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
    const {runParleyPlan}=await load('parley_policy');
    return ({visitor=null,...settings})=>{
      const h=openParley(settings), choices=runParleyPlan(h,times,{visitor});
      const {objectives:o,notes}=h.report();
      return {time:h.now(),faults:o.executionFaults,gaps:o.status==='verified'?[]:[o.status],
        observed:Object.fromEntries(o.parts.map(p=>[p.id,p.value])),
        witnesses:{decisions:sha(JSON.stringify(choices)),events:o.parts.map(p=>p.witness),
          preparedAt:notes.find(n=>n.kind==='prepared')?.at??null,
          lock:notes.filter(n=>n.kind==='lock').map(({id,method,at})=>({id,method,at})),
          payments:h.audit().filter(e=>e.type==='payment'&&e.accepted).map(e=>e.payment.cost.spell).filter(Boolean)}};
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
if(!['development','confirmation','crossed'].includes(partition)||!Number.isSafeInteger(+first)||+first<0||
   !Number.isSafeInteger(+count)||+count<1||+first+(+count)>2**32)throw Error('invalid partition or seed interval');
const selected=partition==='crossed'?JSON.parse(process.argv[7]):worlds[study][partition];
for(const world of selected){
  for(let seed=+first;seed<+first+(+count);seed++){
    const receipt=run({...world,seed});
    if(receipt.faults.length)throw Error(JSON.stringify(receipt.faults));
    if(receipt.gaps.length)receipt.observed=null;
    else if(Object.values(receipt.observed).some(x=>typeof x!=='boolean'))throw Error('missing adjudication');
    process.stdout.write(JSON.stringify({study,partition,address,world,seed,...receipt})+'\n');
  }
}
