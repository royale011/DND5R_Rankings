import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from strength.adventure.census_report import summarize
from strength.adventure.source_census import encoded, partitions, stamp


class CensusReceiptTests(unittest.TestCase):
    def make(self, root, grouped):
        root.mkdir()
        cases=[{'identity':'Wizard','level':i} for i in (1,2)]+[{'identity':'Cleric','level':1}]
        plan=dict(scope='source-projection-only',ranking_eligible=False,population='admitted-cold-input-intersection',
                  cases=cases,subjects={'Wizard':{},'Cleric':{}},excluded=[],resource_index={},source_census_sha256='fixture',
                  stock=0,window=0,paid=False,variant='same')
        if grouped:
            plan['process_scope']='one-identity'
        receipts=[]
        for key,batch in partitions(cases,grouped):
            r=dict(key=key,exitcode=0,timed_out=False,error=None)
            if grouped:
                r['case_keys']=[stamp(c) for c in batch]
            receipts.append(r)
        self.assertEqual(len(receipts),2 if grouped else 3)
        report=dict(plan_sha256=stamp(plan),cases=len(cases),source_complete=False,ranking_eligible=False,
                    producer_errors=[],changed_inputs=[],execution=receipts,source_file_hashes={},
                    status_counts={'projected':3,'alternatives:partial':3},gap_counts={'book: unknown':3})
        (root/'plan.json').write_bytes(encoded(plan))
        (root/'report.json').write_bytes(encoded(report))
        (root/'cases').mkdir()
        for c in cases:
            row={**c,'producers':[],'sources':[],'ranking_eligible':False,'status':'projected',
                 'alternatives':[dict(status='partial',gaps=[dict(basis='book',reason='unknown')])]}
            (root/'cases'/(stamp(c)+'.json')).write_bytes(encoded(row))

    def test_grouped_and_independent_must_match_every_selected_case(self):
        with TemporaryDirectory() as temp:
            a,b=Path(temp)/'a',Path(temp)/'b'
            self.make(a,True)
            self.make(b,False)
            summary=summarize(a,b)
            self.assertEqual(len(summary['independentColdMatches']),3)
            self.assertEqual(summary['alternatives'],{'partial':3})
            self.assertFalse(summary['rankingEligible'])
            next((b/'cases').glob('*.json')).write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'inconsistent replay'):
                summarize(a,b)

    def test_missing_worker_or_wrong_totals_are_not_successes(self):
        with TemporaryDirectory() as temp:
            p=Path(temp)/'census'
            self.make(p,True)
            report=json.loads((p/'report.json').read_text())
            for change in ({'execution':report['execution'][:-1]},{'gap_counts':{}},{'source_complete':True}):
                (p/'report.json').write_bytes(encoded({**report,**change}))
                with self.assertRaises(ValueError):
                    summarize(p)
