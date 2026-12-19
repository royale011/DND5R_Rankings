"""Check corrected grants at the actual class-level boundaries."""
import unittest

from strength.adventure import grant_terms as terms


class PrintedTerms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=terms.Decisions()

    def terms(self,key,level,**kw):
        return self.d.terms(key,level,**kw)['corrections']

    def test_table_levels_not_delayed_to_encoded_gates(self):
        self.assertFalse(self.terms(terms.CRIMSON,8))
        self.assertEqual({x['name'] for x in self.terms(terms.CRIMSON,9)},
                         {'Mass Cure Wounds','Field of Reaping'})
        self.assertFalse(self.terms(terms.GRIFFON,6))
        self.assertEqual(len(self.terms(terms.GRIFFON,7)),2)
        self.assertEqual(len(self.terms(terms.GRIFFON,9)),4)
        self.assertEqual(self.terms(terms.GRIFFON,9),self.terms(terms.GRIFFON,17))

    def test_learnt_expanded_and_conditionally_prepared_are_separate(self):
        self.assertEqual(self.terms(terms.PREDATOR,3)[0]['lane'],'list-only')
        self.assertEqual(self.terms(terms.LEADER,17)[0]['lane'],'learned-outside-limit')
        self.assertFalse(self.terms(terms.LEYLINE,20))
        self.assertFalse(self.terms(terms.LEYLINE,6,attuned='Forest'))
        self.assertEqual(self.terms(terms.LEYLINE,7,attuned='Forest')[0]['uid'],
                         'Shape Plants|HumblewoodCampaignSetting')
        self.assertEqual(self.terms(terms.LEYLINE,3,attuned='Grassland')[0]['name'],'Elevated Sight')
        with self.assertRaises(ValueError):
            self.terms(terms.LEYLINE,1,attuned='Grassland')
        with self.assertRaises(ValueError):
            self.terms(terms.CRIMSON,3,attuned='Forest')
        self.assertEqual([r['uid'] for r in self.terms(terms.COVEN,7)],
                         ['Shared Vision|ObojimaTallGrass','Pacify Monster|ObojimaTallGrass'])

    def test_cantrip_and_resistance_cannot_be_chosen_independently(self):
        for key in terms.CHOICE_KEYS:
            self.assertFalse(self.d.terms(key,20)['selected'])
        choices=self.d.terms(terms.SCION,3,chosen={3:'Blade Ward|XPHB'})
        selected=choices['selected'][0]['selected']
        self.assertEqual((selected['deity'],selected['resistance']),('Bhaal','Poison'))
        self.assertFalse(choices['paymentAuthority'])
        with self.assertRaises(ValueError):
            self.d.terms(terms.SINNER,3,chosen={3:'Mysterious Presence|XPHB'})
        self.assertEqual(len(self.d.terms(terms.SINNER,3,chosen={3:'Mysterious Presence|CrookedMoon24'})['selected']),1)
        with self.assertRaises(ValueError):
            self.d.terms(terms.PSIONICS,9,chosen={10:'Scrying|XPHB'})
        selected=self.d.terms(terms.PSIONICS,10,chosen={10:'Scrying|XPHB'})['selected']
        self.assertEqual(selected[0]['lane'],'optional-book-and-once-per-long-rest')
