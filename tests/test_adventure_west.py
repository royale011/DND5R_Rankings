"""Check the entire paired denominator, including parties that did not enter."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1] / "docs" / "work-notes" / "life-20261230"


def data(s):
    x = json.loads((ROOT / (s + ".json")).read_bytes())
    if x["eligible"] is not False:
        raise ValueError("unsafe publication")
    return x


def keyed(doc, field):
    m = {tuple(row[:-1]): Counter(row[-1]) for row in doc[field]}
    if len(m) != len(doc[field]):
        raise ValueError("duplicate condition")
    return m


class West(unittest.TestCase):
    def test_applies_every_observed_pair_once(self):
        log = data("west-ledger")
        self.assertEqual(log["parent"], digest(data("watch-equal")))
        rows = keyed(log, "summary")
        self.assertEqual((len(log["observed"]), len(rows)), (8, 96))
        self.assertEqual(len(set(log["observed"].values())), 8)
        for (*key, wave), c in rows.items():
            if wave == "all":
                self.assertEqual(c, rows[*key, 1] + rows[*key, 2])
            self.assertEqual(c["starts"], 572 if wave == "all" else 286)
            self.assertEqual(
                c["eligibleCrew"],
                sum(
                    c[h]
                    for h in ("first-contact", "second-contact", "secured-approach")
                ),
            )
            self.assertEqual(
                c["starts"],
                c["eligibleCrew"]
                + c["no-complete-departure"]
                + c["unsecured-return"]
                + c["fallen-member"],
            )
            self.assertEqual(
                c["eligibleCrew"],
                c["lighting-open"] + c["elapsed"] + c["western-window"],
            )
            self.assertEqual(
                c["western-window"],
                sum(
                    c[h]
                    for h in (
                        "upper",
                        "loss",
                        "stable",
                        "no-action",
                        "path-open",
                        "dark",
                        "observation",
                        "round-limit",
                    )
                ),
            )
        for (side, phase, edition, ruler, outcome), paired in keyed(
            log, "pairs"
        ).items():
            key = (side, phase, edition, ruler)
            self.assertEqual(sum(paired.values()), 572)
            for role, k in [("Cleric", "10"), ("Ref", "01")]:
                self.assertEqual(
                    rows[*key, role, "all"][outcome], paired[k] + paired["11"]
                )
        for (side, edition, ruler, role), c in keyed(log, "comparison").items():
            self.assertEqual(c["rested"] + c["identical"], 572)
            self.assertEqual(sum(c[k] for k in ("00", "01", "10", "11")), 572)
            for phase, k in [("protected", "01"), ("immediate", "10")]:
                z = rows[side, phase, edition, ruler, role, "all"]
                self.assertEqual(c[k] + c["11"], z["upper"])
                self.assertEqual(z["rest"], 0 if k == "10" else c["rested"])

    def test_both_benefit_but_the_advantage_shrinks(self):
        log = data("west-ledger")
        rows = keyed(log, "summary")
        for side, baseline, observed in [
            ("ranged", [220, 111], [227, 133]),
            ("close", [211, 109], [218, 123]),
        ]:
            for phase, target in [("protected", observed), ("immediate", baseline)]:
                self.assertEqual(
                    [
                        rows[side, phase, "XMM", "square", r, "all"]["upper"]
                        for r in ("Cleric", "Ref")
                    ],
                    target,
                )
            self.assertLess(observed[0] - observed[1], baseline[0] - baseline[1])
            self.assertTrue(all(x > y for x, y in zip(observed, baseline, strict=True)))

    def test_backup_light_and_separate_dice(self):
        grid = data("west-geometry")
        self.assertEqual(grid["primary"], "square")
        self.assertFalse(grid["quarantined"])
        self.assertEqual(set(grid["counts"]), {"square", "alternating"})
        log = data("west-ledger")
        rows = keyed(log, "summary")
        effects = keyed(data("west-light"), "conditions")
        self.assertEqual(len(effects), 32)
        observed = Counter()
        for (stage, side, ed, gridMode, role), t in effects.items():
            a = rows[
                side,
                {"torches-first": "immediate", "torches-rested": "protected"}[stage],
                ed,
                gridMode,
                role,
                "all",
            ]
            self.assertEqual(t["starts"], 572)
            self.assertEqual(a["upper"], t["currentUpper"])
            self.assertEqual(
                t["currentUpper"] - t["costedUpper"],
                t["recoveredUpper"] - t["noLongerUpper"],
            )
            self.assertLessEqual(t["relitEpisodes"], t["lostLight"])
            self.assertEqual(
                t["relit"],
                sum(
                    t["new-" + x] for x in ("Torch", "Produce Flame", "Dancing Lights")
                ),
            )
            observed[gridMode] += a["western-window"]
        self.assertEqual(
            observed, Counter({g: n["replayed"] for g, n in grid["counts"].items()})
        )
        r = effects["torches-rested", "ranged", "XMM", "square", "Ref"]
        self.assertEqual(
            [
                r[k]
                for k in (
                    "lostLight",
                    "relitEpisodes",
                    "new-Dancing Lights",
                    "new-Torch",
                    "new-Produce Flame",
                    "recoveredUpper",
                )
            ],
            [52, 29, 18, 9, 2, 8],
        )
        collision = data("west-rejected")
        self.assertEqual(collision["affectedOpenings"], 475)
        c = sum(keyed(collision, "rows").values(), Counter())
        self.assertEqual(
            [c[k] for k in ("collision", "changedSave", "priorOnly", "correctedOnly")],
            [7590, 4293, 204, 211],
        )
        self.assertEqual(c["attempts"] + c["skipped"], 18304)
