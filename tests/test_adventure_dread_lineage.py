"""Run the real cold producer in a separate, source-only worker."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from strength.adventure import dread_lineage as dread, inputs, sheet_lineage as sl
from strength.adventure.source_inventory import pointer
from strength.resources import cold_cards
from strength.resources.schema import pack

ROOT = Path(__file__).resolve().parents[1]


class ColdTrace(sl.Witnesses):
    """Capture the input to the production hook, without replaying its logic."""
    def __init__(self, modules):
        super().__init__(dread.IDENTITY, modules)
        self.edits = {}

    def observe(self, frame, event, result):
        args = None
        if event == 'return' and self.steps.get(frame.f_code) == 'fix' and frame in self.pending:
            trail = self.pending[frame]
            history = trail.path['history']
            args = history, json.loads(trail.snapshot), result, trail.sheet
            old = [pack(x) for x in args]
        super().observe(frame, event, result)
        if args:
            if old != [pack(x) for x in args]:
                raise AssertionError('residual check mutated its inputs')
            self.edits[(history['level'], history['mode'])] = deepcopy(args)


def _read_ref(test, ref):
    test.assertEqual(ref['sourceId'], ref['path'] + '#' + ref['pointer'])
    raw = (ROOT / ref['path']).read_bytes()
    test.assertEqual(hashlib.sha256(raw).hexdigest(), ref['sha256'])
    test.assertEqual(ref['visibility'], 'public')
    return pointer(json.loads(raw), ref['pointer']) if ref['path'].endswith('.json') else None


def cold_cases(test):
    key = dread.IDENTITY
    print_records = {}
    with inputs.full_vocabulary() as modules:
        w = ColdTrace(modules)
        # 36 exact level/mode coordinates, including the pre/post option gates,
        # and every packed option generated at each coordinate. Window/stock
        # rotate to exercise immutable nonmagic fields from actual producer rows.
        for lv in range(3, 21):
            args = key, lv, lv % 4, (lv + 1) % 4
            ordinary = cold_cards.options(*args)
            observed = w.produce(cold_cards.options, *args)
            test.assertEqual(ordinary, observed)
            test.assertTrue(observed)
            modes = set()
            for _, opts in observed:
                for row in opts:
                    audit = w.audit(row)
                    test.assertEqual(audit['status'], 'bound', audit['reason'])
                    mode = row['mode']
                    modes.add(mode)
                    sheet = audit['shared']
                    test.assertEqual(sheet['cantrips'], ['Eldritch Blast', 'Minor Illusion'])
                    test.assertEqual(sheet['always'], ['Hex'])
                    test.assertEqual(sheet['free'], ['Hex'])
                    for field in ('book', 'chosen', 'onceSlot', 'expanded'):
                        test.assertEqual(sheet[field], [])
                    test.assertEqual(row['releasable'], [])
                    test.assertEqual(row['prepCapacity'], 0)
                    test.assertEqual(tuple(row['slots']), ())
                    known = {*sheet['cantrips'], 'Hex'}
                    expected_free, expected_mastery = ['Hex'], []
                    deal_name = None
                    if lv >= 6:
                        if mode == '拳套进攻':
                            deal_name = 'Misty Step'
                            expected_free.append(deal_name)
                        else:
                            deal_name = 'Disguise Self'
                            expected_mastery.append(deal_name)
                        known.add(deal_name)
                    test.assertEqual(row['known'], sorted(known))
                    test.assertEqual(row['free'], expected_free)
                    test.assertEqual(row['mastery'], expected_mastery)
                    for path in audit['paths']:
                        receipt = path['residual']
                        test.assertEqual([s['stage'] for s in path['steps']], ['raw', 'fix', 'annotate', 'normalize'])
                        test.assertTrue(path['steps'][1]['copied'])
                        test.assertEqual(path['steps'][1]['after'], receipt['afterSha256'])
                        test.assertEqual(path['steps'][1]['producer'], receipt['fixtureProducer'])
                        test.assertEqual(path['sheetProducer'], receipt['sheetProducer'])
                        test.assertEqual(path['original'], {k: [] for k in sl.COLUMNS})
                        test.assertEqual(path['steps'][-1]['after'], audit['packedSha256'])
                        test.assertEqual(path['steps'][1]['changed'], sorted({'known', 'free', 'publication'} |
                                                                             ({'mastery'} if expected_mastery else set())))
                        test.assertEqual(receipt['blackMagic']['castWithoutSpellSlot'],
                                         {'uses': 1, 'recovery': ['long-rest']})
                        test.assertIs(receipt['blackMagic']['mayUseExistingSpellSlots'], True)
                        test.assertEqual(receipt['blackMagic']['spellcastingAbility'], 'con')
                        test.assertEqual(receipt['blackMagic']['choiceChange'], 'one-same-level-on-level-gain')
                        test.assertEqual(set(receipt['spellRefs']), known)
                        test.assertEqual(set(receipt['spellListRefs']), {*sheet['cantrips'], 'Hex'})
                        for n, ref in receipt['spellRefs'].items():
                            if n not in print_records:
                                print_records[n] = _read_ref(test, ref)
                            test.assertEqual(w.db(key, False)[n], print_records[n])
                            test.assertEqual(print_records[n]['source'], 'XPHB')
                        deal = receipt['dealWithTheDevil']
                        if deal_name:
                            test.assertEqual(deal['spell'], deal_name)
                            test.assertEqual(deal['optionsSelected'], 1)
                            test.assertEqual(deal['choiceChange'], 'finish-long-rest')
                            test.assertNotIn(deal_name, set().union(*(sheet[k] for k in sl.COLUMNS)))
                            test.assertEqual(receipt['unauthenticatedSheetPositions'], [{
                                'spell': deal_name, 'reason': 'no feature-specific rest or mastery position in seven-column sheet'
                            }])
                            test.assertEqual(deal['castWithoutSpellSlot'],
                                             {'uses': 1, 'recovery': ['short-rest', 'long-rest']}
                                             if deal_name == 'Misty Step' else {'limit': 'no-use-limit-stated'})
                        else:
                            test.assertIsNone(deal)
                            test.assertEqual(receipt['unauthenticatedSheetPositions'], [])
            test.assertEqual(modes, set(dread.MODES))
        test.assertEqual(len(w.edits), 36)
        args = w.edits[(6, '拳套进攻')]
        sheet, receipt = dread.reconcile(*args)
        test.assertEqual(json.loads(pack([sheet, receipt])), [sheet, receipt])
        test.assertEqual(_read_ref(test, receipt['printRef'])['version'], '1.0.0')
        test.assertEqual(_read_ref(test, receipt['subjectRef'])['name'], 'Hand of Dread')
        test.assertEqual(_read_ref(test, receipt['classRef'])['name'], 'Pugilist')
        for n, ref in receipt['featureRefs'].items():
            test.assertEqual(_read_ref(test, ref)['name'], n)
        for ref in receipt['spellListRefs'].values():
            test.assertEqual(_read_ref(test, ref), {'name': 'Warlock', 'source': 'XPHB'})
        test.assertEqual(_read_ref(test, receipt['dealOptionRef'])['name'], 'Otherworldly Walk')
        mask = dread.reconcile(*w.edits[(6, '徒手守位')])[1]
        test.assertEqual(_read_ref(test, mask['dealOptionRef'])['name'], 'Mask of Many Faces')
        _read_ref(test, receipt['fixtureProducer'])
        sheet['producer']['sha256'] = 'changed'
        receipt['fixtureDelta']['known'].clear()
        test.assertEqual(dread.reconcile(*args)[1]['fixtureDelta']['known'], args[2]['known'])
        test.assertNotEqual(args[3]['producer']['sha256'], 'changed')

        for bad in (
            {'known': ['Disguise Self', *args[2]['known']]},
            {'known': [*args[2]['known'], 'Misty Step']},
            {'known': list(reversed(args[2]['known']))},
            {'free': ['Hex']},  # delete reviewed cost-channel observation
            {'mastery': ['Misty Step']},
            {'shortBook': ['Hex']}, {'longBook': ['Hex']},
            {'slots': [1]}, {'prepCapacity': True}, {'releasable': ['Hex']},
            {'taskPermissions': ['Misty Step']}, {'ac': args[2]['ac'] + 1},
            {'skills': [98]}, {'paidFeat': 'Magic Initiate'}, {'gear': ['unpaid']},
            {'publication': {**args[2]['publication'], 'residualDread': 1}},
            {'publication': {**args[2]['publication'], 'innateKnown': ['Hex']}},
        ):
            with test.subTest(bad=next(iter(bad))):
                with test.assertRaisesRegex(ValueError, 'exact reviewed magic-and-marker edit'):
                    dread.reconcile(args[0], args[1], {**args[2], **bad}, args[3])
        history, before, after, sheet = args
        for bad in ({'mode': '犬伴进攻'}, {'identity': 'Pugilist/Hand of Dread/SterlingVermin'},
                    {'level': 2}, {'level': 6.0}, {'branchIndex': False}, {'related': True}):
            with test.assertRaises(ValueError):
                dread.reconcile({**history, **bad}, before, after, sheet)
        with test.assertRaisesRegex(ValueError, 'seven-column sheet'):
            dread.reconcile(history, before, after, {**sheet, 'book': ['Hex']})
        with test.assertRaisesRegex(ValueError, 'occupation or prior residual'):
            dread.reconcile(history, {**before, 'known': ['Misty Step']}, after, sheet)
        with test.assertRaisesRegex(ValueError, 'pinned file changed'):
            with patch.dict(dread.PINS, {dread.BOOK: '0' * 64}):
                dread.reconcile(*args)


class DreadLineage(unittest.TestCase):
    def test_cold_residual_events_and_fail_closed(self):
        child = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), 'worker'],
                               cwd=ROOT, env={**os.environ, 'PYTHONPATH': str(ROOT),
                                              'DND5R_SOURCE_ONLY_ROSTER': '1'},
                               capture_output=True, text=True, timeout=112)
        self.assertEqual(child.returncode, 0, child.stderr[-5500:])


if __name__ == '__main__' and sys.argv[1:] == ['worker']:
    cold_cases(unittest.TestCase())
