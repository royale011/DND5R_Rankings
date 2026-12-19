// Independently replay the actual itinerary. Keep all declarations through the
// first committed outbound cast, *before* checking what happened on arrival.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [base,raw]=process.argv.slice(2);
const {openStormCove,playCove}=await import(pathToFileURL(resolve(base,'storm_cove.mjs')));
const {world,itinerary}=JSON.parse(raw);
const game=openStormCove(world);
const result=playCove(game,itinerary);
const starts=game.session.audit().filter(e=>e.type==='start');
const portal=starts.findIndex(e=>e.adapterId==='cast:Dimension Door');
const prefix=starts.slice(0,portal<0?starts.length:portal+1)
  .map(e=>[e.at,e.actorId,e.declaration]);
const paid=starts.filter(e=>e.adapterId==='cast:Dimension Door');
assert.ok(prefix.length>0);
assert.equal(result.at>=result.nightAt,true);
console.log(JSON.stringify({prefix,casts:paid.length,person:paid[0]?.actorId??null,
  vane:result.cardAssessment.parts[1].value}));
