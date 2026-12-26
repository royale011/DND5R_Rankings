// Hold the caster and all visible inputs fixed. Only the referee has the
// opponent's spell level in the two blind conditions.
import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
const {runControlled}=await import(pathToFileURL(join(process.argv[2],'adventure/controlled.mjs')));
const plan=JSON.parse(process.argv[3]);

function inspect(level,subject,seed,dispelPolicy) {
  const opts={level,subject,mode:'independent',variant:'reference',arm:'primary',kit:false,seed,dispelPolicy};
  const run=runControlled({...opts,tasks:['control.3.1','control.3.2']});
  assert.equal(run.rankEligible,false);
  const pair=run.receipts.map(t=>t.outcomes[0]);
  assert.deepEqual(pair[0].entry,pair[1].entry);
  assert.deepEqual(pair[0].before,pair[1].before);
  const rows=pair.map((a,i)=>{
    const events=a.events, choice=events.find(e=>e.kind==='dispel-choice');
    assert.ok(choice);
    const spent=events.filter(e=>e.kind==='payment');
    const info=events.filter(e=>e.kind==='record-received');
    const resolution=events.find(e=>e.kind==='spell-effect');
    const disclosed=dispelPolicy==='record';
    assert.equal(info.length,Number(disclosed));
    if(disclosed)assert.ok(events.indexOf(info[0])<events.indexOf(choice));
    assert.equal(choice.view.reportedRank,disclosed?info[0].rank:null);
    assert.equal(spent.length,Number(choice.selected!==null));
    const checks=events.filter(e=>e.kind==='check'&&e.tag==='dispel');
    let threshold=null;
    if(spent.length){
      const paid=spent[0];
      assert.equal(paid.spell,'Dispel Magic');
      assert.equal(paid.id,subject);
      assert.equal(paid.rank,choice.selected);
      assert.ok(events.indexOf(choice)<events.indexOf(paid)&&events.indexOf(paid)<events.indexOf(resolution));
      assert.equal(a.observed,!resolution.active);
      if(disclosed)assert.equal(resolution.targetRank,info[0].rank);
      assert.equal(resolution.automatic,paid.rank>=resolution.targetRank);
      assert.equal(checks.length,Number(!resolution.automatic));
      if(checks.length){
        const c=checks[0];
        assert.equal(c.dc,10+resolution.targetRank);
        assert.equal(c.faces.length,1);
        assert.equal(c.guidance,0);
        assert.equal(c.ok,a.observed);
        // Enumerate d20 faces under just this test's verified check.
        threshold=Array.from({length:20},(_,i)=>i+1).filter(n=>Math.max(n,c.floor)+c.mod>=c.dc).length;
      }else threshold=20;
    }else assert.equal(a.observed,false);
    const old=a.entry.actors[subject].slots;
    assert.deepEqual(a.exit.actors[subject].slots,old.map((n,i)=>n-Number(i+1===choice.selected)));
    return {level,subject,seed,policy:dispelPolicy,task:run.receipts[i].key,offer:choice.view,
      paid:choice.selected,target:resolution?.targetRank??null,delivered:a.observed,
      successFaces:threshold,roll:checks[0]?.faces[0]??null};
  });
  if(dispelPolicy!=='record'){
    assert.deepEqual(rows[0].offer,rows[1].offer);
    assert.equal(rows[0].paid,rows[1].paid);
  }
  return rows;
}
for (const level of plan.levels)for(const subject of plan.actors)
  for(const policy of plan.policies)for(const seed of plan.seeds)
    for(const row of inspect(level,subject,seed,policy))console.log(JSON.stringify(row));
