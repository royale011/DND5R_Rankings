from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from strength.resources.scope_inputs import verified_decisions
from strength.reviews.publication import check_retirements
from tools.rebuild_official_review_checklist import REVIEW_SUCCESSIONS, Row, cleanup_rows, superseded_checklist_row


class SupersededReviewTests(unittest.TestCase):
    def test_retirement_is_by_printing_and_checks_both_theurgy_source_names(self):
        for key,(successor,rel) in REVIEW_SUCCESSIONS.items():
            if not rel:continue
            parts=key.split('/')
            if parts[1]=='Theurgy':
                name='Wizard - Theurgy - '+parts[2]
                sources=('UAWizardRevisited + '+parts[-1], 'UAWarlockAndWizard + '+parts[-1])
            else:
                name=' - '.join(parts[:2])
                sources=(parts[-1],)
            for src in sources:
                old=Row('- [x]',name,'旧稿',src,'','overall-v1.0')
                with self.subTest(key=key,src=src):
                    self.assertEqual(superseded_checklist_row(old)[0],successor)
                    rows,_=cleanup_rows([old],{})
                    self.assertNotIn(old,rows)
        for name,src in [('Wizard - Theurgy - Knowledge Domain','UAWarlockAndWizard + PSA'),
                         ('Cleric - Knowledge Domain','PSA')]:
            self.assertIsNotNone(superseded_checklist_row(Row('- [ ]',name,'',src)))
        for name,src in [('Monk - Tattooed Warrior','XUA2025ArcaneUpdates'),('Warlock - Hexblade Patron','XUA2025ArcaneSubclasses'),
                         ('Barbarian - Path of the Storm Herald','XUA2025SubclassesUpdate'),('Monk - Warrior of the Mystic Arts','AU'),
                         ('Wizard - Theurgy - Arcana Domain','UAWizardRevisited + AU'),('Wizard - Theurgy - City Domain (UA)','UAWizardRevisited + UAModernMagic')]:
            self.assertIsNone(superseded_checklist_row(Row('- [ ]',name,'',src)))

    def test_verifier_catches_a_loose_file_even_when_it_is_not_ranked(self):
        key='Wizard/School of Transmutation/PHB';new,rel=REVIEW_SUCCESSIONS[key]
        with TemporaryDirectory() as tmp:
            root=Path(tmp);check_retirements(root,{new},set())
            with self.assertRaises(ValueError):check_retirements(root,{key},set())
            with self.assertRaises(ValueError):check_retirements(root,{new},{rel})
            old=root/rel;old.parent.mkdir(parents=True);old.write_text('# old',encoding='utf8')
            with self.assertRaises(ValueError):check_retirements(root,{new},set())

    def test_explicit_new_admission_cannot_reintroduce_old_printing_but_history_is_valid(self):
        key='Fighter/Arcane Archer/XGE'
        old=[{'身份':key,'来源':'XGE','许可册':'XGE'}]
        decisions=[dict(identity=key,source='XGE',licensed_book='XGE',status='included',authority='wotc_official',reason='test',evidence='test')]
        with self.assertRaisesRegex(ValueError,'superseded printing'):verified_decisions(old,decisions)
        decisions[0]['status']='historical'
        self.assertEqual(verified_decisions(old,decisions)[0]['historical'],1)
