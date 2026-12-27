// Fault-injection controls only. None of these scenarios feeds the roster.
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const [root, original, label, mode] = process.argv.slice(2),
  spec = JSON.parse(original);
const load = (name) => import(pathToFileURL(resolve(root, 'adventure', name + '.mjs')));
const { openSteadingGuide } = await load('steading_guide');
const { doctrine, brief } = await load('road_camp');
const { attach } = await load('formation');
const { waiting } = mode === 'fast' ? await load('idle') : {};
process.env.STEADING_BODY = spec.terrain;
process.env.STEADING_GUIDE = spec.guidance;
process.env.STEADING_LATCH = 'quiet';
const { seed, scenario } = spec.q;
const t = openSteadingGuide({ seed, ...scenario }),
  p = t.player;
const plan = attach(t.day, seed, '3A', 'post');
const reg = t.referee.registry;
const hash = (q) =>
  createHash('sha256')
    .update(JSON.stringify(q).replaceAll(root.split('/').at(-1), '<edition>'))
    .digest('hex');
function issue() {
  for (const id of ['warlock', 'rogue']) {
    const view = p.view(id).observation.visible.local;
    if (doctrine(spec.plan, p.knowsRoad(id), view)) p.order(id, { watchPoint: 'junction2' });
  }
}
p.prepare(brief(spec.info));
issue();
p.enter();
const ordinary = (end) => {
  while (p.active() && p.now() < end) p.wait(Math.min(end, p.now() + 6));
};
ordinary(4530);
issue();
const at = 4799,
  stop = 4991;
let applied = false;
const inject = () => {
  assert.equal(p.now(), at);
  const wizard = reg.pcs[0],
    guard = reg.rows.find((r) => r.force === 2);
  if (label === 'signal') {
    guard.alarmAt = at;
  } else if (label === 'observer') {
    p.order('rogue', { main: 'wait' });
  } else if (label === 'wounded') {
    wizard.actor.hp = 0;
    wizard.actor.prone = true;
    wizard.actor.stable = false;
  } else if (label === 'sight') {
    const watcher = reg.rows.find((r) => r.force === 2);
    watcher.xy = [...reg.pcs[2].xy];
    watcher.xy[0] += 35;
    watcher.area = 'outside';
  } else if (label === 'visibility') {
    reg.effects.add('Invisibility', wizard, at + 19, { targets: new Set([wizard.id]) });
  } else if (label === 'pressure') {
    wizard.poisonThrough = wizard.turn + 2;
  } else if (label === 'decision') {
    p.order('cleric', { challenge: true });
  } else if (label === 'clock') {
    reg.effects.add('Light', wizard, at + 7, { itemId: 'wizard-pouch' });
  } else throw Error('control unknown');
  applied = true;
};
function advance(end) {
  if (!applied && end >= at) {
    ordinary(at);
    inject();
  }
  ordinary(end);
}
const stats = mode === 'fast' ? waiting(t, plan, advance, stop, { cuts: [at] }) : null;
if (!stats) advance(stop);
assert(applied && p.now() === stop);
assert.deepEqual(t.session.assessment().executionFaults, []);
const rows = t.session.audit();
assert.equal(rows.length, t.session.totals().events);
assert.deepEqual(t.session.trace(123), rows.slice(-123));
const counts = {};
for (const a of reg.history)
  if (a.at >= at && !(a.action === 'movement' && a.id?.startsWith('u22-')))
    counts[a.action] = (counts[a.action] ?? 0) + 1;
const vis = reg.pcs.map((r) => p.view(r.id));
console.log(
  JSON.stringify({
    label,
    stats,
    counts,
    main: hash([rows, t.result(), reg.history, plan.active, vis, t.day.hours]),
  }),
);
