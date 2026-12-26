import unittest

from strength.adventure import grid_policy as policy
from strength.adventure import lily_paths as paths


class AlarmClock(unittest.TestCase):
    def test_all_walks(self):
        paths.verify()

    def test_quarantine_entire_batch(self):
        _, runs, _ = paths.frames()
        k = next(iter(runs["square"]))
        runs["square"][k]["trace"][0][1] += 5
        flag = policy.choose(runs, paths.audit)
        self.assertEqual(flag["primary"], "alternating")
        self.assertEqual(len(flag["quarantined"]["square"]), 1)
        runs["alternating"][k]["sentry"] += 1
        self.assertRaises(policy.RangeConflict, policy.choose, runs, paths.audit)
