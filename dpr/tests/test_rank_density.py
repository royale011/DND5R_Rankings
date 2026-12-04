import unittest

from dpr.rank_density import Point, Population, exceptional_far_area, gap_options
from dpr.resource_matrix.rank_bands import grade


def point(value, *, who='角色', cls='职业', error=.04):
    return Point(who, '官方子职', cls, 4, '远程范围', value, error)


class RankDensityChecks(unittest.TestCase):
    def test_sample_spacing_and_threshold_use_unrounded_values(self):
        pop=Population([point(v) for v in (29.38,29.93,29.99,30.01,30.08,30.2)],1.,.025)
        candidates=list(gap_options([pop],30,29,31))
        self.assertTrue(candidates)
        self.assertFalse(any(a==29.99 and b==30.01 for _,a,b in candidates))
        self.assertEqual([grade('close_sustained',v,4) for v in (29.99,30.01)],['S+','S+'])

    def test_inherited_subclasses_are_still_counted_in_the_published_distribution(self):
        pop=Population([point(21,who='甲'),point(21,who='乙',error=.06),point(21,cls='另一职业')],1.,.025)
        self.assertEqual(len(pop.x),3)
        self.assertEqual(len(pop.units),2)
        self.assertEqual(pop.exposures(21.05),(1,1))

    def test_far_area_exception_requires_measured_scores_in_both_halves(self):
        ranked=Population([point(v) for v in (29.71,35.963889,40.409256,45.35869,49.1)],1.,.025)
        self.assertEqual(exceptional_far_area(ranked),38.19)
        self.assertIsNone(exceptional_far_area(Population([point(29.71),point(45.36)],1.,.025)))
        self.assertIsNone(exceptional_far_area(Population([point(37.45),point(37.55)],1.,.025)))
