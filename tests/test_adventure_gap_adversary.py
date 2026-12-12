"""受控题 3.1/3.2：检验解除魔法的首次耗槽选择是否使用了隐藏环阶。

公开归档例：17 级法师、独立席、reference、无远征器材，两题各有
12/12 delivered。CSV 只证明这些计数，不证明每局用了几环，也不证明得分。
实时用例取公开批次首种子 170341，调用未经替换的公开生产入口；只比较
首次耗槽，不规定盲选哪一环，也不要求两题的解除结果相同。

XPHB 法术条文决定自动解除的门槛；目标环阶与是否给演员简报是项目布景，
不是 RAW 禁止从任何渠道识别环阶。不涉及其他构筑、已明确告知环阶的场景、
全策略搜索或正式排名。镜像缺文件时实时用例会报错而不是跳过或模拟成功。
"""
import csv
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import controlled_edition as edition, controlled_recheck
from strength.adventure.live_pilot import ROOT, encode, sha, tree


EVIDENCE = ROOT / 'docs/work-notes/adventure-policy-evidence'
KEYS = ('T4.control.3.1', 'T4.control.3.2')
SPELL = '5etools-src/data/spells/spells-xphb.json'
POINTER = '/spell/103'
SPELL_SHA = '124d48b815d7ae1acdbdd52f7c3d1159b92f9f86dcacba89b9f6f40895741837'
TABLE_SHA = 'f5c824442d9a04cf12623a3d59d977e1a7531d4a52b9a9ac7bcf409603bf5bb3'


class ControlledDispelInformation(unittest.TestCase):
    def test_public_archive_and_exact_print(self):
        evidence = edition.inputs()
        rule = evidence['rules']['Dispel Magic']
        raw = (ROOT / SPELL).read_bytes()
        row = json.loads(raw)['spell'][103]
        self.assertEqual((row['name'], row['source'], row['level']), ('Dispel Magic', 'XPHB', 3))
        self.assertEqual(rule['ref'], SPELL + '#' + POINTER)
        self.assertEqual(rule['documentSha256'], sha(raw))
        self.assertEqual(sha(encode(row)), SPELL_SHA)
        self.assertEqual(rule['sha256'], SPELL_SHA)
        self.assertEqual(rule['row'], row)
        self.assertIn('spellcasting ability', row['entries'][0])
        self.assertIn('equal to or less than', str(row['entriesHigherLevel']))
        prompts = json.loads((ROOT / edition.PROMPTS).read_bytes())['魔法反制与解除']
        tasks = {t['key']: t for t in evidence['tasks']}
        for i, key in enumerate(KEYS, 1):
            self.assertEqual(tasks[key]['prompt'], prompts[i])
            self.assertEqual(tasks[key]['source'], f'{edition.PROMPTS}#/魔法反制与解除/{i}')
        summary = json.loads((EVIDENCE / 'controlled-conditions-20261212.json').read_bytes())
        table = (EVIDENCE / 'controlled-cells-20261212.csv').read_bytes()
        self.assertEqual(summary['table'], TABLE_SHA)
        self.assertEqual(sha(table), TABLE_SHA)
        self.assertEqual(summary['seeds'][0], 170341)
        self.assertIs(summary['rankingEligible'], False)
        rows = [r for r in csv.DictReader(io.StringIO(table.decode('utf8')))
                if r['task'] in KEYS and r['level'] == '17' and r['arm'] == 'primary'
                and r['mode'] == 'independent' and r['actor'] == 'Wizard'
                and r['kit'] == 'False' and r['variant'] == 'reference']
        self.assertCountEqual([r['task'] for r in rows], KEYS)
        for row in rows:
            self.assertEqual(tuple(row[k] for k in ('trials', 'delivered', 'not_delivered',
                                                   'incomplete', 'payments')),
                             ('12', '12', '0', '0', '12'))

    def test_live_first_debit_is_blind_to_target_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = controlled_recheck.build(tmp, (17,), selected=('3.1','3.2'))
            evidence = json.loads((out / 'adventure' / 'controlled.json').read_bytes())
            parent = Path(tmp) / evidence['controlledParent']
            snapshots = {p: tree(p) for p in (parent, out)}
            for path, snapshot in snapshots.items():
                self.assertEqual(snapshot['manifest.json'], path.name)
                self.assertEqual(json.loads((path / 'manifest.json').read_bytes()),
                                 {k: v for k, v in snapshot.items() if k != 'manifest.json'})
            try:
                subprocess.run(['node', '--v8-pool-size=1',
                                str(ROOT / 'tests/adventure_gap_adversary.mjs'), str(out)],
                               cwd=ROOT, timeout=60, check=True)
            finally:
                self.assertEqual(snapshots, {p: tree(p) for p in snapshots})
