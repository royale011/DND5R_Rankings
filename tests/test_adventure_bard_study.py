"""Source-backed trajectory audit, with focused Cold executions."""
from copy import deepcopy
import json
import tempfile
import unittest

from strength.adventure import bard_growth, bard_selection, bard_study as study, inputs, party_edition
from strength.adventure.live_pilot import tree


LOW, CONTROL, FEAT = ('low_coverage', 'control_shared_support', 'adept_at8_coverage')


def cold(work, requested):
    picks = {bard_selection.exact_pick(identity, level): bard_selection.request(identity, level)
             for identity, level in requested}
    out = party_edition.build(work, [*picks, study.preparation_study.READER, study.HIGH_READER], growth_choices=picks)
    return out, json.loads((out/'packet.json').read_bytes())


def live_at(out, packet, identity, level):
    return study.native_reading(out, level, bard_selection.exact_pick(identity, level),
                                study.turn_rules.evidence(out, packet['nativePath']))


class BardStudyRules(unittest.TestCase):
    def test_exact_register_and_admission_not_population(self):
        pins, raw, release, meta = study.sources()
        self.assertEqual(meta['sha256'], study.REGISTER_SHA)
        self.assertEqual(pins['magical-secrets']['pointer'], '/classFeature/39')
        self.assertEqual(raw['Heroes\' Feast|XPHB']['components']['m']['cost'], 100000)
        self.assertEqual(release['AU'].isoformat(), '2026-09-15')
        # Fails before creating a native edition.
        with tempfile.TemporaryDirectory() as work:
            for books, as_of in [(['XPHB'], '2026-12-11'), (['XPHB','AU'], '2026-08-26')]:
                with self.subTest(books=books, as_of=as_of), self.assertRaisesRegex(ValueError, 'unavailable books'):
                    study.study(work, allowed_books=books, as_of=as_of, live=False)

    def test_illegal_retroactive_upgrades_even_with_same_end_list(self):
        original = bard_selection.request(LOW, 20)
        select = bard_growth.select_base(inputs.produce('Bard',20),0,0)
        # Same final Shield, but before the actual Secrets feature exists.
        bad = deepcopy(original)
        bad['growth'][8]['replace'] = bad['growth'][9]['replace']
        bad['growth'][9]['replace'] = []
        with self.assertRaisesRegex(ValueError, 'Magical Secrets'):
            select(**bad)
        # Same final Heal and Prayer, but the 20th-level slot ceiling cannot
        # authorize a sixth-rank tenth-level acquisition.
        bad = deepcopy(original)
        bad['growth'][9]['add'][0], bad['growth'][14]['replace'][0]['add'] = (
            bad['growth'][14]['replace'][0]['add'], bad['growth'][9]['add'][0])
        with self.assertRaisesRegex(ValueError, r'not an eligible level1\+ spell at Bard level 10'):
            select(**bad)
        bad = deepcopy(original)
        bad['growth'][13]['add'] = ['Greater Invisibility|XPHB']
        with self.assertRaisesRegex(ValueError, 'requires exactly 0'):
            select(**bad)
        self.assertEqual(bard_selection.request(LOW, 20), original)

    def test_trajectory_prefix_feat_and_alternatives(self):
        # Includes the actual feat onset boundary, an event with no additions,
        # and the separate level-20 grant. No local simulation for these rows.
        levels = (8,9,10,13,14,19,20)
        with tempfile.TemporaryDirectory() as work:
            out, packet = cold(work, [(FEAT,l) for l in levels])
            before = tree(out)
            pins, *_ = study.sources()
            sels = {l:packet['selections'][bard_selection.exact_pick(FEAT,l)] for l in levels}
            books = ['XPHB','AU']
            reports = {l:study.level_row(sels[l],sels[l-1],packet['world'],pins,books) for l in (9,10,14,20)}
            damaged = deepcopy(sels[20])
            grants = damaged['access']['featureEvidence']
            del grants[next(k for k in grants if damaged['access']['grantBasis'][k]=='bard-words-of-creation')]
            with self.assertRaisesRegex(ValueError,'incomplete Words of Creation'):
                study.independent(damaged,pins,books)
            self.assertEqual(tree(out), before)
            modified = deepcopy(sels[10]); modified['sourcePacket']['journal'][8]['after'].reverse()
            with self.assertRaisesRegex(ValueError, 'retroactively edited growth prefix'):
                study.level_row(modified,sels[9],packet['world'],pins,books)
        nine, ten, fourteen, twenty = (reports[l] for l in (9,10,14,20))
        self.assertEqual(nine['independentAdded'], ['Wall of Force|XPHB'])
        self.assertEqual(nine['offListLowOrdinary'], [])
        self.assertIn('Bless|XPHB', nine['alternatives']['rejectedByProjection'])
        self.assertEqual(set(ten['offListLowOrdinary']), {'Prayer of Healing|XPHB','Shield|XPHB'})
        new = ten['alternatives']['lanes']['new']
        self.assertEqual(new['displaces'], 'Prayer of Healing|XPHB')
        options = {o['uid']:o for o in new['options']}
        self.assertEqual(options['Aid|XPHB']['selectionRule'], 'Spellcasting')
        self.assertEqual(options['Bless|XPHB']['selectionRule'], 'Magical Secrets')
        self.assertTrue(options['Wall of Force|XPHB']['alreadyAlwaysPrepared'])
        self.assertIn('Telekinesis|XPHB', options)
        self.assertIn('Heal|XPHB', ten['alternatives']['rejectedByProjection'])
        self.assertEqual(fourteen['removed'], ['Invisibility|XPHB'])
        self.assertNotIn('new', fourteen['alternatives']['lanes'])
        swap = fourteen['alternatives']['lanes']['replacement']
        self.assertEqual(swap['keepInstead'], 'Invisibility|XPHB')
        self.assertIn('Globe of Invulnerability|XPHB', {o['uid'] for o in swap['options']})
        self.assertEqual(len(twenty['ordinary']),22)
        self.assertEqual(twenty['independentAdded'], ['Power Word Heal|XPHB','Power Word Kill|XPHB'])
        self.assertTrue(all(x['payment']=='unbound' and x['effect']=='unbound' for x in twenty['wordsOfCreation']))


class BardStudyLive(unittest.TestCase):
    def test_live_11_actual_prayer_and_absence_on_other_branch(self):
        # The standard parent pick is identical for these two different growth
        # histories, so they have separate immutable native editions.
        for identity in (LOW, CONTROL):
            with self.subTest(identity=identity), tempfile.TemporaryDirectory() as work:
                out, packet = cold(work, [(identity,11)])
                before = tree(out)
                result = live_at(out,packet,identity,11)
                self.assertEqual(tree(out),before)
            respite, interrupted = result['cases']
            window = respite['window']
            self.assertIn(['serviceClaim','recovery'],window['known'])
            self.assertEqual(window['completed'],'long-rest')
            self.assertEqual(window['added'],[])
            self.assertIsNone(interrupted['window']['completed'])
            first, retry = (row for row in respite['services'] if row['goal']=='recovery')
            if identity==CONTROL:
                self.assertEqual(first['status'],'not-prepared')
                self.assertIsNone(first['payment'])
                self.assertEqual(first['before'],first['after'])
            else:
                self.assertEqual(first['payment']['rank'], 2)
                self.assertEqual(first['payment']['rule'], 'Magical Secrets')
                self.assertEqual(first['end']-first['at'],600)
                self.assertEqual(len(first['casting']['turns']),100)
                self.assertGreater(first['after']['reader']['hp'],first['before']['reader']['hp'])
                self.assertEqual(retry['status'],'no-eligible-target')
                self.assertEqual(sum(first['slotsBefore'])-sum(first['slotsAfter']),1)

    def test_live_14_and_17_real_transfer_heal_and_wish_payment(self):
        with tempfile.TemporaryDirectory() as work:
            out, packet = cold(work, [(FEAT,14),(FEAT,17),(CONTROL,17)])
            before = tree(out)
            fourteen = live_at(out,packet,FEAT,14)
            direct = live_at(out,packet,FEAT,17)
            copied = live_at(out,packet,CONTROL,17)
            self.assertEqual(tree(out),before)
        for result in (fourteen,direct,copied):
            for row in result['cases']:
                self.assertEqual(row['beforeKnowledge'],[])
                self.assertEqual(row['observation']['status'],'resolved')
                self.assertLessEqual(row['observation']['at'],row['window']['started'])
                self.assertEqual(row['window']['recovery'],'Actor.rest')
                self.assertIn('no reviewed preparation window',row['window']['rejectedSwap'])
                self.assertEqual(row['window']['preparedAfter'],result['initial']['prepared'])
                first_before=row['window']['slotsBefore'][0]
                self.assertEqual(row['window']['slotsAfter'][0]-first_before,int(row['window']['kind']=='long-rest'))
        for row, spell, rank, channel in zip(fourteen['cases'],('Misty Step','Dimension Door'),(2,4),('bonus','main'),strict=True):
            resp=row['response']
            self.assertEqual((resp['payment']['spell'],resp['payment']['rank'],resp['payment']['channel']),(spell,rank,channel))
            self.assertEqual(resp['after']['position'],'ledge')
            self.assertEqual(resp['after']['patientAt'],'camp')
        self.assertIsNone(copied['cases'][0]['response']['payment'])
        self.assertEqual(copied['cases'][0]['response']['before'],copied['cases'][0]['response']['after'])
        for report,rank,route in ((direct,6,'slot'),(copied,9,'wish')):
            resp = report['cases'][1]['response']
            self.assertEqual((resp['payment']['spell'],resp['payment']['rank'],resp['payment']['route']),('Heal',rank,route))
            self.assertEqual(resp['after']['patientHP']-resp['before']['patientHP'],70)
            self.assertEqual(resp['before']['slots'][rank-1]-resp['after']['slots'][rank-1],1)
        self.assertEqual(direct['cases'][1]['response']['otherOffered'],[{'spell':'Heal','route':'wish','rank':9}])


if __name__ == '__main__':
    unittest.main()
