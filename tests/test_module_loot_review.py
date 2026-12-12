"""Cold-source and evidence-boundary checks; no scenario execution or rates."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from strength.adventure.module_loot_review import (  # noqa: E402
    CATALOGUE, Sources, discover_table_refs, review, validate_structure,
)

SOURCE_ROOT = Path(os.environ.get('MODULE_LOOT_SOURCE_ROOT', str(ROOT)))


class ModuleLootReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue = json.loads((ROOT / CATALOGUE).read_text(encoding='utf-8'))
        cls.receipt = review(SOURCE_ROOT, cls.catalogue)
        cls.records = {r['id']: r for r in cls.catalogue['records']}

    def test_committed_cold_source_complete_discovery(self):
        count = self.receipt['counts']
        self.assertEqual((count['cards'], count['cases'], count['lexicalBlocks'], count['bareTexts']), (20, 23, 44, 18))
        self.assertEqual((count['records'], count['openingReviews']), (73, 23))
        self.assertEqual(count['sourceObjects'], len(self.catalogue['sourceRefs']))
        self.assertEqual(count['sourceObjects'], 328)
        self.assertEqual(count['sourceDocuments'], 21)

    def test_changed_source_object_is_rejected(self):
        changed = copy.deepcopy(self.catalogue)
        next(iter(changed['sourceRefs'].values()))['objectSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'object fingerprint'):
            review(SOURCE_ROOT, changed)

    def test_changed_source_document_is_rejected(self):
        changed = copy.deepcopy(self.catalogue)
        next(iter(changed['sourceRefs'].values()))['documentSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'document fingerprint'):
            review(SOURCE_ROOT, changed)

    def test_omitting_a_bare_text_is_not_complete(self):
        changed = copy.deepcopy(self.catalogue)
        changed['bareTextCoverage'].pop()
        with self.assertRaisesRegex(ValueError, 'bare-scroll'):
            review(SOURCE_ROOT, changed)

    def test_omitting_a_lexical_block_is_not_complete(self):
        changed = copy.deepcopy(self.catalogue)
        changed['lexicalCoverage'].pop()
        with self.assertRaisesRegex(ValueError, 'lexical coverage'):
            review(SOURCE_ROOT, changed)

    def test_repeated_description_cannot_grant_second_object(self):
        changed = copy.deepcopy(self.catalogue)
        row = next(r for r in changed['records'] if r['id'] == 'lexical:4D:0')
        self.assertEqual(row['quantityAccountedBy'], 'lexical:4D:1')
        row['objects'] = [{'kind': 'spellbook', 'physicalCount': 1}]
        with self.assertRaisesRegex(ValueError, 'alias'):
            validate_structure(changed)

    def test_cyclic_quantity_alias_is_rejected(self):
        changed = copy.deepcopy(self.catalogue)
        by_id = {r['id']: r for r in changed['records']}
        by_id['lexical:4D:1']['objects'] = []
        by_id['lexical:4D:1']['quantityAccountedBy'] = 'lexical:4D:0'
        with self.assertRaisesRegex(ValueError, 'cyclic'):
            validate_structure(changed)

    def test_evidence_does_not_become_inventory_or_rate(self):
        for change in ('acquired', 'executionBound', 'rankingEligible'):
            altered = copy.deepcopy(self.catalogue)
            altered['records'][0][change] = True
            with self.assertRaises(ValueError):
                validate_structure(altered)
        changed = copy.deepcopy(self.catalogue)
        changed['reviewPolicy']['acquisitionProbability'] = 0.25
        with self.assertRaises(ValueError):
            validate_structure(changed)

    def test_no_matches_or_unreconstructed_history_does_not_mean_zero(self):
        for row in self.catalogue['openingResourceReview']:
            self.assertIsNone(row['acquired'])
            self.assertEqual(row['priorInventoryStatus'], 'not-reconstructed')
        changed = copy.deepcopy(self.catalogue)
        changed['openingResourceReview'][0]['priorInventoryStatus'] = 'empty'
        with self.assertRaises(ValueError):
            validate_structure(changed)

    def test_single_multispell_and_upcast_scrolls_are_preserved(self):
        physical = self.records['lexical:3A:5']['objects'][1]
        self.assertEqual((physical['kind'], physical['physicalCount'], physical['spellCount']),
                         ('single-multispell-scroll', 1, 7))
        self.assertEqual(self.records['lexical:3A:1']['objects'][0]['castAtLevel'], 3)
        upcast = next(o for o in self.records['lexical:3A:4']['objects'] if o.get('spell') == 'Cure Wounds')
        self.assertEqual((upcast['physicalCount'], upcast['castAtLevel']), (1, 4))

    def test_hill_random_source_is_distinct_from_later_frost_fire(self):
        for i in range(9):
            self.assertEqual(self.records[f'lexical:3A:{i}']['stageRelation'], 'later-region-not-initial')
        hill = self.records['table:atg-hill-hoard']
        self.assertEqual(hill['stageRelation'], 'hill-current-region')
        self.assertEqual(hill['objects'][0]['rolls'], {'Treasure Hoard: Challenge 5–10': 1})
        fire = self.records['table:atg-fire-chest3']['objects'][0]
        self.assertIn('without reroll', fire['filter'])
        self.assertEqual(fire['rolls'], {'A': 4, 'B': 2, 'C': 2, 'D': 1, 'E': 1})

    def test_hill_opening_resources_are_printed_supply_not_completed_runtime_grants(self):
        row = next(r for r in self.catalogue['openingResourceReview'] if r['card'] == '3A')
        resources = '\n'.join(row['explicitResources'])
        for term in ('标准荒野', '每名队伍成员', '向导', 'Steading', '数周'):
            self.assertIn(term, resources)
        self.assertIn('昂贵或消耗施法材料', row['boundary'])
        self.assertIn('明显踪迹', row['boundary'])
        self.assertIsNone(row['acquired'])
        self.assertEqual(row['priorInventoryStatus'], 'not-reconstructed')
        pointers = {self.catalogue['sourceRefs'][ref]['pointer'] for ref in row['sourceRefs']}
        prefix = '/adventureData/0/data/1/entries'
        self.assertTrue({prefix + suffix for suffix in
                         ('/2/entries/0', '/3/entries/0', '/5/entries/1/entries/1')} <= pointers)

    def test_four_hill_maps_and_orders_keep_distinct_contents_and_acquisition_conditions(self):
        raids = self.records['map:atg-hill-10-raids']
        rift = self.records['map:atg-hill-33-rift']
        orders = self.records['bare:6']
        self.assertIn('过去及计划袭击', raids['objects'][0]['content'])
        self.assertIn('壁炉对面', raids['printedAcquisitionConditions'])
        self.assertNotIn('DC20', raids['printedAcquisitionConditions'])  # belongs to the hidden door
        self.assertIn('本层平面图', orders['printedAcquisitionConditions'])
        self.assertIn('DC15', orders['printedAcquisitionConditions'])
        self.assertIn('搜索木堆直接发现', orders['printedAcquisitionConditions'])
        self.assertIn('霜巨人冰川裂谷位置', rift['objects'][0]['content'])
        self.assertIn('幻象', rift['printedAcquisitionConditions'])
        self.assertIn('坑陷', rift['printedAcquisitionConditions'])
        self.assertIn('项目目标解释', rift['uncertainties'][0])
        for record in (raids, rift, orders):
            self.assertEqual(record['stageRelation'], 'hill-current-region')
            self.assertIsNone(record['acquired'])
            self.assertFalse(record['executionBound'])
        for record in (raids, rift):
            self.assertEqual(record['objects'][0]['physicalCount'], 1)
        # The opening Steading-location map is already supplied by a different
        # source clause; it is not a duplicate acquisition of any room map.
        opening = next(r for r in self.catalogue['openingResourceReview'] if r['card'] == '3A')
        self.assertTrue(any('Steading' in text and '地图' in text for text in opening['explicitResources']))

    def test_tables_and_intro_markets_are_discovered_without_roll_substring(self):
        ids = {(r['card'], r['pointer']) for r in self.receipt['tableReferenceDiscovery']}
        self.assertEqual(sum(card == '4A' for card, _ in ids), 3)
        self.assertTrue(any(card == '3A' and '/entries/9/entries/16/' in pointer for card, pointer in ids))
        mock = {'adventureData': [{'data': [{'entries': ['scrolls and magic items']},
                                         {'entries': ['roll on Magic Item Table B']}]}]}
        self.assertEqual(len(discover_table_refs(mock, 1)), 1)

    def test_heroic_equipment_is_an_exclusive_printed_choice(self):
        options = self.records['grant:tofw-heroic']['objects'][0]
        self.assertEqual(options['chooseExactly'], 1)
        self.assertEqual(options['itemBook'], 'DMG')
        self.assertTrue(options['requiresDmApproval'])
        self.assertEqual([x['quantity'] for x in options['alternatives']], [1, 2, 4])
        self.assertEqual(self.records['grant:tofw-initial']['objects'][0]['gp'], 250)

    def test_vault_reward_is_one_party_item_delivered_after_success(self):
        for card, rarity in [('1c', 'uncommon'), ('2b', 'rare')]:
            row = self.records[f'grant:kftgv-{card}-completion']
            self.assertEqual(row['stageRelation'], 'after-objective-next-day')
            self.assertEqual(row['objects'][0]['per'], 'party')
            self.assertEqual((row['objects'][0]['physicalCount'], row['objects'][0]['rarity']), (1, rarity))

    def test_source_boundary_refuses_traversal(self):
        source = Sources(SOURCE_ROOT, self.catalogue['sourceCommit'])
        for path in ('/etc/passwd', '5etools-src/data/../../private.json', '../5etools-src/data/items.json'):
            with self.assertRaises(ValueError):
                source.read(path)

    def test_level_restoration_is_not_a_spellbook_rewrite(self):
        restoration = self.catalogue['characterRestorationBoundaries'][0]
        self.assertEqual([row['kind'] for row in restoration['separatePrintedEffects']],
                         ['character-identity-choice', 'level-and-memory', 'returned-magic-equipment'])
        self.assertTrue(any('未给' in text and '丢失' in text for text in restoration['unknown']))
        self.assertIn('固定物种', restoration['projectBoundary'])
        old_glitch = self.catalogue['characterRestorationBoundaries'][1]
        self.assertIn('恢复之后', old_glitch['scope'])
        self.assertFalse(restoration['executionBound'])

    def test_magic_books_are_not_automatically_populated(self):
        self.assertEqual(self.records['lexical:2E:5']['objects'][3]['kind'], 'blank-magic-spellbook')
        self.assertIsNone(self.records['lexical:3C:5']['objects'][0]['includedSpells'])
        full = self.records['lexical:4D:3']['objects'][0]
        self.assertEqual(full['physicalCount'], 9)
        self.assertIn('原 PHB', full['contentsRule'])
        self.assertIn('扩展', full['contentsRule'])


if __name__ == '__main__':
    unittest.main()
