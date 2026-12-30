"""Distinct entry times are not proof of a free action."""

import unittest

from strength.adventure import support_response as watch
from strength.support_choices import PAGE, render, values


class TestPressure(unittest.TestCase):
    def test_window(self):
        c = watch.verify()
        self.assertEqual(sum(c.values()), 752)
        self.assertEqual(c["square", "grasp", "prior"], 90)
        self.assertEqual(c["square", "grasp", "window"], 110)
        self.assertEqual(
            c["square", "grasp", "none"] + c["square", "grasp", "later"], 2
        )

    def test_tie_counts_neither_an_earlier_turn_nor_a_later_attack(self):
        v = next(
            x
            for x in watch.build()
            if x["earliest"] == x["at"] and x["coverage"] == "window"
        )
        self.assertLess(v["at"], v["through"])
        self.assertNotEqual(v["posted"], v["next"])

    def test_support_page(self):
        self.assertEqual(PAGE.read_bytes(), render())
        x = values()
        self.assertEqual(x["heist"]["square/grasp"]["recovered"], 49)
        self.assertEqual(x["cove"]["square/full/mile"]["converted"], 22)
        self.assertEqual(x["cove"]["square/full/mile"]["returnGem"], 35)
        self.assertEqual(x["cove"]["square/full/rested"]["valid"], 0)
        self.assertEqual(x["giants"]["trade"]["delivered"], 16)


if __name__ == "__main__":
    unittest.main()
