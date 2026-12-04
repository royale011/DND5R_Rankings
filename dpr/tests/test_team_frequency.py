import unittest

from dpr.resource_matrix.model import LANES,targets
from dpr.resource_matrix.subclasses.team_frequency import LEVEL,support_mix,windows


class TeamSupportWindows(unittest.TestCase):
    sample={"ac":16,"saves":{"dex":2,"str":4,"con":3,"wis":2},"athletics":4}

    def test_first_turn_timing_against_the_same_fifth_level_target(self):
        expected={"shining":.42,"faerie":.30,"entangle":.5*(.5-.25/6),"web":.075,"grave":.5}
        for method,p in expected.items():
            mask=windows(method,5,"ranged_burst",self.sample)
            self.assertAlmostEqual(sum(w for w,turns in mask if 0 in turns),p)

    def test_probability_and_level_limits(self):
        for level in (1,3,5,9,17,20):
            for lane in LANES:
                t=targets()[level,lane]
                for variant in ("base","scarce","rich"):
                    mix=support_mix(level,lane,t,variant)
                    self.assertAlmostEqual(sum(mix.values()),1)
                    self.assertTrue(all(v>=0 and (k=="conventional" or level>=LEVEL[k])
                                        for k,v in mix.items()))
                    self.assertNotIn("stun_next",mix)
                for method in LEVEL:
                    masks=windows(method,level,lane,t)
                    self.assertAlmostEqual(sum(p for p,_ in masks),1)
                    self.assertTrue(all(p>=0 and all(i in (0,1,2) for i in m) for p,m in masks))
                    if method in ("guiding","grave","stun","stun_next"):
                        self.assertTrue(all(len(m)<=1 for _,m in masks))

    def test_hold_person_species_legendary_resistance_and_stun_immunity(self):
        t=dict(self.sample,type="dragon")
        self.assertEqual(windows("hold",5,"close_burst",t),((1.,()),))
        def succeeds(method,t):
            return sum(p for p,m in windows(method,11,"ranged_burst",t) if m)
        self.assertLess(succeeds("hold",dict(t,lr=3)),succeeds("hold",t))
        immune=dict(t,conditionImmune=["stunned"])
        self.assertEqual(succeeds("stun",immune),0)
        self.assertGreater(succeeds("stun_next",immune),0)
