"""Do not double-count first aid, reinforcements, physical receipts or alternate rulings."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure.chain_catalog import read as source
from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"


def get(name):
    return json.loads((ROOT / (name + ".json")).read_bytes())


def index(x, field):
    data = {tuple(k[:-1]): Counter(k[-1]) for k in x[field]}
    if len(data) != len(x[field]):
        raise ValueError("duplicate result")
    return data


class Kennel(unittest.TestCase):
    def test_wave_and_accounting(self):
        chapter = source(
            "adventure/adventure-pabtso.json",
            "/adventureData/0/data/1/entries/7/entries/4/entries",
        )
        rules = dict(defend="sentinels", calm="talk", food="ration")
        for label in ("historical", "next"):
            signed = get("kennel-" + label)
            previous = get("path-" + label)
            self.assertEqual(signed["original"], digest(previous))
            self.assertFalse(signed["eligible"])
            self.assertEqual(signed["policy"], label)
            base = index(previous, "summaries")
            current = index(signed, "counts")
            self.assertEqual(len(current), 144)
            for rule, file in rules.items():
                table = get(
                    file + "-" + ("original" if label == "historical" else label)
                )
                self.assertEqual(digest(table), signed["source"][rule])
                self.assertFalse(table["eligible"] or table["quarantined"])
                self.assertEqual(table["primary"], "square")
                self.assertEqual(table["policy"], rule)
                self.assertEqual(table["chapter"]["H2"], digest(chapter[3]))
                self.assertEqual(table["chapter"]["H3"], digest(chapter[4]))
                frequencies = index(table, "groups")
                self.assertEqual(len(frequencies), 48)
                for (side, grid, book, role, wave), x in frequencies.items():
                    key = side, book, grid, role, wave
                    m = current[rule, *key]
                    old = base[key]
                    self.assertEqual(x["starts"], 572 if wave == "all" else 286)
                    if wave == "all":
                        self.assertEqual(
                            x,
                            frequencies[side, grid, book, role, 1]
                            + frequencies[side, grid, book, role, 2],
                        )
                    self.assertEqual(x["loose"], old["wolfOpen"])
                    self.assertLessEqual(x["calmed"], x["attempts"])
                    self.assertLessEqual(x["attempts"], x["loose"])
                    self.assertLessEqual(x["food"], x["attempts"])
                    self.assertEqual(x["wanted"], x["dispatched"])
                    self.assertLessEqual(x["onTime"] + x["late"], x["wanted"])
                    self.assertLessEqual(x["spotted"], x["onTime"] + x["late"])
                    self.assertEqual(x["priorSigned"] + x["newReceipt"], x["receipt"])
                    self.assertLessEqual(x["later-delivered"], x["later-released"])
                    self.assertEqual(m["signed"], old["signed"] + x["newReceipt"])
                    self.assertEqual(m["sent"], old["delivered"] + x["later-delivered"])
                    self.assertEqual(m["both"], old["both"] + x["later-both"])
                    self.assertLessEqual(m["both"], min(m["sent"], m["signed"]))
                    if rule != "food":
                        self.assertEqual(x["food"], 0)
                    if rule == "defend":
                        self.assertEqual(x["attempts"], 0)
            for (k, s, b, g, outcome), v in index(signed, "pairs").items():
                m = "sent" if outcome == "hostage" else "signed"
                self.assertEqual(sum(v.values()), 572)
                self.assertEqual(
                    v["10"] + v["11"], current[k, s, b, g, "Cleric", "all"][m]
                )
                self.assertEqual(
                    v["01"] + v["11"], current[k, s, b, g, "Ref", "all"][m]
                )

    def test_control_party(self):
        table = index(get("kennel-next"), "counts")
        ref = table["defend", "ranged", "XMM", "square", "Ref", "all"]
        self.assertEqual(
            [ref[k] for k in ("extra", "escort", "signed", "sent")], [1, 1, 500, 3]
        )
        self.assertEqual(
            table["calm", "ranged", "XMM", "square", "Ref", "all"]["sent"], 2
        )
        self.assertEqual(
            table["defend", "ranged", "XMM", "square", "Cleric", "all"]["signed"], 542
        )
        self.assertGreater(
            index(get("sentinels-next"), "groups")[
                "ranged", "square", "XMM", "Ref", "all"
            ]["slowClimb"],
            0,
        )
