import csv
import gzip
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import signs_preview
from strength.adventure import grid_policy as grid
from strength.adventure import signs_audit as audit
from strength.adventure import signs_lead as lead
from strength.adventure import signs_order as order
from strength.adventure import signs_report as report
from strength.adventure import signs_study as study
from strength.adventure import signs_trials as trial
from strength.adventure import signs_workshop as scene


def saved(name):
    return json.loads(
        gzip.decompress((report.PUBLIC / (name + ".json.gz")).read_bytes())
    )


def table(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class SightTests(unittest.TestCase):
    def test_observations_and_outcomes(self):
        meta = report.run()
        self.assertIs(meta["rankEligible"], False)
        self.assertIsNone(meta["formalScore"])
        self.assertEqual(meta["episodes"], 25484)
        self.assertEqual(meta["stats"]["reaction"]["reproduced"], 3072)
        self.assertEqual(meta["stats"]["reaction"]["checkedForks"], 1164)
        self.assertEqual(meta["stats"]["4A"]["primary"], "square")
        self.assertEqual(meta["stats"]["lead"]["episodes"], 3072)
        self.assertEqual(meta["stats"]["timing"]["episodes"], 5376)
        self.assertEqual(meta["stats"]["reaction"]["fresh"], 128 * 6 * 3 * 2)
        self.assertGreater(meta["stats"]["lead"]["draws"]["vessel-extra"], 0)

    def test_identical_name_and_independent_targets(self):
        k = {
            (r["style"], r["branch"]): r
            for r in table("alternatives")
            if r["group"] == "eligible"
        }
        for style in ("guard", "name", "target"):
            r = k[style, "column"]
            self.assertEqual(
                (r["counter"], r["blocked"], r["paid"]), ("115", "87", "28")
            )
        self.assertEqual(k["name", "shell"]["counter"], "115")
        self.assertEqual(k["target", "shell"]["counter"], "0")
        self.assertEqual(k["name", "patient"]["counter"], "0")
        self.assertEqual(k["guard", "patient"]["counter"], "115")
        self.assertEqual(k["triage", "column"]["keep"], "115")
        self.assertEqual(k["first", "column"]["unavailable"], "122")

    def test_inference_cannot_use_the_future(self):
        _, _, items = saved("learned")
        item = next(
            b
            for lane, b in items
            if lane == "silent"
            and b["input"]["mode"] == "square"
            and not b["input"]["control"]
            and sum(e["kind"] == "rescue-decision" for e in b["observation"]["events"])
            == 2
        )
        r = dict(item["observation"], request=item["input"])
        signs = order.witness(r, "silent", True)
        self.assertEqual((signs["unknown"], signs["later"]), (1, 1))
        for field, value in [("window", "later"), ("failed", True)]:
            altered = deepcopy(r)
            next(e for e in altered["events"] if e["kind"] == "rescue-decision")[
                "signs"
            ][field] = value
            with self.assertRaises(ValueError):
                order.witness(altered, "silent", True)
        bad = deepcopy(r)
        next(e for e in bad["events"] if e["kind"] == "turn-cue")["feet"] = 65
        with self.assertRaises(grid.RangeConflict):
            order.witness(bad, "silent", True)
        self.assertTrue(
            any(
                lane == "gesture"
                and any(e["kind"] == "pledge-seen" for e in b["observation"]["events"])
                for lane, b in items
            )
        )
        called = next(
            b
            for lane, b in items
            if lane == "gesture"
            and any(e["kind"] == "pledge-seen" for e in b["observation"]["events"])
        )
        with self.assertRaises(ValueError):
            order.witness(
                dict(called["observation"], request=called["input"]), "silent", True
            )

    def test_unearned_knowledge_and_missing_actions(self):
        data = saved("runes")[1]
        original = next(
            b
            for group in data
            for b in group
            if any(e["type"] == "studied" and e["observers"] for e in b["effects"])
        )
        scene.check_recon(original, "gesture")
        for field, value in [
            ("clue", "deactivate"),
            ("observers", ["rogue"]),
            ("modifier", 30),
        ]:
            bad = deepcopy(original)
            next(
                e for e in bad["effects"] if e["type"] == "studied" and e["observers"]
            )[field] = value
            with self.assertRaises(ValueError):
                scene.check_recon(bad, "gesture")
        early = saved("lead")[1][0][0]
        scene.check_recon(early, "hunch", True)
        next(e for e in early["effects"] if e["type"] == "initiative-dice")["id"] = (
            "wizard"
        )
        with self.assertRaises(ValueError):
            scene.check_recon(early, "hunch", True)

    def test_name_does_not_identify_the_body(self):
        rows = table("identity-teams")
        self.assertEqual(len(rows), 24)
        self.assertTrue(
            all(int(r["contained"]) == 0 for r in rows if r["cost"] == "name")
        )
        self.assertTrue(any(int(r["contained"]) for r in rows if r["cost"] == "51b"))
        panels = table("panels")
        comparisons = [
            r
            for r in panels
            if r["trial"] == "study" and r["plan"] == "two" and r["class"] == "Cleric"
        ]
        self.assertEqual(len(comparisons), 2)
        self.assertTrue(
            all(float(r["teamChange"]) < 0 < float(r["netChange"]) for r in comparisons)
        )
        self.assertEqual(len(panels), 150)

    def test_new_page_is_paired_and_uses_paid_slots(self):
        preview = signs_preview.dataset()
        self.assertEqual(set(preview), set(signs_preview.CLASSES))
        arms = preview["Cleric"]["guard"]
        self.assertEqual(arms["hit"]["net"], arms["announced"]["net"])
        self.assertEqual(
            (arms["hit"]["team"]["spent"], arms["announced"]["team"]["spent"]),
            (191, 89),
        )
        blind = preview["Cleric"]["first"]["hit"]["team"]
        self.assertGreater(blind["shield"], blind["spent"])
        with TemporaryDirectory() as td:
            root = Path(td)
            for name in ("summary.json", "fresh-net.csv", "fresh-teams.csv"):
                (root / name).write_bytes((report.PUBLIC / name).read_bytes())
            (root / "fresh-teams.csv").write_bytes(b"")
            with self.assertRaises(ValueError):
                signs_preview.dataset(root)

    def test_cold_decision_replay(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "outside"
            versions, runner = trial.setup(root)
            lab = trial.LAB
            play = lab.stone_days
            base = trial.scene.shield.version(versions["Cleric"], "hit")
            meta, groups = saved("paired")
            self.assertEqual(meta["runner"], runner.parent.name)
            for i, route in enumerate(trial.scene.ROUTES):
                record = next(b for b in groups[i] if b["probed"])
                parent = trial.scene.assemble(base, "guard", route)
                self.assertEqual(meta["history"][i][1], parent.name)
                run = play.jobs(
                    [*play.NODE, str(runner), str(parent)], [record["q"]], 1, 2
                )
                self.assertEqual(run, [record])
                audit.record(record, "guard", "hit", route)
                fake = deepcopy(record)
                event = next(e for e in fake["effects"] if e["type"] == "notice")
                event["notice"]["target"] = event["truth"]["target"]
                with self.assertRaises(ValueError):
                    audit.record(fake, "guard", "hit", route)
            del groups
            for label, mode, driver in [
                ("runes", "hunch", study.observer(False)),
                ("lead", "hunch", lead.driver(False)),
                ("hold", "wait", study.observer(True)),
            ]:
                parent = study.bind(trial.scene.assemble(base, "guard", "column"), mode)
                runner = lab.base.seal(root, driver) / "driver.mjs"
                meta, groups = saved(label)
                record = groups[0][0]
                self.assertEqual(meta["batches"][0][2], parent.name)
                self.assertEqual(
                    play.jobs(
                        [*play.NODE, str(runner), str(parent)], [record["q"]], 1, 2
                    ),
                    [record],
                )
                del groups
