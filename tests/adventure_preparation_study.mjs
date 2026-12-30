// Metamorphic boundary: this pure policy takes no order ID, referee state or
// dice. A merely selectable spell and an actually received claim are separate.
import assert from 'node:assert/strict';
import {decide,cases} from '../strength/adventure/preparation_study.mjs';
const seed={facts:[],ordinary:['Sleep','Web'],prepared:['Sleep','Web','Wall of Force'],pool:['Sleep','Web','Daylight','Darkvision'],budget:2};
const claim=value=>({predicate:'serviceClaim',value});
assert.deepEqual(decide(seed),seed.ordinary);
assert.deepEqual(decide({...seed,facts:[{predicate:'generalClaim',value:'relay'}]}),seed.ordinary);
assert.deepEqual(decide({...seed,facts:[claim('sun'),claim('night')],budget:1}),['Sleep','Daylight']);
assert.deepEqual(decide({...seed,facts:[claim('sun'),claim('night')]}),['Darkvision','Daylight']);
assert.deepEqual(decide({...seed,facts:[claim('barrier'),claim('conceal')]}),seed.ordinary);
assert.deepEqual(decide({...seed,facts:[claim('sun')],budget:0}),seed.ordinary);
assert.deepEqual(seed.ordinary,['Sleep','Web']);
assert.equal(new Set(cases.map(c=>c.id)).size,cases.length);
const pool=[...seed.pool,'Greater Invisibility','Prayer of Healing','See Invisibility'];
assert.deepEqual(decide({...seed,pool}),seed.ordinary);
assert.deepEqual(decide({...seed,pool,facts:[claim('spot')]}),seed.ordinary);
assert.deepEqual(decide({...seed,pool,facts:[claim('recovery'),claim('activeConceal')]}),['Greater Invisibility','Prayer of Healing']);
assert.deepEqual(decide({...seed,pool,prepared:[...seed.prepared,'Prayer of Healing'],facts:[claim('recovery')]}),seed.ordinary);
assert.deepEqual(decide({...seed,pool:[],facts:[claim('activeConceal')]}),seed.ordinary);
