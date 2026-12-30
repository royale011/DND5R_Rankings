"""Signed counts are observations on one common population, never new scoring rows."""

import json
import unittest
from pathlib import Path

from strength.adventure.validation import digest

FOLDER = Path(__file__).resolve().parents[1] / "docs" / "work-notes" / "life-20261230"


def table(file):
    data = json.loads((FOLDER / ("watch-" + file + ".json")).read_bytes())
    if data["eligible"] is not False:
        raise ValueError("pilot became an official rating")
    return data


def mapping(page, name):
    result = {tuple(row[:-1]): row[-1] for row in page[name]}
    if len(result) != len(page[name]):
        raise ValueError("duplicate condition")
    return result


class Arrival(unittest.TestCase):
    def test_shield_expires_on_the_holders_turn(self):
        a = table("expiry")
        self.assertEqual(a["oldRejected"], {"stale or missing Shield": 34})
        for first in a["first"].values():
            one, two = first["before"], first["after"]
            self.assertEqual(one[:3], two[:3])
            self.assertEqual(one[3][:6], two[3][:6])
            self.assertNotEqual(one[3][6], two[3][6])
        counts = [i[-2] for i in a["summary"]]
        self.assertEqual(sum(row["changed"] for row in counts), 34)
        self.assertEqual(sum(row.get("paymentOnly", 0) for row in counts), 4)

    def test_guard_and_rest_are_continuations(self):
        first = table("travel")
        receipt = table("return")
        second = table("revisit")
        repeated = table("equal")
        self.assertEqual(
            [digest(first), digest(receipt), digest(second)],
            [receipt["source"], second["parent"], repeated["parent"]],
        )
        visits = mapping(first, "rows")
        billing = mapping(receipt, "groups")
        retry = mapping(second, "summary")
        final = mapping(repeated, "summary")
        self.assertEqual(len(visits), 48)
        for other in (billing, retry, final):
            self.assertEqual(set(other), set(visits))
        for key, entry in visits.items():
            n = 572 if key[-1] == "all" else 286
            self.assertEqual(entry["starts"], n)
            self.assertEqual(
                sum(
                    entry.get(k, 0)
                    for k in ("cord-not-certified", "back-with-report", "entered")
                ),
                n,
            )
            self.assertEqual(
                sum(
                    entry.get(k, 0)
                    for k in (
                        "tending",
                        "separated",
                        "survivors-out",
                        "out-of-sight",
                        "no-actor",
                        "post-held",
                        "wolf-released",
                        "open-at-limit",
                    )
                ),
                entry["entered"],
            )
            c = billing[key]
            self.assertEqual(c["signed"], c["earlier"] + c.get("returned-cargo", 0))
            self.assertLessEqual(c["signed"], n)
            self.assertEqual(c.get("whole-reunion", 0), retry[key].get("allFour", 0))
            self.assertEqual(
                final[key]["post"],
                entry.get("post-held", 0)
                + retry[key].get("post-held", 0)
                + final[key].get("newHold", 0),
            )
            self.assertLessEqual(final[key]["post"], n)
            self.assertLessEqual(
                retry[key].get("newReport", 0), retry[key].get("relay", 0)
            )

    def test_paired_denominator_and_waves(self):
        page = table("equal")
        totals = mapping(page, "summary")
        for condition, m in mapping(page, "pairs").items():
            policy, version, grid, field = condition
            self.assertEqual(sum(m.values()), 572)
            for idx, role in enumerate(("Cleric", "Ref")):
                k = policy, version, grid, role
                observed = sum(n for code, n in m.items() if code[idx] == "1")
                self.assertEqual(observed, totals[k + ("all",)].get(field, 0))
                self.assertEqual(
                    observed, sum(totals[k + (i,)].get(field, 0) for i in (1, 2))
                )


if __name__ == "__main__":
    unittest.main()
