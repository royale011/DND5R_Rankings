import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from strength.adventure.task_audit import Screen, check_coordinates, delivery_rows, write_matrix


class TaskAuditTests(unittest.TestCase):
    def test_high_delivery_does_not_change_score(self):
        s=Screen()
        s.add(1.,'legal bypass',7,.95);s.add(.4,'ordinary route',7,.95)
        r=s.result()
        self.assertEqual(r['mean_of_reported_observations'],.7)
        self.assertEqual(r['high_examples'],[{'identity':'legal bypass','value':1.}])
        self.assertEqual(r['status'],'requires_explanation')
        self.assertNotIn('adjusted_score',r)

    def test_missing_or_invalid_evidence_is_not_zero(self):
        self.assertEqual(Screen().result(),{'observations':0,'status':'unmeasured'})
        for value in (math.nan,math.inf,1.1,-.1,True,None):
            with self.assertRaises(ValueError):Screen().add(value,'subject',1,.95)
        with self.assertRaises(ValueError):list(delivery_rows({'days':[],'fields':[],'controlled':{}}))

    def test_party_operator_and_auxiliary_units_are_distinct(self):
        c={'source':4,'panel':[[.2]*4 for _ in range(11)],'ward':[[.3,500] for _ in range(16)],'alarm':[.4]*24,'civil':[.5]*6}
        d=dict(di=5,team=1,rep=0,source=2,**{k:.6 for k in ('success','combat','civil','primary_rate','secondary_rate','both_rate')})
        f=dict(job=10,branch=1,locked=0,a=.8,b=.9,source=3)
        rows=list(delivery_rows({'days':[d],'fields':[f],'controlled':c}))
        self.assertEqual(len(rows),6+2+44+8+12+6)
        self.assertEqual(rows[0][1],'party=1;batch=0;metric=success')
        self.assertEqual(rows[6],('field.10.1','operator;locked=0;batch=a',.8,3))
        self.assertFalse(any(r[2]==500 for r in rows))

    def test_batches_have_to_cover_the_actual_tier_without_duplicates(self):
        days=[dict(di=i,team=t,rep=r,lv=5) for i in range(5,10) for t in (0,1) for r in (0,1)]
        fields=[dict(job=i,branch=b,locked=k,lv=5) for i in range(17) for b in (0,1)
                for k in range(2 if i<6 else 1)]
        check_coordinates(dict(days=days,fields=fields),5)
        for d,f in ((days[:-1],fields),(days,fields[1:]),(days[:-1]+days[:1],fields),
                    (days,[*fields[:-1],dict(fields[-1],lv=6)])):
            with self.assertRaises(ValueError):
                check_coordinates(dict(days=d,fields=f),5)

    def test_matrix_does_not_treat_arms_as_additional_days(self):
        def row(group, rep, value, metric='success'):
            screen=Screen()
            screen.add(value, 'Wizard', 3, .95)
            return dict(tier=2,level=6,task='day.5',environment='standard',label='巨人',
                        condition=f'party={group};batch={rep};metric={metric}',**screen.result())
        data=dict(high_threshold=.95,screening_complete=True,missing=[],
                  cases=[row(0,0,1),row(0,1,.2),row(0,1,1,'combat'),row(1,0,0),row(1,1,0)])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.csv'
            write_matrix(data,path)
            with path.open(encoding='utf8') as f:
                mixed,saturated=list(csv.DictReader(f))
            self.assertEqual((mixed['cells'],mixed['high_mean_cells'],mixed['lowest_mean']),('2','1','0.2'))
            self.assertEqual(saturated['zero_cells'],'2')
            with self.assertRaises(ValueError):
                write_matrix(dict(data,screening_complete=False),path)


if __name__=='__main__':unittest.main()
