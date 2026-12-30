import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {dirname, join} from 'node:path';
import {pathToFileURL} from 'node:url';

const path = process.argv[2], entry = path => pathToFileURL(join(path, 'adventure/controlled.mjs'));
const config = JSON.parse(readFileSync(join(path, 'adventure/controlled.json')));
const {runControlled} = await import(entry(path));
const {runControlled: baseline} = await import(entry(join(dirname(path), config.controlledParent)));
const events = (o, kind) => o.events.filter(e => e.kind === kind);
const run = (opts={}, engine=runControlled) => {
  const r = engine({level:11, subject:'Rogue', seed:2, tasks:['control.6.2'], ...opts});
  assert.equal(r.rankEligible, false);
  assert.equal(r.score, null);
  const rows = r.receipts.map(x => x.outcomes[0]);
  assert.ok(rows.every(o => o.score === null));
  if (r.mode === 'joint') for (let i=1; i<rows.length; i++) assert.deepEqual(rows[i].entry, rows[i-1].exit);
  return rows;
};
const one = (opts, engine) => run(opts, engine)[0];
const fact = (o, who) => events(o, 'history-learned').find(e => e.who === who);
const firstIntent = o => events(o, 'history-intent')[0];
const sameTrace = (a, b, label) => assert.ok(JSON.stringify(a) === JSON.stringify(b), label);

// Compare the complete inherited action and state trace. The edition address
// (and thus before.source) intentionally changes, not the actual party.
for (const level of [1, 7]) for (const variant of ['reference', 'structural']) {
  const opts = {level, variant, subject:'Wizard', kit:true, mode:'joint', tasks:['control.6.0','control.6.2']};
  const b = run(opts, baseline)[1], child = run(opts)[1];
  const withoutEdition = ({attempt, before:{source, ...before}, ...left}) => ({before, ...left});
  assert.equal(child.attempt, 'performed');
  sameTrace(withoutEdition(child), withoutEdition(b), `T${level} ${variant}: inherited document differs`);
  assert.equal(child.observed, variant === 'reference');
  assert.equal(events(child, 'page-reading')[0].seconds, 60);
}
for (const level of [11,17]) assert.equal(one({level}, baseline).observed, null);

const study = one({level:11}), failedStudy = one({level:11, variant:'structural'});
assert.equal(study.observed, true);
assert.equal(failedStudy.observed, false);
assert.deepEqual(firstIntent(study), firstIntent(failedStudy));
assert.equal(fact(study, 'Rogue').via, '物证');
assert.equal(fact(study, 'Rogue').value, fact(study, 'registrar').value);
assert.equal(events(failedStudy,'check')[0].ok, true); // good check cannot rehabilitate the drill record
assert.equal(events(failedStudy,'history-evidence')[0].relevant, false);
assert.equal(fact(failedStudy, 'Rogue'), undefined);
assert.equal(fact(failedStudy, 'registrar'), undefined);
assert.notEqual(fact(study, 'registrar').value, fact(one({arm:'alternate', seed:1}), 'registrar').value);

const interview = one({arm:'alternate'}), missed = one({arm:'alternate', variant:'structural'});
assert.equal(interview.observed, true);
assert.equal(missed.observed, false);
assert.deepEqual(firstIntent(interview), firstIntent(missed));
const deposit = events(interview,'history-deposition')[0], missedDeposit = events(missed,'history-deposition')[0];
assert.equal(deposit.received, true);
assert.equal(fact(interview, deposit.to).from, deposit.from);
assert.equal(fact(interview, 'Rogue').from, deposit.to);
assert.ok(fact(interview, 'Rogue').at > deposit.at);
assert.ok(fact(missed, missedDeposit.from)); // there really was a witness; collector didn't personally hear
assert.equal(missedDeposit.heard, false);
assert.equal(fact(missed, missedDeposit.to), undefined);
assert.equal(events(missed,'history-interview')[0].willing, true);
assert.equal(events(missed,'history-interview')[0].received, false);

const pat = one({subject:'Warlock', arm:'alternate'});
const unknown = one({subject:'Warlock', arm:'alternate', variant:'structural'});
assert.equal(pat.observed, true);
assert.equal(unknown.observed, false);
assert.deepEqual(firstIntent(pat), firstIntent(unknown));
assert.equal(firstIntent(pat).declared, 'patron');
assert.equal(events(pat, 'history-cast')[0].elapsed, 60);
assert.equal(events(pat, 'history-contact-save')[0].auto, true);
assert.equal(events(pat, 'payment')[0].remaining, 0);
assert.deepEqual(pat.entry.actors.Warlock.slots, pat.exit.actors.Warlock.slots);
assert.equal(events(unknown, 'history-answer')[0].answer, '不明');
assert.notEqual(events(unknown, 'history-answer')[0].from, events(unknown, 'history-answer')[1].from);
assert.ok(events(unknown, 'history-intent').slice(1).every(e => !e.view.payable.includes('patron')));
assert.deepEqual(events(unknown, 'payment').map(e => e.route), ['patron','slot']);
const [risk, later] = run({subject:'Warlock', mode:'joint', arm:'alternate', variant:'structural', seed:3,
  tasks:['control.6.2','control.6.0']});
assert.equal(risk.observed, false);
assert.equal(events(risk,'history-condition')[0].condition, 'Incapacitated');
assert.ok(events(risk,'damage').some(e => e.cause === 'Contact Other Plane 联系' && e.amount >= 6 && e.amount <= 36));
assert.equal(risk.exit.actors.Warlock.slots[4], risk.entry.actors.Warlock.slots[4]-1);
assert.equal(later.observed, false);
assert.equal(events(later,'check').length, 0);

const traced = one({level:17}), noRegistrar = one({level:17, variant:'structural'});
assert.equal(traced.observed, true);
assert.equal(noRegistrar.observed, false);
assert.deepEqual(firstIntent(traced), firstIntent(noRegistrar));
assert.equal(fact(traced, 'Rogue').value, fact(noRegistrar, 'Rogue').value);
assert.equal(events(noRegistrar,'history-delivery')[0].received, false);
assert.equal(fact(noRegistrar, 'registrar'), undefined);

const opts = {level:17, subject:'Wizard', arm:'alternate', kit:true, mode:'joint', tasks:['control.6.2','control.6.0']};
const [bought, next] = run(opts), [irrelevant] = run({...opts, variant:'structural'});
assert.equal(bought.observed, true);
assert.equal(irrelevant.observed, false);
assert.deepEqual(firstIntent(bought), firstIntent(irrelevant));
assert.equal(firstIntent(bought).declared, 'legend-scroll');
assert.equal(events(bought,'history-purchase')[0].gp, 3000);
assert.equal(events(bought,'history-cast')[0].elapsed, 600);
assert.equal(events(bought,'action').filter(e => e.name === 'Magic: history casting').length, 100);
const used = events(bought,'item-cast')[0];
assert.equal(used.item, 'exp:history-scroll');
assert.equal(used.source, config.rules['history:Spell Scroll (Level 5)'].ref);
assert.equal(fact(bought, 'Wizard').via, '通晓传奇提供的相关史实');
assert.equal(events(irrelevant,'history-lore')[0].relevant, false);
assert.equal(events(irrelevant,'item-cast')[0].remaining, 0);
assert.equal(fact(irrelevant, 'Wizard').via, '物证'); // only after the unrelated lore
assert.deepEqual(bought.entry.actors.Wizard.slots, bought.exit.actors.Wizard.slots);
assert.deepEqual(bought.entry.actors.Wizard.prepared, bought.exit.actors.Wizard.prepared);
assert.ok(!bought.entry.actors.Wizard.prepared.includes('Legend Lore'));
assert.equal(bought.exit.actors.Wizard.concentrating, null);
assert.equal(bought.entry.actors.Wizard.civil.find(i => i.id === 'exp:history-funds').quantity, 3000);
assert.ok(next.entry.actors.Wizard.civil.every(i => !i.id.startsWith('exp:history-')));
for (const no of [one({...opts, kit:false}), one({...opts, subject:'Warlock'}), one({...opts, subject:'Cleric'})]) {
  assert.equal(firstIntent(no).declared, 'study');
  assert.equal(events(no,'history-purchase').length, 0);
  assert.equal(events(no,'item-cast').length, 0);
}
const [, down] = run({...opts, tasks:['control.1.1','control.6.2']});
assert.equal(down.entry.actors.Wizard.hp, 0);
assert.equal(down.observed, null);
assert.equal(down.attempt, 'no-opportunity');
assert.equal(down.events.length, 0);
assert.deepEqual(down.exit, down.entry);
console.log('6.2：原版译读、具名门址、亲取证词、宗主/术位与风险、历史物证、卷轴和接收人 ✓');
