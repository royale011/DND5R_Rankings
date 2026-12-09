import math
import unittest
from strength.adventure.task_audit import Screen, delivery_rows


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
        d=dict(di=5,team=1,source=2,**{k:.6 for k in ('success','combat','civil','primary_rate','secondary_rate','both_rate')})
        f=dict(job=10,branch=1,locked=0,a=.8,b=.9,source=3)
        rows=list(delivery_rows({'days':[d],'fields':[f],'controlled':c}))
        self.assertEqual(len(rows),6+2+44+8+12+6)
        self.assertTrue(rows[0][1].startswith('party=1;'))
        self.assertEqual(rows[6],('field.10.1','operator;locked=0;batch=a',.8,3))
        self.assertFalse(any(r[2]==500 for r in rows))


if __name__=='__main__':unittest.main()
