"""The structural review must be able to reject a policy that peeks."""
import unittest

from strength.adventure import parley_check


class ParleyCheck(unittest.TestCase):
    def test_hidden_change_and_unwitnessed_outcomes_are_rejected(self):
        plan=dict(cases=parley_check.conditions())
        rows=[]
        for case in plan['cases']:
            by='warden' if case['release']=='honor' else (
                case['visitor'] if case['brief']=='lock' or case['visitor']=='Rogue' else None)
            rows.append(dict(settings={k:v for k,v in case.items() if k!='visitor'},visitor=case['visitor'],
                parts=dict(trade=case['office']=='principal',hostage=bool(by),
                           truce=case['hostageTruce']=='keep' and case['border']=='outside'),
                firstMeeting=200,secondMeeting=500,events=[1,2,3],actions=[[0,'Wizard','wait']],
                releasedBy=by,at=600 if by else None,deadline=700,partyAtSafety=bool(by)))
        result=parley_check.verify(plan,rows)
        self.assertEqual(sum(result['prefixPairs'].values()),160)
        rows[0]['actions'][0][2]='act on unseen border'
        with self.assertRaisesRegex(ValueError,'early response'):
            parley_check.verify(plan,rows)
        rows[0]['actions'][0][2]='wait'
        rows[0]['at']=700
        with self.assertRaisesRegex(ValueError,'rescue attribution'):
            parley_check.verify(plan,rows)
        with self.assertRaisesRegex(ValueError,'missing structural cases'):
            parley_check.verify(plan,rows[:-1])
