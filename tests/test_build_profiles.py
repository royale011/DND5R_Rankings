"""Current named roster, group weights, issued history and the generated turn rules."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength import build_careers, build_scope
from strength.adventure import portfolio,portfolio_scan,roster_review,study_sources
from strength.formal_measures import minimum_folder
from strength.reviews.original import INPUTS, source_path
from strength.storage import ROOT, PUBLIC


class RosterTests(unittest.TestCase):
    def test_eligibility_follows_class_levels(self):
        test=build_scope.classify
        self.assertTrue(test("test","default",["Fighter"]*18+["Wizard"]*2,{"Fighter":"Champion"}).eligible)
        self.assertFalse(test("test","default",["Fighter"]*17+["Wizard"]*3,{"Fighter":"Champion"}).eligible)
        self.assertFalse(test("test","default",["Fighter"]*20,{"Fighter":"Champion"}).eligible)
        with self.assertRaises(ValueError):
            test("test","default",["Fighter"]*19,{})

    def test_public_sources_retained_without_scoring_undefined_characters(self):
        source=build_scope.catalog()
        current=build_scope.admitted(source)
        self.assertEqual(Counter(r.eligible for r in source.values()),{True:10,False:6})
        self.assertEqual({k for k,v in source},set(json.loads((INPUTS/'sources.json').read_bytes())))
        self.assertEqual(len({source_path(k) for k,v in source}),15)
        archive=roster_review.study_publication()
        live=json.loads((PUBLIC/'formal-publication.json').read_bytes())
        self.assertEqual(set(archive['verified_files'])-set(live['verified_files']),{k for k,v in set(source)-set(current)})
        self.assertEqual(set((ROOT/'Rankings/构筑').glob('*.md')),
            {ROOT/'Rankings/构筑/README.md'}|{ROOT/live['verified_files'][k] for k,v in current})
        folder=minimum_folder()
        a,b=build_careers.load(folder)
        c,d=build_careers.load(folder,archive=True)
        self.assertEqual((len(a.subjects),len(b)),(10,40))
        self.assertEqual((len(c.subjects),len(d)),(16,64))
        self.assertEqual(b,{k:d[k]for k in d if k[0]in a.by_key})
        self.assertEqual(set(a.by_key),{r.key for r in current.values()})
        self.assertEqual({k for k,v in current},set(build_careers.first_multiclass(folder)))

    def test_survival_archive_binds_both_the_recorded_plan_and_current_readers(self):
        doc=json.loads((ROOT/'docs/work-notes/adventure-policy-evidence/survival-screen-20261214/summary.json').read_bytes())
        current=study_sources.verify_programs(doc,'programs')
        self.assertNotEqual(doc['programs']['survival_trials.py'],current['survival_trials.py'])
        self.assertEqual(doc['programs']['survival_score.py'],current['survival_score.py'])
        for bad in ({**doc,'plan':'0'*64},{**doc,'rankEligible':True}):
            with self.assertRaises(ValueError):study_sources.verify_programs(bad,'programs')

    def test_source_migration_does_not_admit_tampered_data(self):
        doc=json.loads((ROOT/'docs/work-notes/adventure-policy-evidence/decisions-20261213/decision.json').read_bytes())
        study_sources.verify_programs(doc,"code")
        with self.assertRaises(ValueError):
            study_sources.verify_programs({**doc,"rankingEligible":True},"code")
        doc['code']['field_profiles.py']='0'*64
        with self.assertRaises(ValueError):
            study_sources.verify_programs(doc,"code")


class PortfolioTests(unittest.TestCase):
    def test_new_gear_is_a_condition_not_a_second_vote(self):
        f=portfolio.Finish
        left=f('bow','bow A','ordinary',3)
        right=f('blade','blade A','ordinary',5)
        extra=f('bow','bow B','ordinary',1)
        self.assertEqual(portfolio.score([left,right,extra,left]),(3.5,{'bow':2,'blade':5}))
        self.assertEqual(portfolio.score([left,right,extra],style_shares={'bow':.75,'blade':.25})[0],2.75)
        for x in [replace(left,value=0),replace(left,style='second vote'),replace(extra,condition='bonus inventory')]:
            with self.assertRaises(ValueError):portfolio.score([left,right,x])
        with self.assertRaises(ValueError):
            portfolio.score([left,right],style_shares={'bow':.4})
        with self.assertRaises(ValueError):
            portfolio.paired([('a',n,1)for n in range(1,20)],['a'])

    def test_projection_duplicates_preserve_mass_and_free_is_separate(self):
        p={'known':['Healing Word'],'free':['Healing Word'],'gear':['kit']}
        other={**p,'free':[]}
        z=portfolio_scan.measure([(.3,[p]),(.2,[p,p]),(.5,[other])])[2]
        y=portfolio_scan.measure([(.5,[p]),(.5,[other])])[2]
        self.assertEqual((len(z['spells']),len(z['prepared'])),(2,1))
        self.assertEqual(portfolio_scan.delta(z['joint'],y['joint']),0)
        with self.assertRaises(ValueError):
            portfolio_scan.measure([(.5,[p])])

    def test_materialized_party(self):
        # The cold vocabulary imports its own source modules. Keep them out
        # of the general test runner, particularly on Windows.
        with tempfile.TemporaryDirectory(prefix='career-') as work:
            subprocess.run([sys.executable,'-B','-m','strength.adventure.career_probe',work],
                           cwd=ROOT,check=True,timeout=240)
