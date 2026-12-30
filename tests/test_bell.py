import unittest
from collections import Counter, defaultdict

from strength import bell_view
from strength.adventure import bell_results as b
from strength.adventure import bell_review as book
from strength.adventure import field_window, fungi_choices
from strength.adventure import ritual_results as previous
from strength.adventure.sortie_results import rows
from strength.adventure.validation import digest


def data(table):
    return rows(b.PUBLIC / table)


class Bell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = b.public()
        cls.m = bell_view.model()
        cls.scenes = data("scenes.csv.gz")

    def test_coverage_and_scope(self):
        self.assertFalse(book.public()["sources"]["rankEligible"])
        self.assertEqual((self.meta["rows"], self.meta["strict"]), (11096, 1168))
        self.assertEqual(len(self.scenes), self.meta["rows"])
        self.assertEqual(self.meta["basis"]["base"], digest(previous.public()))
        self.assertEqual(len(self.meta["runs"]), 10)
        for r in self.scenes:
            self.assertLessEqual(int(r["stricter"]), int(r["won"]))
            self.assertEqual(int(r["took"]), int(r["release"]) + int(r["kept"]))
            self.assertLessEqual(int(r["recaptured"]), int(r["release"]))
            if r["info"] == "observe":
                self.assertEqual((r["took"], r["switch"], r["won"]), ("0", "0", r["original"]))

    def test_all_summary_rows(self):
        parts = defaultdict(Counter)
        keys = set()
        for row in self.scenes:
            k = tuple(row[col] for col in ("plan", "arm", "info", "enemy", "mode"))
            self.assertNotIn((*k, row["seed"]), keys)
            keys.add((*k, row["seed"]))
            for tag in (row["part"], "all"):
                parts[*k, tag].update({f: int(row[f]) for f in b.COSTS})
                parts[*k, tag]["n"] += 1
        for row in data("summary.csv"):
            k = tuple(row[col] for col in ("plan", "arm", "info", "enemy", "mode", "part"))
            self.assertEqual({f: int(row[f]) for f in [*b.COSTS, "n"]}, dict(parts.pop(k)))
        self.assertFalse(parts)

    def test_seizure_and_knockout(self):
        prefix = "sight/both/rotten-fate/all/Paladin/"
        x = self.m["party"]
        self.assertEqual(
            [x[prefix + k]["wonFull"] for k in ("wait", "take", "release", "focus", "switch", "relay")],
            [58, 60, 60, 12, 13, 13],
        )
        self.assertEqual(x[prefix + "release"]["tookFull"], 44)
        self.assertEqual(x[prefix + "release"]["releaseFull"], 44)
        self.assertEqual(x[prefix + "switch"]["tookFull"], 51)
        self.assertEqual(x[prefix + "switch"]["releaseFull"], 4)
        self.assertEqual(x[prefix + "switch"]["stricterFull"], 0)
        self.assertEqual(x[prefix + "switch"]["strictFull"], 60)

    def test_matching_and_crossing_costs(self):
        self.assertEqual(len(self.m["party"]), 456)
        for row in self.m["party"].values():
            self.assertEqual(row["wonNet"], row["gained"] - row["lost"])
            self.assertLessEqual(row["both"], min(row["original"], row["other"]))
        case = self.m["party"]["sight/both/rotten-fate/all/Bard/switch"]
        self.assertEqual(
            [case[k] for k in ("start", "original", "other", "both", "wonNet")], [144, 60, 52, 52, 1]
        )
        self.assertEqual(
            sum(1 for r in data("choices.csv") if r["part"] == "all" and r["label"].startswith("opposite")), 7
        )
        self.assertEqual(data("history.csv")[:-1], rows(previous.PUBLIC / "history.csv"))

    def test_magic_window_has_a_cost(self):
        actual = data("timing.csv")
        self.assertEqual(len(actual), 3)
        for row in actual:
            self.assertEqual(row["beforeNext"], "1")
            self.assertEqual(int(row["knockout"]) - int(row["start"]), 4)
            self.assertFalse(row["nextAction"])
            self.assertEqual(abs(int(row["x"]) - int(row["ground"])), 30)

    def test_reject_an_unsupported_fume_drake_target(self):
        model = {
            "selection": [
                {
                    "actor": "drake-1",
                    "round": 1,
                    "part": "approach",
                    "point": [0, 0],
                    "options": [["p", 5, 0, None], ["q", 8, 0, None]],
                    "candidates": ["q"],
                    "prior": "p",
                    "target": "q",
                    "die": None,
                }
            ]
        }
        self.assertRaisesRegex(ValueError, "finalist", fungi_choices.validate, model, "draw", 1)

    def test_cave_matrix(self):
        self.assertEqual(len(self.m["cave"]), 72)
        self.assertEqual(len(data("cave.csv.gz")), 19200)
        self.assertTrue(all(v["giftNet"] == v["giftFull"] - v["giftRef"] for v in self.m["cave"].values()))
        self.assertEqual(
            [self.m["cave"]["regular/0/wait/all/" + k]["giftNet"] for k in ("order", "draw", "compare")],
            [150, 155, 147],
        )
        self.assertEqual(data("ledger.csv")[:-2], data("history.csv"))
        self.assertEqual(len(book.scope()), 16)

    def test_actual_field_cases(self):
        r = data("fields.csv.gz")
        self.assertEqual(len(r), 808)
        for site in field_window.BATCH:
            self.assertEqual(len([e for e in r if e["site"] == site]), len(list(field_window.cases(site))))
        for v in data("comparison.csv"):
            self.assertEqual(int(v["goal"]), int(v["definite"]) + int(v["open"]))
        cave = next(x for x in r if x["site"] == "3B" and x["seed"] == "111734004")
        self.assertGreaterEqual(int(cave["stand"]), 5)

    def test_hostage_checkpoint(self):
        x = data("negotiation.csv")
        self.assertEqual(len(x), 192)
        self.assertEqual(sum(int(e["replyInOpen"]) for e in x), 116)
        for r in x:
            self.assertEqual(
                int(r["open"]), sum(int(r[f]) for f in ("hostageDead", "deadParty", "noYeemik", "available"))
            )
            if int(r["answered"]):
                self.assertGreater(int(r["presentAtReply"]), 0)
                self.assertGreaterEqual(int(r["replyAt"]), int(r["threatAt"]))
                self.assertEqual(len(r["prefix"]), 64)
            if int(r["aloneAfterSave"]):
                self.assertEqual((r["recovered"], r["presentAtReply"]), ("1", "1"))
        self.assertEqual(sum(int(e["aloneAfterSave"]) for e in x), 5)
        self.assertEqual(sum(int(e["available"]) for e in x), 100)
        self.assertEqual(sum(int(e["answeredBefore"]) for e in x), 71)

    def test_rendered(self):
        self.assertEqual(bell_view.render(), bell_view.PAGE.read_bytes())
        self.assertNotIn(b"@@DATA@@", bell_view.render())
