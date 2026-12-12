import unittest
from strength.adventure.controlled_reassessment import classify,terminal,requests,verify_requests,digest
from strength.adventure.controlled_recheck import build
from strength.adventure.live_pilot import ROOT


class ReassessmentContract(unittest.TestCase):
    def test_observed_does_not_claim_full_coverage(self):
        partial=classify('0.3','incomplete',True,'performed','other routes')
        self.assertEqual((partial['observation'],partial['coverage']),('partial_yes','partial'))
        self.assertFalse(partial['rankingEligible'])
        no_route=classify('1.2','incomplete',False,'no-route','not all remedies')
        self.assertEqual(no_route['observation'],'partial_no')
        self.assertEqual(no_route['attempt'],'no-route')
        self.assertFalse(classify('1.2','incomplete',None,'no-opportunity','not all remedies')['observedOutcome'])
        self.assertEqual(terminal('1.3','incomplete','measurement',None),'measurement')
        for args in [('1.2','incomplete',True,'no-route'),
                     ('2.1','delivered',False,None),('1.3','delivered','measurement',None),
                     ('1.0','not-delivered',None,None),('2.0','incomplete',1,None)]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                terminal(*args)
        with self.assertRaisesRegex(ValueError,'coverage gap'):
            classify('3.1','delivered',True,'performed','unknown condition')

    def test_mismatched_study_or_unverified_edition_refused(self):
        plan=dict(rankingEligible=False,seeds=[1],requests=requests([1]))
        with self.assertRaisesRegex(ValueError,'missing trials'):
            list(verify_requests(plan,[]))
        fake=[dict(plan=digest(plan),before=dict(request=req),after=dict(request=dict(req,seed=2)))
              for req in plan['requests']]
        with self.assertRaisesRegex(ValueError,'different source'):
            list(verify_requests(plan,fake))
        with self.assertRaisesRegex(ValueError,'distinct'):
            build(ROOT,selected=('6.1','6.1'))
        with self.assertRaisesRegex(ValueError,'distinct'):
            build(ROOT,selected=('999.1',))
        with self.assertRaisesRegex(ValueError,'external'):
            build(ROOT)
