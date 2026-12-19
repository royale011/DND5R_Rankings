import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const {runControlled}=await import(pathToFileURL(join(process.argv[2],'adventure/controlled.mjs')));
const events=(o,k)=>o.events.filter(e=>e.kind===k);
function expedition(subject,keys,opts={}) {
  const r=runControlled({subject,mode:'joint',level:1,seed:2,kit:true,...opts,tasks:keys.split(' ').map(k=>'control.'+k)});
  assert.equal(r.rankEligible,false);
  return r.receipts.map((receipt,i)=>{
    const o=receipt.outcomes[0];assert.equal(o.status,'incomplete');assert.ok(o.gap);assert.equal(o.score,null);
    if(i&&r.mode==='joint')assert.deepEqual(o.entry,r.receipts[i-1].outcomes[0].exit);
    return o;
  });
}
// Same hidden event and same investigator intent, but the dog at the other
// quay did not see it. No transfer to the registrar in the latter case.
const [saw,cloth,seal]=expedition('Rogue','6.1 9.3 10.3');
const [missed,clasp,refused]=expedition('Rogue','6.1 9.3 10.3',{variant:'structural'});
assert.equal(saw.observed,true);assert.equal(missed.observed,false);
assert.deepEqual(events(saw,'civil-intent'),events(missed,'civil-intent'));
assert.equal(events(saw,'item-cast')[0].remaining,2);
assert.equal(events(saw,'fact-received').at(-1).who,'registrar');
assert.equal(cloth.observed,true);assert.equal(clasp.observed,false);
assert.deepEqual(events(clasp,'repair-inspection').map(x=>[x.tear,x.brokenClasp]),[[false,true]]);
assert.equal(seal.observed,true);assert.equal(refused.observed,false);
assert.equal(events(refused,'lock-state')[0].bolts,0);assert.equal(events(refused,'handoff').length,0);
console.log('动物目击、织补、许可与交接 ✓');

const [page,noisy,scribe]=expedition('Wizard','6.2 8.2 9.2');
const [cipher,quiet,late]=expedition('Wizard','6.2 8.2 9.2',{variant:'structural',arm:'alternate'});
assert.equal(page.observed,true);assert.equal(events(page,'page-reading')[0].seconds,60);
assert.equal(cipher.observed,false);assert.equal(events(cipher,'page-reading')[0].seconds,60);
assert.equal(noisy.observed,true);assert.equal(events(noisy,'sound')[0].heard,true);
assert.equal(quiet.observed,false);assert.equal(events(quiet,'item-cast').length,0);
assert.equal(scribe.observed,true);assert.equal(events(scribe,'scribe-cost')[0].gp,25);
assert.equal(events(scribe,'bench-work')[0].worked,28800);
assert.equal(events(scribe,'handoff')[0].to,'registrar');assert.equal(scribe.exit.actors.Wizard.civil.some(x=>x.kind==='gold'),false);
assert.equal(late.observed,false);assert.ok(events(late,'bench-work')[0].worked<28800);assert.equal(events(late,'handoff').length,0);
console.log('字面译读、声音、八小时委托 ✓');

const [testimony,oral]=expedition('Warlock','7.2 7.3',{level:7});
const [noKnowledge,noConsent]=expedition('Warlock','7.2 7.3',{level:7,variant:'structural'});
assert.equal(testimony.observed,true);assert.equal(noKnowledge.observed,false);
assert.equal(events(noKnowledge,'decision')[0].agrees,true);assert.equal(events(noKnowledge,'witness-walk').at(-1).to,55);
assert.equal(oral.observed,true);assert.equal(noConsent.observed,false);
assert.deepEqual(events(oral,'fact-received').filter(x=>x.via==='telepathy').map(x=>x.who),['envoy','Warlock']);
const [suggest]=expedition('Warlock','7.2',{level:7,arm:'alternate',seed:7});
assert.equal(events(suggest,'decision')[0].agrees,false);assert.equal(events(suggest,'payment')[0].spell,'Suggestion');
assert.equal(suggest.observed,events(suggest,'witness-save')[0].charmed);
const [form]=expedition('Wizard','7.3',{arm:'alternate'});assert.equal(form.observed,true);assert.equal(events(form,'filing')[0].signer,'registrar');
console.log('证词、暗示、互答与独立译文 ✓');

const [water,msg]=expedition('Cleric','9.1 10.0');
const [tooSlow,wrong]=expedition('Cleric','9.1 10.0',{variant:'structural',stoneBearer:'depot'});
assert.equal(water.observed,true);assert.equal(events(water,'pour').length,20);
assert.equal(events(water,'water-receipt')[0].received,20);assert.equal(tooSlow.observed,false);
assert.equal(msg.observed,true);assert.equal(wrong.observed,false);assert.equal(events(wrong,'fact-received').at(-1).who,'depot');
assert.equal(wrong.exit.actors.Cleric.civil.find(x=>x.id==='exp:stone-a').spent,true);
const [runner]=expedition('Rogue','10.0',{arm:'alternate'});assert.equal(runner.observed,true);assert.equal(events(runner,'courier-walk').at(-1).to,70);
console.log('净水、原配石与跑腿替代 ✓');

const [convoy]=expedition('Wizard','10.1',{level:17});assert.equal(convoy.observed,true);
assert.equal(events(convoy,'convoy-arrived')[0].ids.length,4);
const [relay]=expedition('Wizard','10.1',{level:17,arm:'alternate'});
const hops=events(relay,'convoy-arrived');assert.ok(hops.length>0&&hops.length<8);
assert.equal(events(relay,'payment').length,hops.length);assert.equal(relay.observed,false);
const [fog]=expedition('Wizard','10.1',{level:17,variant:'structural'});assert.equal(fog.observed,false);assert.equal(events(fog,'payment').length,0);
const [remote]=expedition('Warlock','6.1',{level:17});assert.equal(remote.observed,true);
assert.equal(events(remote,'action').filter(x=>x.name==='Magic: sustain casting').length,100);
assert.equal(events(remote,'sensor')[0].completed,600);
const [noFocus]=expedition('Warlock','6.1',{level:17,kit:false});assert.equal(noFocus.observed,null);assert.equal(events(noFocus,'sensor').length,0);
const ordinary=runControlled({subject:'Warlock',level:17,tasks:['control.6.1']});
assert.equal(ordinary.kit,false);
assert.equal(ordinary.receipts[0].outcomes[0].observed,null);
assert.deepEqual(ordinary.receipts[0].outcomes[0].entry.actors.Warlock.civil,[]);
console.log('连续运送、远端观察与合价材料 ✓');
