"""Cold checks of the child edition, with the actual immutable parent beside it."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import memory_edition, memory_hearing_edition
from strength.adventure.live_pilot import ROOT, sha, tree
from strength.adventure.memory_hearing_rules import PINS


CONSECUTIVE_CASTS = '''
import assert from 'node:assert/strict';
import {openMemoryHearing, times} from './memory_hearing.mjs';
import {walk, investigatePhoenix} from './memory_hearing_policy.mjs';
const scene = openMemoryHearing({level: 9, seed: 3});
const [member] = scene.party.actors;
investigatePhoenix(scene);
scene.rest('long', member.access().ordinaryPrepared.map(n => n === 'Command' ? 'Sending' : n));
scene.session.advanceTo(times.fade);
walk(scene, 'tea');
const slots = member.actor.slots.slice();
const restore = scene.view().attempts.find(d => d.spell === 'Greater Restoration' && d.target === 'Bi Chin-Hae');
const [q] = scene.session.quotes('cleric', restore);
scene.session.start(q);
assert.equal(member.actor.slotTurn, true);
assert.ok(!scene.view().attempts.some(d => d.adapterId === 'send-history'));
scene.session.advanceTo(q.at + q.duration);
assert.equal(member.actor.slotTurn, false);
scene.execute('send-history', d => d.route === 'slot' && d.rank === 3);
assert.deepEqual(member.actor.slots, slots.map((n, i) => n - Number(i === 2 || i === 4)));
assert.equal(scene.dust(), 0);
assert.ok(scene.known('hearing').facts.some(f => f.predicate === 'accepted-history'));
assert.equal(scene.party.rests.history().filter(e => e.type === 'recovery-applied').length, 1);
assert.deepEqual(scene.session.assessment().executionFaults, []);
'''


class MemoryHearing(unittest.TestCase):
    def test_actual_2c_and_cold_parent(self):
        with tempfile.TemporaryDirectory() as work:
            parent = memory_edition.build(work)
            native = parent.parent/json.loads((parent/'memory.json').read_bytes())['native']
            ancestors = {p: tree(p) for p in (parent, native)}
            output = memory_hearing_edition.build(work)
            header = json.loads((output/'hearing.json').read_bytes())
            self.assertEqual(header['parent'], parent.name)
            self.assertEqual(header['producer'], sha(Path(memory_hearing_edition.__file__).read_bytes()))
            self.assertEqual(output, memory_hearing_edition.build(work))
            self.assertEqual(sha((output/'manifest.json').read_bytes()), output.name)
            for name, (path, pointer, digest) in PINS.items():
                row = header['sources'][name]
                self.assertEqual((row['path'], row['pointer'], row['rowSha256']), (path, pointer, digest))
                self.assertEqual(row['sha256'], sha((ROOT/path).read_bytes()))
            for script, path in (('tests/adventure_memory.mjs', parent), ('tests/adventure_memory_hearing.mjs', output)):
                subprocess.run(['node', '--v8-pool-size=1', script, str(path)], cwd=ROOT, check=True, timeout=60)
            subprocess.run(['node', '--v8-pool-size=1', '--input-type=module', '-e', CONSECUTIVE_CASTS],
                           cwd=output, check=True, timeout=60)
            demo = subprocess.check_output(['node', '--v8-pool-size=1', str(output/'memory_hearing_policy.mjs')],
                                           cwd=ROOT, timeout=60)
            self.assertEqual(json.loads(demo)['outcome']['value'], 1)
            for path, snapshot in ancestors.items():
                self.assertEqual(tree(path), snapshot)
