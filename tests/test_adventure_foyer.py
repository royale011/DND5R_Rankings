import unittest

from strength import gallery_choices, steading_choices
from strength.adventure import coffer_view as bars
from strength.adventure import foyer_report as probe
from strength.adventure.captive_report import data


class SecondPass(unittest.TestCase):
    def test_first_watch_and_second_departure(self):
        self.assertEqual(probe.verify(), 830)
        rows = data(probe.PUBLIC / "routes.csv")
        for arm in ("default", "split"):
            subset = [v for v in rows if v["route"] == arm and v["plan"] == "search"]
            self.assertEqual(sum(int(t["delivered"]) for t in subset), 4)
            self.assertEqual(sum(int(t["change"]) for t in subset), 4)
            direct = next(t for t in subset if t["seed"] == "27122301")
            self.assertEqual((direct["dice"], direct["change"]), ("17 10 11", "0"))
            if arm == "default":
                again = next(t for t in subset if t["seed"] == "27122303")
                self.assertEqual(
                    (again["dice"], again["gate"], again["received"]),
                    ("3 12", "11034", "12684"),
                )
        self.assertTrue(
            all(
                v["confirmed"] == "90" and v["end"] == "implementation-gap"
                for v in rows
                if v["plan"] == "alarm"
            )
        )
        self.assertEqual(sum(int(v["dash"]) for v in rows), 64)

    def test_spilled_stones_are_also_triggers(self):
        for event in ("walk", "inspect", "touch-chest", "touch-stones"):
            x = bars.trap(event)
            self.assertEqual(x["released"], x["dropped"])
            self.assertEqual(x["released"], event.startswith("touch"))
            self.assertFalse(x["pickup"])
        with self.assertRaises(ValueError):
            bars.trap("remote-or-unknown")

    def test_ranged_access_is_not_a_detection_roll(self):
        self.assertEqual(bars.decision()["primary"], "square")
        self.assertEqual(
            [len(bars.observers("square", "front", p, False)) for p in bars.EAST],
            [0] * 5 + [1] * 4,
        )
        self.assertEqual(bars.observers("alternating", "front", (75, 45), False), ())
        self.assertEqual(len(bars.observers("alternating", "front", (75, 45), True)), 2)
        self.assertFalse(bars.observers("square", "back", (75, 45), True))
        self.assertFalse(bars.sight((20, -15), (75, 5)))
        self.assertTrue(bars.sight((20, -15), (75, 35)))
        observations = data(probe.PUBLIC / "exposure.csv")
        self.assertTrue(
            all(v["stops"] == "0" for v in observations if v["plan"] == "dash")
        )

    def test_updated_pages(self):
        self.assertEqual(steading_choices.render(), steading_choices.PAGE.read_bytes())
        self.assertEqual(gallery_choices.render(), gallery_choices.PAGE.read_bytes())
