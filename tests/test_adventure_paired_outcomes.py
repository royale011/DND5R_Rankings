"""A paired comparison needs the same trials and the same declared unit."""
import unittest
from copy import deepcopy
from itertools import product

from strength.adventure.paired_outcomes import compare


class MatchedObservations(unittest.TestCase):
    def test_exact_bounds_against_all_completions_of_two_pairs(self):
        for values in product((True, False, None), repeat=4):
            expected=[c+d-a-b for a,b,c,d in product(*[
                (0,1) if x is None else (int(x),) for x in values])]
            row=compare(enumerate(values[:2]),enumerate(values[2:]))
            self.assertEqual((row['delta_low'],row['delta_high']),(min(expected),max(expected)))
            self.assertEqual(row['paired']+row['missing_before']+row['missing_after']+row['missing_both'],2)

    def test_extremes(self):
        before = [(1,True), (2,True), (3,False), (4,False)]
        after = [(4,False), (3,True), (2,True), (1,False)]
        self.assertEqual(compare(before,after),dict(total=4,paired=4,gains=1,losses=1,
            both_yes=1,both_no=1,missing_before=0,missing_after=0,missing_both=0,
            delta_low=0,delta_high=0))
        self.assertEqual(compare([(4,None)],[(4,False)])['delta_high'],0)
        self.assertEqual(compare([(4,True)],[(4,None)])['delta_low'],-1)

    def test_unknowns_are_not_losses_or_whole_task_scores(self):
        a=[(1,None),(2,None),(3,None),(4,True),(5,False),(6,False)]
        b=[(1,True),(2,False),(3,None),(4,None),(5,None),(6,True)]
        original=deepcopy((a,b))
        self.assertEqual(compare(iter(a),iter(b)),dict(total=6,paired=1,gains=1,losses=0,
            both_yes=0,both_no=0,missing_before=2,missing_after=2,missing_both=1,
            delta_low=-2,delta_high=4))
        self.assertEqual((a,b),original)
        self.assertEqual(compare(b,a)['delta_high'],2)

    def test_reject_changed_or_invalid_seeds_and_non_boolean_results(self):
        valid=[(4,None)]
        for bad in [None,[],[(3,False)],[(4,False),(4,True)],[(4,0)],[(4,1.0)],[(4,[])],
                    [(True,None)],[(2**32,True)],[(-1,True)],[(4,'unknown')],[(4,False,True)]]:
            with self.subTest(row=bad),self.assertRaises(ValueError):
                compare(bad,valid)
        with self.assertRaises(ValueError):
            compare([],[])
        with self.assertRaises(ValueError):
            compare([(0,True),(0,True)],[(0,True),(0,True)])
