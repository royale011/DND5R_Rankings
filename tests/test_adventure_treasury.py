"""Replay every branch. A false success must fail even after changing its label."""

import base64
import csv
import hashlib
import json
import unittest
import zlib
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import treasury_account as balance
from strength.adventure import treasury_boundary as edge
from strength.adventure import treasury_carry as carry
from strength.adventure import treasury_delivery as finish
from strength.adventure import treasury_eyes_report as eyes
from strength.adventure import treasury_lane as lane
from strength.adventure import treasury_report as door
from strength.adventure import treasury_sight as sight
from strength.adventure import treasury_transport as io
from strength.adventure import treasury_voice as voice


def rows(path, name):
    with (path / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


class Treasury(unittest.TestCase):
    def test_a_shared_map_error_invalidates_both_rulers(self):
        old = door.verify(door.REFERENCE)
        self.assertIsNone(old["grid"]["primary"])
        self.assertIn([40, 65], old["grid"]["cells"])
        self.assertEqual(old["episodes"], 4000)
        self.assertEqual(lane.bad(lane.SITES), [])
        self.assertIn((38, 56), lane.SITES)
        actual = door.verify()
        self.assertEqual(actual["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(
            (actual["episodes"], actual["seeds"], actual["rankEligible"]),
            (4000, 64, False),
        )

    def test_unselected_arms_are_not_independent_teams(self):
        for r in rows(door.PUBLIC, "teams"):
            self.assertEqual(
                (r["n"], r["differentStop"], r["gained"], r["lost"]),
                ("32", "0", "0", "0"),
            )
        scenes = {
            x["case"]: x
            for x in rows(door.PUBLIC, "summary")
            if x["grid"] == "square"
            and x["role"] == "wizard"
            and x["cohort"] == "independent"
            and x["support"] == "veil"
        }
        self.assertEqual(
            [scenes[k]["returned"] for k in ("stay", "walk", "pair")],
            ["22", "21", "12"],
        )
        self.assertEqual(scenes["pair"]["post"], "8")
        self.assertEqual(scenes["walk"]["cued"], "10")

    def test_travel_and_scouting(self):
        for study, count in ((voice, 512), (eyes, 768), (finish, 890)):
            value = study.verify()
            self.assertFalse(value["rankEligible"])
            self.assertEqual(value["grid"], {"primary": "square", "quarantined": {}})
            self.assertEqual(value["runs"], count)
        reports = rows(finish.PUBLIC, "clues")
        self.assertEqual(len(reports), 256)
        self.assertTrue(any(r["song"] for r in reports))
        for r in reports:
            if r["song"]:
                self.assertLess(int(r["fork"]), int(r["song"]))
        for item in rows(eyes.PUBLIC, "summary"):
            if item["case"] == "missing":
                self.assertEqual(item["back"], item["seen"])
                self.assertEqual(item["told"], "0")
            if item["case"] in ("closed", "unknown", "no-eye"):
                self.assertEqual(item["arrived"], "0")
            if item["case"] == "far":
                self.assertEqual(item["arrived"], item["back"])

    def test_reanchor_and_plinth(self):
        self.assertEqual(
            [r["feet"] for r in sight.anchors("alternating", [-215, -380, 0], True)],
            [485, 500, 515, 520],
        )
        self.assertEqual(
            [r["feet"] for r in sight.anchors("square", [-215, -380, 0], True)],
            [380] * 4,
        )
        self.assertNotIn([160, 95, 0], balance.WALK)
        review = {(p["x"], p["y"]): p for p in finish.ledges("square")}
        self.assertEqual(review[16, 11]["closest"], 65)
        self.assertEqual(review[17, 11]["closest"], 60)
        self.assertEqual(review[20, 10]["first"], 60)

    def test_observation_and_installation_mutations(self):
        m, _, jobs = next(carry.schedule())
        with (finish.PUBLIC / "deliveries.jsonl").open() as f:
            for k, q, prior in jobs:
                _, a, seed, sig, record = json.loads(next(f))
                if k != "pace" or record["stage"] != "installed":
                    continue
                self.assertEqual((a, seed), (k, prior["seed"]))
                r = balance.prefix(prior, q, sig, record)
                break
            else:
                self.fail("missing actual delivery")
        self.assertEqual(balance.adjudicate(m, k, q, r)["mounted"], 1)
        for mutate in (
            lambda t: t["reach"]["specimen"].update(who="rogue"),
            lambda t: t["completed"].pop(),
            lambda t: t["strides"][2].__setitem__(3, 5),
            lambda t: t["debit"].pop(),
            lambda t: t["returnTrip"][0].update(destination=[440, 470, 0]),
            lambda t: t["places"][4].__setitem__(2, "cleric"),
        ):
            with self.assertRaises(ValueError):
                bad = deepcopy(r)
                mutate(bad["last"])
                balance.adjudicate(m, k, q, bad)
        with self.assertRaises(ValueError):
            balance.adjudicate(m, k, q, {**r, "night": r["next"]["end"] + 2})

    def test_bad_measurements_cannot_disappear_in_the_full_pair(self):
        m, ref, _, _, jobs = next(eyes.run.batches(False))
        first = eyes.store.restore(eyes.PUBLIC)["eye", m, ref][0]
        b = voice.store.restore(voice.PUBLIC)["mile", m, ref][0]
        self.assertEqual(sight.inspect(m, jobs[0], first, b), "arrived")
        for mutate in (
            lambda t: t["relay"].update(feet=[0, 0, 0]),
            lambda t: t["charges"].pop(),
            lambda t: t["eye"]["course"]["notes"][0].update(vector=None),
        ):
            r = deepcopy(first)
            mutate(r["next"])
            with self.assertRaises(ValueError) as e:
                sight.inspect(m, jobs[0], r, b)
            self.assertNotIsInstance(e.exception, grid.RangeConflict)
        r = deepcopy(first)
        r["next"]["jumps"][0].update(destination=[0, 0, 0])
        with self.assertRaises(grid.RangeConflict):
            sight.inspect(m, jobs[0], r, b)

    def test_adjacent_positions(self):
        value = edge.verify()
        self.assertEqual(value["runs"], 89)
        self.assertFalse(value["rankEligible"])
        self.assertEqual(value["grid"], {"primary": "square", "quarantined": {}})
        data = rows(edge.PUBLIC, "pairs")
        sq = [r for r in data if r["grid"] == "square"]
        alt = [r for r in data if r["grid"] == "alternating"]
        self.assertEqual(len(sq), 44)
        self.assertTrue(
            all(
                (r["earlier"], r["later"]) == ("installed", "guide-contact") for r in sq
            )
        )
        self.assertTrue(all(r["earlier"] == r["later"] for r in alt))
        self.assertEqual(sum(r["later"] == "installed" for r in alt), 39)
        self.assertEqual(sum(r["later"] == "shore-alert" for r in alt), 6)

    def test_long_receipt_must_be_whole(self):
        raw = json.dumps(["r" * 65560]).encode()

        def frame(buf):
            return (
                b"turn-v1 "
                + hashlib.sha256(raw).hexdigest().encode()
                + b" "
                + base64.b64encode(buf)
            )

        payload = zlib.compress(raw)
        self.assertEqual(io.unpack(frame(payload)), json.loads(raw))
        for corrupt in (payload[:-1], payload + payload, zlib.compress(raw + b" ")):
            with self.assertRaises(ValueError):
                io.unpack(frame(corrupt))
