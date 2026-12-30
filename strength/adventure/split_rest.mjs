// Replay to the actual stopping point first. The hypothetical resource
// check is the last operation in a disposable game, never a live rest.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const { openStormCove, playCove } = await import(pathToFileURL(resolve(process.argv[2], 'storm_cove.mjs')));

function probe({ world, policy }) {
  const game = openStormCove(world);
  const day = playCove(game, { ...policy, finish: false });
  const first = game.league.rally.report().first;
  const ending = game.league.report().ending;
  assert.equal(ending.at, day.at);
  const wizard = game.party.actors.find((m) => m.id === 'wizard').actor;
  assert.equal(wizard.p.cls, 'Wizard');
  assert.equal(wizard.p.level, 10);
  const book = game.session.position('wizard-book');
  const result = {
    seed: world.seed,
    first,
    ending,
    hp: wizard.hp,
    slots: [...wizard.slots],
    here: game.session.position('wizard').at,
    holdsBook: book.holder === 'wizard' && book.at === 'cove',
    prepared: wizard.prepared.has('Dimension Door'),
    used: wizard.used.has('recovery'),
    previous: wizard.shortCount,
    offered: game.view('wizard').attempts.some((v) => v.adapterId === 'short-rest'),
    after: null,
  };
  if (result.holdsBook && result.hp > 0 && !result.used) {
    // The test changes neither the on-map clock nor the party's outcome.
    // The native actor's automatic Hit Dice have no bearing on the slots.
    wizard.rest(false, { die: () => 1 });
    assert.ok(wizard.used.has('recovery') && wizard.shortCount === result.previous + 1);
    result.after = [...wizard.slots];
  }
  return result;
}
for (const q of JSON.parse(process.argv[3])) console.log(JSON.stringify(probe(q)));
