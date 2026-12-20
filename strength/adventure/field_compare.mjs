// A small conditional field sample. A null outcome remains unresolved.
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';

const [site,parent,child,requests]=process.argv.slice(2);
const game={
  '1A':['ambush','openAmbush','playAmbush'],
  '1C':['museum','openMuseum','play','museum_watch_policy'],
  '1D':['raid_retreat','openGuardedRetreat','playGuardedRetreat'],
  '1E':['mountain','openMountain','playMountain'],
  '2A':['giants','openGiants','playGiants'],
  '2B':['machines','openMachines','playMachines'],
  '2E':['doomvault','openDoomvault','playApproach','doomvault_approach_policy'],
  '3A':['steading','openSteading','playSteading'],
  '3B':['plague-cavern-host','openCavern','runCavernReference','plague_cavern_policy'],
  '4E19':['reseal_policy',null,'runReseal']
}[site];

async function open(path){
  const load=name=>import(pathToFileURL(resolve(path,name+'.mjs')));
  const [f,entry,script,p=f]=game;
  const create=(await load(f))[entry], act=(await load(p))[script];
  const exhibit=site==='1C'?await load('museum_script'):null;
  const epoch=site==='3A'?(await load('steading_turns')).EPOCH:0;
  return q=>{
    const {stress,...params}=q;
    const instance=create?create(params):act(params);
    if(create){
      if(site==='1C'&&stress){
        const p=instance.player;
        exhibit.shelter(p);
        for(const id of p.ids.slice(0,2))assert.ok(exhibit.take(p,id,'walk',v=>v.to==='ore'));
        p.wait(7254);
      }else if(site==='2B'&&stress){
        const p=instance.player,[a,b,c]=p.ids;
        const walk=(id,to)=>p.start(id,{adapterId:'walk',to});
        for(const id of p.ids)walk(id,'warehouse');
        p.wait(3);p.start(b,{adapterId:'release-latch'});p.start(a,{adapterId:'search-drawer'});
        walk(c,'switch-bank');p.wait(6);p.start(c,{adapterId:'raise',bridge:2});
        p.wait(9);walk(a,'switch-bank');walk(b,'switch-bank');p.wait(12);
        walk(a,'landing');walk(b,'landing');p.wait(33);
      }else if(site==='1C'||site==='2E')act(instance.player);
      else if(site==='3A')act(instance,{until:epoch+360});
      else act(instance);
    }
    const x=instance.result?.()??instance.report();
    for (const errs of [x.assessment?.executionFaults,x.coverage?.executionFaults,
        x.coverage?.execution?.executionFaults,instance.session?.assessment?.().executionFaults]){
      if(errs)assert.deepEqual(errs,[]);
    }
    let goal;
    if(site==='1E')goal=[x.objectives.entrance.met,x.objectives.withdrawal.met];
    else if(site==='2A'){
      const a=x.objectives;
      goal=[a.fragment.preserved,a.civilians.allAliveAtSafety,a.party.allAtSafety,!!a.approachEvidence.received];
    }else if(site==='3A')goal=[x.state.done,x.state.alarm,!!x.state.mapReceipt];
    else if(site==='3B')goal=[x.cavern.extractedAt!==null,x.cavern.regionalSource];
    else{
      const s=x.score??x.goals??x.cardAssessment??x.objectives??x.assessment;
      assert.equal(s.ranking_eligible,false);
      goal=s.parts.map(p=>p.value);
    }
    const party=instance.party?.actors?.map(m=>[m.actor.hp,!!m.actor.dead,m.actor.slots]);
    const extra=site==='3B'?instance.records.filter(v=>v.kind==='stand-movement-paid').map(v=>[v.actorId,v.cost,v.seconds]):site==='1C'?x.events.filter(e=>e.adapterId==='watch-intercept').flatMap(e=>
      (e.information??[]).map(k=>[k.guard,k.target,k.mode])):null;
    return {goal,party:party??null,extra};
  };
}
const [a,b,rec]=await Promise.all([open(parent),open(child),
  import(pathToFileURL(resolve(child,'field_picker.mjs')))]);
for(const q of JSON.parse(requests)){
  try{
    const old=a(q);
    const {result,rolls}=rec.during(q.seed,site,()=>b(q));
    if(!rolls.length)assert.deepEqual(result,old);
    console.log(JSON.stringify({q,old,result,rolls}));
  }catch(e){throw Error(JSON.stringify(q)+' '+e.stack)}
}
