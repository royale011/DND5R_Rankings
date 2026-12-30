// Keep the entire prior episode, including the joint team's injuries and payments.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const [parent,child,seeds]=process.argv.slice(2);
const load=dir=>import(pathToFileURL(join(dir,'adventure','controlled.mjs')));
const baseline=(await load(parent)).runControlled, revised=(await load(child)).runControlled;
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');

function replay(req,priorUse,hurry=false){
  const r=priorUse===null?baseline(req):revised({...req,priorUse,hurry});
  assert.equal(r.rankEligible,false);
  const i=r.receipts.findIndex(x=>x.key==='T3.control.6.1');
  assert(i>0);
  const {outcomes:[o]}=r.receipts[i];
  assert.equal(o.score,null);
  assert.equal(o.status,'incomplete');
  const events=o.events;
  const paid=events.filter(e=>e.kind==='witness-intervention');
  const receipt=events.filter(e=>e.kind==='witness-received'&&e.id==='registrar');
  const payments=events.filter(e=>e.kind==='payment'&&e.route==='intervention');
  const dashes=events.filter(e=>e.kind==='action'&&e.id==='Cleric'&&e.name==='Dash');
  if(!hurry)assert.equal(dashes.length,0);
  const before=r.receipts.slice(0,i).flatMap(x=>x.outcomes.map(a=>[x.key,a.entry,a.events,a.exit]));
  if(priorUse===null){
    assert.equal(o.attempt,'unimplemented');
    const gaps=events.filter(e=>e.kind==='witness-unbound-access').flatMap(e=>e.paths);
    assert.equal(gaps.length,2); // Both the spell grant and the feature refer to this one use.
    const [grant,feature]=gaps;
    assert(gaps.every(g=>g.id==='Cleric'&&g.spell==='Speak with Dead'));
    assert.equal(grant.source.name,'Divine Intervention');
    assert.equal(grant.source.path+'#'+grant.source.pointer,feature.source);
    assert.equal(o.observed,null);
  } else if(priorUse){
    assert.equal(o.attempt,'no-route');
    assert.equal(o.observed,null);
  } else if(o.attempt==='no-opportunity'){
    assert.equal(o.observed,null);
    assert.equal(payments.length+paid.length+receipt.length,0);
    assert.equal(req.mode,'joint');
    assert.equal(events.filter(e=>e.kind==='move'&&e.id==='Cleric').length,4);
  } else {
    assert.equal(o.attempt,'performed');
    assert.equal(paid.length,1);
    assert.equal(payments.length,1);
    assert.equal(payments[0].spell,'Speak with Dead');
    assert.equal(payments[0].id,'Cleric');
    assert.equal(payments[0].rank,3);
    assert.equal(o.observed,receipt.length===1);
    assert.equal(events.filter(e=>e.kind==='witness-animation').length,1);
    assert(dashes.every(e=>e.at<payments[0].at));
    const answer=events.find(e=>e.kind==='witness-answer'&&e.question==='routing glyph');
    assert.equal(answer.to,'Cleric');
    assert.equal(answer.status,req.variant==='reference'?'answered':'withheld');
    assert.equal(receipt.length,Number(answer.status==='answered'));
  }
  if(priorUse!==false)assert.equal(paid.length+payments.length+receipt.length,0);
  return {prefix:digest([before,o.entry]),attempt:o.attempt,paid:paid.length,dashes:dashes.length,
    delivered:o.observed,trace:digest(events)};
}

const rows=[];
for(const mode of ['joint','independent'])for(const kit of mode==='joint'?[false]:[true,false])
  for(const variant of ['reference','structural'])for(const seed of JSON.parse(seeds)){
    const req={mode,subject:mode==='joint'?'Wizard':'Cleric',kit,level:11,seed,variant};
    const unrecorded=replay(req,null), unused=replay(req,false), spent=replay(req,true);
    const unusedDash=replay(req,false,true);
    assert.equal(unrecorded.prefix,unused.prefix);
    assert.equal(unrecorded.prefix,spent.prefix);
    assert.equal(unrecorded.prefix,unusedDash.prefix);
    if(req.mode==='independent')assert.deepEqual(unusedDash,unused);
    rows.push({...req,unrecorded,unused,spent,unusedDash});
  }
console.log(JSON.stringify(rows));
