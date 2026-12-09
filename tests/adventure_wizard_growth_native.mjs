// Test the authority-facing IO of the newly materialized edition, not a handcrafted grant list.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir, derivedPick, fixedPick] = process.argv.slice(2);
const load = n => import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty} = await load('party_source');
const {Actor, Dice} = await load('native');
const {createInformationState, createInformationResolver} = await load('information');
const seeds = 'a pinch of sesame seeds';
let revision = 0, canSpeak = true, freeHand = true;
const held = new Set(); // no focus/pouch substitute in this inventory
const inventory = {
  read: () => ({revision, canSpeak, freeHand}),
  allows: (_spell, c) => (!c.verbal || canSpeak) && (!c.somatic || freeHand) &&
    c.materials.every(m => freeHand && held.has(m.text) && m.minCp === 0 && !m.consumed),
};
const party = openParty({clock: () => 0, dice: new Dice(924),
  members: [derivedPick, fixedPick].map((pick, i) => ({pick, id:`wizard-${i}`, inventory, lastLongRestFinished:null})),
  createInformationState, bindInformation: state => createInformationResolver({state, adapters:{now:() => 0}})});
const [w, original] = party.actors;
assert(w.actor instanceof Actor && original.actor instanceof Actor);
assert.equal(w.actor.w, original.actor.w);
const s = w.access();
assert.equal(s.longBook.length, 22);
assert.deepEqual(s.shortBook, s.longBook);
assert.equal(s.prepCapacity, 14);
assert.equal(s.ordinaryPrepared.length, 14);
assert.equal(s.alwaysPrepared.length, 5);
assert(s.ordinaryPrepared.includes('Passwall') && w.actor.prepared.has('Passwall'));
assert(!s.alwaysPrepared.includes('Passwall') && s.longBook.includes('Passwall'));
assert(s.alwaysPrepared.every(n => !s.longBook.includes(n) && w.actor.prepared.has(n)));
assert(!original.access().longBook.includes('Passwall') && !original.actor.prepared.has('Passwall'));
const grant = (member, resource, basis) => {
  const row = member.sourceInventory.find(g => g.resource === resource && g.basis === basis);
  assert(row?.grantId, `missing ${basis} evidence for ${resource}`);
  return row;
};
const book = grant(w, 'Passwall', 'spellbook');
assert.equal(book.ruleRef.name, 'Spellcasting');
assert.equal(book.printRef.name, 'Passwall');
assert.equal(book.printRef.path, '5etools-src/data/spells/spells-xphb.json');
assert(s.grants.some(g => g.id === book.grantId && g.acquisition === 'acquired' && g.route === 'prepared'));
const req = (grantId, spell='Passwall') => ({claim:{spell, grantId, route:'slot'}});
const quotes = (member, r) => member.io.enumerate(r, member.io.snapshot());
const request = req(book.grantId);
assert.deepEqual(quotes(w, request), [], 'no sesame seeds or substitute');
held.add(seeds); revision++; canSpeak = false; revision++;
assert.deepEqual(quotes(w, request), [], 'requires V');
canSpeak = true; freeHand = false; revision++;
assert.deepEqual(quotes(w, request), [], 'requires free hand');
freeHand = true; revision++;
// With all components now present, eligibility, a foreign/fabricated id, and
// even acquisition without preparation still cannot buy an ordinary slot cast.
for (const member of [w, original]) {
  assert.deepEqual(quotes(member, req(grant(member, 'Passwall', 'elective').grantId)), []);
  assert.deepEqual(quotes(member, req('invented grant')), []);
}
assert.deepEqual(quotes(original, request), []);
assert(s.longBook.includes('Haste') && !w.actor.prepared.has('Haste'));
assert.deepEqual(quotes(w, req(grant(w, 'Haste', 'spellbook').grantId, 'Haste')), []);
const initial = w.actor.slots.slice(), fixedSlots = original.actor.slots.slice();
const snap = w.io.snapshot(), qs = w.io.enumerate(request, snap);
assert.equal(qs.length, 1);
const [q] = qs;
assert.equal(q.cost.slotRank, 5); assert.equal(q.cost.route, 'slot');
assert.deepEqual(q.cost.cast.components, {verbal:true, somatic:true,
  materials:[{text:seeds, minCp:0, consumed:false, focusOrPouchAllowed:true}]});
assert.equal(initial[4], 1);
const ticket = {...q, expectedVersion:snap.version};
assert.equal(w.io.commit(req('invented grant'), ticket), false);
assert.deepEqual(w.actor.slots, initial);
assert.equal(w.io.commit(request, ticket), true);
assert.deepEqual(w.actor.slots, initial.map((n, i) => n - Number(i === 4)));
assert.deepEqual(quotes(w, request), []);
assert.deepEqual(original.actor.slots, fixedSlots);
assert.deepEqual(w.access().longBook, s.longBook);
