import unittest
from types import SimpleNamespace

from strength.reviews.adventure_days import DayTables, cards_by_tier, signed_pp
from strength.scoring import Subject


class DayTableTests(unittest.TestCase):
    def test_cancellation_and_small_negative_margins_stay_distinguishable(self):
        self.assertEqual(signed_pp(-5e-14), '0.00')
        self.assertEqual(signed_pp(-.000705295), '-0.0007')
        self.assertEqual(signed_pp(.22583), '+0.23')
        with self.assertRaises(ValueError):
            signed_pp(float('nan'))

    def make_bank(self, *, bad_layout=False, missing_team=False):
        s=Subject(1,'x','x','x','x','甲','X','same','官方','base',6)
        names={'day.'+str(n):c['name'] for n,c in enumerate(cards_by_tier()[2],5)}
        first=tuple((k,'days',.1) for k in names)
        second=tuple(reversed(first))+(('bonus','control',.1),)
        layouts={1:first,2:second}
        if bad_layout:layouts[2]=second[:-2]+(('day.12','days',.1),second[-1])
        mixed=[(1,(1.,2.,3.,4.,5.)),(2,(15.,12.,9.,6.,3.,999.))]
        bard=[(1,(0.,1.,0.,0.,0.)),(2,(0.,0.,0.,1.,0.,999.))]
        vectors={(1,2,0,0):mixed}
        if not missing_team:vectors[1,2,0,1]=bard
        bank=SimpleNamespace(subjects={1:s},layouts=layouts,tier_vectors=vectors)
        return s,bank,names

    def test_stage_with_two_layouts_uses_each_signed_level_fraction_once(self):
        s,bank,labels=self.make_bank()
        days=DayTables(bank,{},None,labels)
        result=SimpleNamespace(subject=s,tier=2,levels=2)
        end=SimpleNamespace(environment='standard',contributions={'days':3.1})
        self.assertEqual(days.readings(result,end), ((4.,0.),(8.,2.),(12.,0.),(16.,0.),(20.,0.)))
        result.levels=6
        with self.assertRaises(ValueError):
            DayTables(bank,{},None,labels).readings(result,end)

    def test_unmeasured_side_or_wrong_task_cannot_be_published(self):
        s,b,labels=self.make_bank(bad_layout=True)
        with self.assertRaises(ValueError):DayTables(b,{},None,labels)
        s,b,labels=self.make_bank(missing_team=True)
        result=SimpleNamespace(subject=s,tier=2,levels=2)
        with self.assertRaises(ValueError):
            DayTables(b,{},None,labels).readings(result,SimpleNamespace(environment='standard',contributions={'days':3.1}))


if __name__=='__main__':unittest.main()
