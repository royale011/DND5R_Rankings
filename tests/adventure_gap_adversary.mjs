// Run the corrected decision boundary on the actual party and slot ledger.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const root = join(process.argv[2], 'adventure');
const {runControlled} = await import(pathToFileURL(join(root, 'controlled.mjs')));
const {rules, tasks} = JSON.parse(readFileSync(join(root, 'controlled.json'), 'utf8'));
const source = rules['Dispel Magic'].ref;
const opts = {level:17, subject:'Wizard', mode:'independent', variant:'reference',
  arm:'primary', seed:170341, kit:false};

function run(key,dispelPolicy='conserve') {
  const result = runControlled({...opts, dispelPolicy, tasks:[key]});
  assert.equal(result.rankEligible, false);
  assert.equal(result.score, null);
  const [receipt] = result.receipts;
  const task = tasks.find(t => t.key === key);
  assert.equal(receipt.source, task.source);
  assert.equal(receipt.prompt, task.prompt);
  const [outcome] = receipt.outcomes;
  assert.equal(outcome.score, null);
  return outcome;
}

test('3.1 / 3.2: unseen spell rank cannot decide which Wizard slot to spend', () => {
  const pair = ['T4.control.3.1', 'T4.control.3.2'].map(k=>run(k));
  assert.deepEqual(pair[0].before, pair[1].before);
  assert.deepEqual(pair[0].entry, pair[1].entry);
  const before = pair[0].entry.actors.Wizard;
  assert.deepEqual(pair[0].before.budget.payers, ['Wizard']);
  assert.ok(before.prepared.includes('Dispel Magic'));
  assert.ok(before.slots[2] && before.slots[6] && before.slots[8]);

  const ranks = pair.map(arm => {
    const payments = arm.events.filter(e => e.kind === 'payment' && e.spell === 'Dispel Magic');
    assert.equal(payments.length, 1);
    const [pay] = payments;
    assert.equal(pay.id, 'Wizard');
    assert.equal(pay.channel, 'main');
    assert.equal(pay.source, source);
    assert.deepEqual(arm.exit.actors.Wizard.slots,
      before.slots.map((n, i) => n - Number(i === pay.rank - 1)));
    // Target rank is referee data. In this fixture no prior opening fact or
    // actor observation certifies the target level before the first payment.
    assert.ok(!arm.events.slice(0, arm.events.indexOf(pay)).some(e => Object.hasOwn(e, 'targetRank')));
    return pay.rank;
  });
  const resolutions = pair.map(arm => arm.events.find(e => e.kind === 'spell-effect'));
  assert.deepEqual(resolutions.map(e => e.targetRank), [7, 9]);
  for (const [idx, effect] of resolutions.entries()) {
    assert.equal(effect.automatic, ranks[idx] >= effect.targetRank);
    assert.equal(pair[idx].observed, !effect.active);
  }
  // Not a policy prescription: either a fixed low slot and a check, or a
  // fixed high slot, can be legal. Only tie the first choice to prior evidence.
  assert.equal(ranks[0], ranks[1], `同一信息开场却按裁判环阶选位：${ranks.join(' / ')}；` +
    `状态：${pair.map(a => a.status).join(' / ')}`);
});

test('committing the highest slot and receiving a record are distinct, predeclared conditions',()=>{
  for (const [policy,expected] of [['conserve',[3,3]],['commit-high',[9,9]],['record',[7,9]]]){
    const runs=['T4.control.3.1','T4.control.3.2'].map(key=>run(key,policy));
    const views=runs.map(row=>row.events.find(e=>e.kind==='dispel-choice').view);
    if(policy!=='record')assert.deepEqual(views[0],views[1]);
    assert.deepEqual(runs.map(o=>o.events.find(e=>e.kind==='payment').rank),expected);
    for(const row of runs){
      const events=row.events, received=events.findIndex(e=>e.kind==='record-received');
      if(policy==='record'){
        assert.ok(received>=0&&received<events.findIndex(e=>e.kind==='dispel-choice'));
        assert.equal(events[received].id,'Wizard');
      }else assert.equal(received,-1);
      assert.equal(events.filter(e=>e.kind==='check').length,Number(policy==='conserve'));
    }
  }
  assert.throws(()=>run('T4.control.3.2','read-hidden-state'),/unknown dispel/);
});
