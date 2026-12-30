"""公开来源投影与新版确认计划的实际入口，不写入仓库。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from strength.adventure import live_pilot, source_access, validation
from strength.adventure.card_evidence import AccessSources


class PublicEligibilityTests(unittest.TestCase):
    def test_bard_magical_secrets_adds_leveled_spells_not_wizard_cantrips(self):
        public = AccessSources()
        bard, _ = public.class_entry('Bard', 'XPHB')
        ref = public.class_feature(bard, 'Magical Secrets', 10)
        self.assertEqual(ref['pointer'], '/classFeature/39')
        rule, _ = public.at(ref['path'], ref['pointer'])
        self.assertEqual(rule['level'], 10)
        self.assertIn('Prepared Spells number', rule['entries'][0])
        self.assertIn('Wizard', rule['entries'][0])
        ref = public.class_feature(bard, 'Spellcasting', 1)
        casting, _ = public.at(ref['path'], ref['pointer'])
        text = json.dumps(casting['entries'])
        self.assertIn('Prepared Spells of Level 1+', text)
        cantrips = casting['entries'][1]['entries'][0]
        self.assertEqual(cantrips['name'], 'Cantrips')
        self.assertTrue(all('class=Bard}' in row for row in cantrips['entries']))
        raw, _ = public.at('5etools-src/data/spells/spells-xphb.json', '/spell/140')
        self.assertEqual((raw['name'], raw['source'], raw['level']), ('Fire Bolt', 'XPHB', 0))
        lists, _ = public.at('5etools-src/data/spells/sources.json', '/XPHB/Fire Bolt/class')
        self.assertIn({'name': 'Wizard', 'source': 'XPHB'}, lists)
        self.assertNotIn({'name': 'Bard', 'source': 'XPHB'}, lists)

        for level in (9, 10, 17):
            with self.subTest(level=level):
                packet = source_access.build('Bard', level)
                access = packet['profiles'][0]['alternatives'][0]
                grants = access['planner']['grants']
                # 吟游诗人自己的戏法与新开放的有环法术都应保留。
                self.assertIn('Blade Ward', access['inventory'])
                self.assertEqual('Wind Wall' in access['inventory'], level >= 10)
                fire_bolt = [g['acquisition'] for g in grants if g['resource'] == 'Fire Bolt']
                self.assertEqual(('Fire Bolt' in access['inventory'], fire_bolt), (False, []))

    def test_lore_selections_are_not_ordinary_bard_preparations(self):
        public = AccessSources()
        rule,_ = public.at('5etools-src/data/class/class-bard.json','/subclassFeature/73')
        self.assertEqual((rule['name'],rule['level']),('Magical Discoveries',6))
        self.assertIn('cantrip',rule['entries'][0])
        for level in (5,6,10,20):
            p = source_access.build('Bard/College of Lore/XPHB',level)
            for profile in p['profiles']:
                for a in profile['alternatives']:
                    plan = a['planner']
                    self.assertIsNotNone(plan)
                    self.assertNotIn('Fire Bolt',a['inventory'])
                    self.assertEqual('Wind Wall' in a['inventory'],level>=10)
                    if level>=10:
                        self.assertEqual(a['membershipEvidence']['Wind Wall']['selectionRef']['pointer'],'/classFeature/39')
                    for spell in ('Revivify','Counterspell'):
                        positions=[g for g in plan['grants'] if g['resource']==spell and g['sourceRef']['pointer']=='/subclassFeature/73']
                        self.assertEqual(len(positions),int(level>=6))
                        if positions:
                            self.assertIn(spell,plan['alwaysPrepared'])
                            self.assertNotIn(spell,plan['profile']['releasable'])
                            self.assertEqual(positions[0]['acquisition'],'acquired')
                    for n in ('Power Word Heal','Power Word Kill'):
                        words=[g for g in plan['grants'] if g['resource']==n and a['grantBasis'][g['id']]=='bard-words-of-creation']
                        self.assertEqual(len(words),int(level==20))
                        if words:
                            self.assertEqual(words[0]['sourceRef']['pointer'],'/classFeature/45')

    def test_ignored_pilot_parameter_does_not_define_a_confirmation_case(self):
        # 只复现计划验收。哈希文件用生产入口原字节；不伪造运行结果。
        entry = 'adventure/live_pilot.mjs'
        module = (Path(live_pilot.__file__).parent / 'live_pilot.mjs').read_bytes()
        manifest = validation.encode({entry: hashlib.sha256(module).hexdigest()})
        address = hashlib.sha256(manifest).hexdigest()
        with tempfile.TemporaryDirectory() as work:
            bundle = Path(work) / address
            (bundle / entry).parent.mkdir(parents=True)
            (bundle / entry).write_bytes(module)
            (bundle / 'manifest.json').write_bytes(manifest)
            plan = {
                'schema': 1, 'purpose': 'regression-scope', 'ranking_eligible': False,
                'private_scope': False, 'runner_sha256': validation.runner_fingerprint(),
                'bundle': str(bundle), 'bundle_sha256': address, 'entry': entry,
                'world_defaults': {'changed': False}, 'policy': {'controller': 'selected'},
                'first_seed': 3, 'trials': 1,
                'cases': [
                    {'id': 'dev', 'stage': 'development', 'sourceRef': 'fixture:dispatch', 'world': {}},
                    {'id': 'confirm', 'stage': 'confirmation', 'sourceRef': 'fixture:dispatch',
                     'world': {'changed': True}},
                ],
            }
            validation.validate_plan(plan)
            # run({changed=...}) 不接收 gateChanged；真实闸门条件仍是默认值。
            plan['world_defaults'] = {'gateChanged': False}
            plan['cases'][1]['world'] = {'gateChanged': True}
            with self.assertRaises(ValueError):
                validation.validate_plan(plan)
