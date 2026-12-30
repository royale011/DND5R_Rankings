import unittest

from strength.adventure import foundry_window as w


class Opening(unittest.TestCase):
    def test_prepaid(self):
        a = w.volley(45761002, "square", "inline", help_mode="leave")
        b = w.volley(45761002, "square", "inline", help_mode="leave", guarded=True)
        self.assertEqual(a["order"], b["order"])
        self.assertEqual((a["hit"], a["dropped"]), (1, 1))
        self.assertEqual((b["hit"], b["dropped"]), (1, 0))
        self.assertEqual(a["slots"]["Druid"][0], b["slots"]["Druid"][0] + 1)
        self.assertEqual(b["slots"]["Druid"][1], 2)
        self.assertFalse(b["dead"])
        self.assertTrue(
            w.volley(
                45761002,
                "square",
                "inline",
                help_mode="leave",
                guarded=True,
                full_move=False,
            )["dead"]
        )

    def test_ward_only_modifies_eligible_attack(self):
        for mode in w.grid.MODES:
            for n in w.SEEDS[:24]:
                for help_mode in ("wait", "short"):
                    base, ward = [
                        w.volley(n, mode, "inline", help_mode=help_mode, guarded=g)
                        for g in (False, True)
                    ]
                    self.assertEqual((base["reaction"], ward["reaction"]), (0, 0))
                    self.assertEqual(base["events"], ward["events"][1:])
                    self.assertEqual(base["caught"], ward["caught"])
                late = w.volley(n, mode, "inline", midturn=True, help_mode="short")
                self.assertTrue(
                    late["active"] and late["moved"] and not late["reaction"]
                )
                self.assertEqual(late["order"][0], "Druid")
                self.assertEqual(late["slots"]["Druid"][1], 2)

    def test_geometry(self):
        for m in w.grid.MODES:
            w.geometry(m, "inline", w.positions("inline"))
            self.assertTrue(w.in_path(m, (3, 4), (4, 5), (1, 0), 0))
            self.assertFalse(w.in_path(m, (3, 4), (3, 5), (1, 0), 0))
            self.assertFalse(w.in_path(m, (3, 4), (4, 6), (1, 0), 0))
            self.assertFalse(w.in_path(m, (3, 4), (16, 4), (1, 0), 0))
            self.assertRaises(ValueError, w.volley, 2, m, "nowhere")
        self.assertRaises(
            ValueError, w.volley, 1, "square", "aside", help_mode="always"
        )

    def test_current(self):
        w.build()
        tbl = w.gate.jobs.data(w.PUBLIC / "contact.csv")
        self.assertEqual(len(tbl), 228)
        for v in tbl:
            self.assertLessEqual(int(v["protected"]), int(v["defeated"]))
            self.assertLessEqual(int(v["dead"]), int(v["caught"]))
            self.assertLessEqual(int(v["dropped"]), int(v["hit"]))
            self.assertEqual(int(v["moved"]) + int(v["dropped"]), int(v["rescue"]))
            self.assertEqual(v["rankEligible"], "False")


if __name__ == "__main__":
    unittest.main()
