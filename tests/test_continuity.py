import unittest
from collections import Counter

from strength import continuity_view as view
from strength.adventure import continuity_audit as audit
from strength.adventure import continuity_late as later
from strength.adventure import continuity_report as report
from strength.adventure import continuity_start as origin
from strength.adventure import grid_policy
from strength.adventure.sortie_results import rows
from strength.adventure.validation import digest


class StartingPoint(unittest.TestCase):
    def setUp(self):
        self.ids = ("K", "M", "P", "Z")
        self.rest = dict.fromkeys(self.ids, True)
        self.e = origin.catalogue()["4D", 17]
        self.state = {"hp": [61, 11, 1, 94], "uses": 0, "lamp": 191, "known": ["stair"], "door": False}
        self.t = origin.Trace("4D", 17, self.ids, "square", 1, 1194, digest(self.state))

    def open(self, **kwargs):
        return origin.begin(self.e, self.ids, "square", 1, **kwargs)

    def test_real_route_has_precedence(self):
        record = self.open(previous=self.t, received=self.state, standalone=True, rested=self.rest)
        self.assertEqual((record.route, record.at), ("carry", 1194))
        for k, v in (("uses", 1), ("lamp", 200), ("known", []), ("door", True), ("hp", [61, 23, 1, 94])):
            with self.assertRaises(ValueError):
                self.open(previous=self.t, received=self.state | {k: v}, standalone=True, rested=self.rest)

    def test_incomplete_transfer_stays_open(self):
        self.assertEqual(self.open(rested=self.rest).route, "unresolved")
        self.assertEqual(self.open(standalone=True, rested=self.rest | {"P": False}).route, "unresolved")
        t = origin.Trace("4D", 17, self.ids, "square", 1, 1194, digest(self.state), False)
        self.assertEqual(self.open(previous=t, received=self.state).route, "fragment")
        with self.assertRaises(ValueError):
            self.open(previous=self.t)

    def test_anchors(self):
        a = origin.coverage()
        self.assertEqual(len(a), 53)
        self.assertEqual(sum(v["full"] for v in a), 0)
        for v in a:
            self.assertEqual(v["paired"], 2)
            if v["task"] == "4D":
                self.assertIn("第 19 室", v["anchor"])
        self.assertEqual(len({v["anchor"] for v in a if v["task"] == "4E"}), 4)

    def test_reject_different_profile(self):
        with self.assertRaises(ValueError):
            origin.begin(self.e, tuple(reversed(self.ids)), "square", 1, previous=self.t, received=self.state)
        with self.assertRaises(ValueError):
            origin.begin(self.e, self.ids, "alternating", 1, previous=self.t, received=self.state)
        with self.assertRaises(ValueError):
            origin.begin(self.e, self.ids, "square", 2, previous=self.t, received=self.state)
        with self.assertRaises(ValueError):
            self.open(previous=self.t, received=self.state, advance=True)

    def test_no_chapter_skip_or_missing_party(self):
        with self.assertRaises(ValueError):
            later.handoff({"spec": {"cohort": "history"}})
        with self.assertRaises(ValueError):
            later.handoff({"spec": {"cohort": "same"}, "reached": False})
        t = origin.Trace("4E", 18, self.ids, "square", 1, 685, digest(self.state))
        a = origin.begin(
            origin.catalogue()["4E", 19], self.ids, "square", 1, previous=t, received=self.state, advance=True
        )
        self.assertEqual(a.at, 685)
        with self.assertRaises(ValueError):
            origin.begin(
                origin.catalogue()["4E", 20],
                self.ids,
                "square",
                1,
                previous=t,
                received=self.state,
                advance=True,
            )

    def test_item_custody_and_charge(self):
        q = origin.Chime("Rogue", None, True)
        self.assertFalse(q.ready("Cleric", 10))
        a = q.spend("Rogue", 12)
        self.assertFalse(a.ready("Rogue", 28812))
        with self.assertRaises(ValueError):
            a.spend("Rogue", 24)
        b = a.observe_dawn(30)
        self.assertFalse(b.ready("Rogue", 29))
        self.assertTrue(b.ready("Rogue", 30))
        self.assertFalse(b.spend("Rogue", 31).ready("Rogue", 400))
        self.assertFalse(origin.Chime(None, None, True).ready("Rogue", 12))
        self.assertFalse(origin.Chime("Rogue", None, False).ready("Rogue", 12))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.note = report.public()
        cls.model = view.model()
        cls.openings = rows(report.PUBLIC / "incoming.csv.gz")

    def test_all_evidence(self):
        self.assertFalse(self.note["rankEligible"])
        self.assertEqual(self.note["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(len(report.verify()["sources"]), 36)
        self.assertEqual(len(self.openings), 8192)
        self.assertEqual(len(rows(report.PUBLIC / "handoff.csv.gz")), 7680)
        self.assertEqual(len(rows(report.PUBLIC / "tape.csv.gz")), 1030)

    def test_qualified_gear_and_real_cast(self):
        for x in self.openings:
            self.assertEqual(x["cloak"], "2")
            self.assertEqual(x["recovery"], str(int(x["cohort"] == "history")))
            self.assertEqual(int(x["slot1"]), {"same": 7, "control": 11, "history": 9}[x["cohort"]])
            if x["cohort"] == "history":
                self.assertEqual(int(x["inspiration"]), 4 + int(x["rest"]))

    def test_positions(self):
        data = self.model["table"]
        self.assertEqual(len(data), 432)
        self.assertEqual(
            [data[f"square/{k}/move/-1/current"]["admitted"] for k in ("Wizard", "Cleric", "Fighter")],
            [279, 320, 320],
        )
        self.assertEqual(
            [data[f"alternating/{k}/move/-1/current"]["admitted"] for k in ("Wizard", "Cleric", "Fighter")],
            [279, 281, 320],
        )
        for mode in grid_policy.MODES:
            for owner in ("Wizard", "Cleric", "Fighter"):
                for plan in ("safe", "dash", "dash-safe"):
                    self.assertEqual(data[f"{mode}/{owner}/{plan}/-1/current"]["admitted"], 320)
        self.assertNotEqual(
            next(i for i in range(len(audit.PATH)) if audit.nearest("square", i) <= 30),
            next(i for i in range(len(audit.PATH)) if audit.nearest("alternating", i) <= 30),
        )

    def test_no_extra_score_for_windows(self):
        data = self.model["table"]
        a, b = [data[f"square/Wizard/dash-safe/0/{k}"] for k in ("current", "wounds")]
        self.assertEqual((a["informed"], a["spared"], b["informed"], b["spared"]), (34, 57, 41, 58))
        self.assertEqual((a["anyone"], a["extrarogue"]), (53, 18))
        for x in data.values():
            self.assertLessEqual(x["spared"], x["admitted"])
            self.assertGreaterEqual(x["spared"], x["informed"])
            for k in audit.IDS:
                self.assertLessEqual(x["extra" + k], x[k])

    def test_column(self):
        a, b = [self.model["offers"][s] for s in ("rogue", "warlock")]
        self.assertEqual(
            [i + 1 for i, z in enumerate(zip(a, b, strict=True)) if z[0] != z[1]], list(range(9, 14))
        )
        self.assertEqual((sum(a), sum(b)), (11750, 13000))
        self.assertEqual(len(rows(report.PUBLIC / "column.csv")), 116)

    def test_carry_audit(self):
        cases = rows(report.PUBLIC / "cave.csv")
        self.assertEqual(Counter(v["level"] for v in cases if v["rests"] == "4"), {"1": 9, "2": 5})
        check = rows(report.PUBLIC / "previous.csv")
        self.assertEqual(
            [sum(int(x["n"]) for x in check if x["task"] == k) for k in ("2D", "pyarados")], [6656, 12668]
        )
        self.assertTrue(all(not int(r["priorClosed"]) for r in check if r["plan"] == "scroll"))

    def test_browser(self):
        self.assertEqual(view.PAGE.read_bytes(), view.render())
        self.assertNotIn(b"@@DATA@@", view.render())
