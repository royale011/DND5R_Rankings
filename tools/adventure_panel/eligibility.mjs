import {pathToFileURL} from 'node:url';
const {bindKeyedGates}=await import(pathToFileURL(process.argv[2]));
import assert from 'node:assert/strict';
const check = {};
for (const omit of ['key','zone','rim','need-disruption','black-gate-nature','able','none']) {
  let t=0;
  const ticket={};
  const authority=bindKeyedGates({
    keys:[{id:'key',zones:[omit==='zone'?'elsewhere':'target']}],
    black:[{id:'gate',zone:'target',rims:['edge']}],white:[],places:{},
    refs:{dispel:'test'},clock:()=>t,
    world:{
      position:()=>({at:omit==='rim'?'away':'edge'}),
      onPerson:()=>omit!=='key',able:()=>omit!=='able',
      knows:(id,what)=>omit!==what,
      consumeDispel:proof=>proof===ticket,
      consumeArcana:(proof,task)=>proof===ticket&&task.dc===15?{total:15}:null
    }
  });
  const yes=authority.canDisrupt('actor','gate');
  assert.equal(yes,omit==='none');
  check[omit]=yes;
  if(yes){
    assert.throws(()=>authority.dispel('gate',{}));
    assert(!authority.advantage('gate'));
    authority.dispel('gate',ticket);
    t=60;
    assert(authority.advantage('gate'));
    t=61;
    assert(!authority.advantage('gate'));
    assert.throws(()=>authority.disrupt('actor','gate',{}));
    assert(authority.disrupt('actor','gate',ticket).passed);
  }
}
console.log(JSON.stringify({...check,advantageAt60:true,advantageAt61:false}));
