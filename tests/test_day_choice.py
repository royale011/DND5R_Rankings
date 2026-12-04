import json
from pathlib import Path
import unittest

from strength.reviews.day_choice import _GOALS, choice_note


ALL_CARDS = json.loads((Path(__file__).resolve().parents[1] / 'docs/work-notes/tier-adventure-days/cards.json').read_bytes())['cards']
CARDS = ALL_CARDS[5:10]


class AdventureChoiceTests(unittest.TestCase):
    def test_every_current_tier_uses_the_scored_card_objectives(self):
        self.assertEqual(set(_GOALS), {c['name'] for c in ALL_CARDS})

    def test_same_shelf_real_t2_matchup_changes_with_the_objective(self):
        # Observed standard rows from the worked example; rounding here does not
        # materially affect which two contrasts should be discussed.
        knight = [(16.49,15.12),(43.21,19.52),(20.94,.78),(9.64,15.62),(38.83,6.74)]
        berserker = [(25.99,22.74),(46.44,20.43),(.45,0),(4.54,5.94),(45.25,8.02)]
        a = choice_note(CARDS, knight, peer=berserker, peer_name='狂战士道途')
        b = choice_note(CARDS, berserker, peer=knight, peer_name='奥法骑士')
        self.assertLess(a.index('查证旧事'), a.index('守住遗物'))
        self.assertLess(b.index('守住遗物'), b.index('查证旧事'))
        self.assertIn('狂战士道途', a)
        self.assertIn('奥法骑士', b)
        self.assertNotRegex(a+b,r'\d')

    def test_choice_can_depend_on_which_team_needs_a_seat(self):
        prior = [(20,20)]*5
        after = prior.copy()
        after[3] = (28,12)
        why = choice_note(CARDS, after, peer=prior, peer_name='同书本职', peer_is_base=True)
        self.assertIn('风向标',why)
        self.assertLess(why.index('混合队'),why.index('固定诗人队'))
        after[3] = (12,28)
        why = choice_note(CARDS, after, peer=prior, peer_name='同书本职', peer_is_base=True)
        self.assertLess(why.index('固定诗人队'),why.index('混合队'))

    def test_no_peer_uses_party_opportunities_without_guessing_absolute_completion(self):
        after = [(5,5)]*5
        after[2] = (22,.1)
        why = choice_note(CARDS,after)
        self.assertIn('查证旧事',why)
        self.assertLess(why.index('混合队'),why.index('固定诗人队'))
        self.assertIn('普通替补接近',why)
        self.assertNotIn('满分',why)

    def test_matching_parent_and_small_sample_differences_are_distinct(self):
        even = [(14,2)]*5
        same = choice_note(CARDS, even, peer=even, peer_name='战士本职', peer_is_base=True)
        self.assertIn('战士本职持平',same)
        varied = [(2,2),(5,5),(24,30),(10,11),(5,5)]
        inherited = choice_note(CARDS, varied, peer=varied, peer_name='战士本职', peer_is_base=True)
        self.assertIn('战士本职持平',inherited)
        self.assertIn('查证旧事',inherited)
        other = [(14+.05,2-.05)]*5
        close = choice_note(CARDS, even, peer=other, peer_name='战士本职', peer_is_base=True)
        self.assertNotIn('战士本职持平',close)
        small = choice_note(CARDS, [(-.3,.3)]*5)
        self.assertIn('变化都很小',small)
        self.assertNotIn('负值',small)

    def test_environment_direction_agrees_from_either_primary(self):
        std, local = [(8,6)]*5, [(8,6)]*5
        std[1] = (.5,.6)
        local[1] = (22,15)
        both = choice_note(CARDS,local,setting=True,alternative=std)
        self.assertEqual(both,choice_note(CARDS,std,alternative=local))
        self.assertIn('城镇恢复控制',both)
        self.assertIn('设定任务',both)
        self.assertIn('标准题上与替补相近',both)

    def test_setting_only_rows_identify_mixed_slot_even_without_alternate(self):
        rows = [(0,0),(15,15),(8,8),(8,8),(8,8)]
        why = choice_note(CARDS,rows,setting=True)
        self.assertIn('对应的任务组',why)

    def test_incomplete_or_nonfinite_rows_are_not_turned_into_prose(self):
        with self.assertRaises(ValueError):choice_note(CARDS,[(2,4)]*4)
        with self.assertRaises(ValueError):choice_note(CARDS,[(float('nan'),4)]*5)
        with self.assertRaises(ValueError):choice_note(CARDS,[(2,4)]*5,peer=[(3,4)]*5)
