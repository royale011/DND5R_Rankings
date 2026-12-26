"""An occupied room and a lost suit are independent constraints."""

import json
import lzma
import unittest
from copy import deepcopy

from strength import bayvisit_choices as page
from strength.adventure import bayvisit_report as report
from strength.adventure import bayvisit_window as bay
from strength.adventure.validation import digest


class BayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        cards = report.previous.full.gem.earlier.party()
        with lzma.open(report.PUBLIC / report.TAPE) as f:
            for key, case, name, method, _s, _h, _v, _r, label, q in report.work.cases(
                cards
            ):
                if len(cls.rows) >= 147:
                    break
                tag, stamp, b = json.loads(next(f))
                assert (tag, stamp) == (label, digest(q))
                cls.rows[case, name] = method, case, q, b

    def test_replay(self):
        for m, c, q, b in self.rows.values():
            report.audit.timings(m, c, q, b)

    def test_clock(self):
        p = bay.schedule("exchange", None)
        self.assertEqual(
            (p.entered, p.handed, p.guide_exit, p.posted), (7032, 7050, 7056, 7116)
        )
        p = bay.schedule("exchange", bay.CASES["just-free"])
        self.assertEqual((p.handed, p.posted), (7128, 7194))
        p = bay.schedule("exchange", bay.CASES["one-late"])
        self.assertEqual((p.entered, p.handed, p.posted), (7116, None, 7170))

    def test_boundaries(self):
        for end in range(7020, 7225):
            v = bay.Visit(7000, end - 7000)
            p = bay.schedule("exchange", v)
            self.assertEqual(p.handed is not None, end <= 7104)
            self.assertEqual(p.entered is not None, end <= 7188)
            self.assertLess(p.posted, 7200)
            if p.entered:
                self.assertGreaterEqual(p.entered - 6, end)

    def test_worker_not_schedule(self):
        for c in ("quiet", "supplies", "unclaimed", "inside", "no-notice", "closing"):
            self.assertEqual(
                bay.schedule("exchange", bay.CASES[c]), bay.schedule("exchange", None)
            )
        self.assertEqual(bay.predict("exchange", bay.CASES["inside"])[0], "contact")
        self.assertEqual(bay.predict("exchange", bay.CASES["forewarned"])[0], "kit")
        self.assertEqual(bay.predict("exchange", bay.CASES["overrun"])[0], "dress")

    def test_no_telepathy(self):
        for arm in ("base-cache", "skip-cache"):
            q = self.rows["unclaimed", arm][3]
            self.assertIn([7206, "absent", "three"], q["storage"]["events"])
            self.assertEqual(q["storage"]["at"]["holder"], "supply-worker")
            self.assertEqual(self.rows["supplies", arm][3]["storage"]["armor"], 15)
            self.assertEqual(q["storage"]["armor"], 13)
        for c in ("inside", "bad-tip", "donning", "geared"):
            for arm in report.work.PROBES:
                b = self.rows[c, arm][3]
                self.assertIsNone(b["award"]["total"])
                self.assertEqual(b["dead"]["status"], "staff-contact")

    def test_custody_and_credit(self):
        def fail(c, arm, modify):
            m, c, q, b = deepcopy(self.rows[c, arm])
            modify(q, b)
            with self.assertRaises(ValueError):
                report.audit.timings(m, c, q, b)

        fail(
            "unclaimed",
            "base-cache",
            lambda q, b: b["storage"]["at"].update(holder="three"),
        )
        fail("quiet", "base-kit", lambda q, b: b["storage"].update(armor=16))
        fail(
            "forewarned",
            "skip-kit",
            lambda q, b: q["expedition"]["storage"].update(notice=None),
        )
        fail("blocked", "skip-kit", lambda q, b: b["award"].update(handoff=0))
        fail("donning", "ward", lambda q, b: b["ward"].update(remaining=2))
        fail("closing", "base", lambda q, b: b["night"].update(held=["three"]))

    def test_parent_and_offline(self):
        self.assertEqual(page.PAGE.read_bytes(), page.render())
        v = page.values()
        self.assertEqual(
            [
                v["groups"]["square/grasp/" + a]["delivery"]
                for a in ("base", "base-kit", "ward")
            ],
            [715, 774, 801],
        )
        self.assertEqual(v["timing"]["closing/spell"]["outcome"], "contact")

    def test_archive(self):
        self.assertEqual(sum(report.verify().values()), 25024)
