"""A bounded first-turn cost test, not a prerequisite for guessing from the hum."""

import argparse
import json
from pathlib import Path

from . import signs_edition as scene
from . import signs_trials as source
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PLANS = ("hunch", "cover", "look", "silent", "gesture")


def bind(folder, plan):
    require(plan in (*PLANS, "wait", "two"), "unknown investigation choice")
    files = source.LAB.base.files(folder)
    cfg = json.loads(files["exit.json"])
    study = scene.kit.stock.read("actions.json")["action"][41]
    require(
        study["name"] == "Study"
        and study["source"] == "XPHB"
        and "Arcana" in str(study["entries"]),
        "unknown Study",
    )
    cfg["rules"]["Study"] = {
        "ref": "5etools-src/data/actions.json#/action/41",
        "row": study,
        "sha256": digest(study),
    }
    files["exit.json"] = encode(cfg)
    settings = json.loads(files["orders.json"])
    require(settings["route"] == "column", "foreign strategy")
    settings["inquiry"] = plan
    files["orders.json"] = encode(settings)
    install(
        files,
        scene.EXIT,
        [
            (
                "    const retreat=simple(",
                (HERE / "signs_study.js.inc")
                .read_text()
                .replace("if(SHARE)", "if(" + json.dumps(plan == "gesture") + ")")
                + "\n    const retreat=simple(",
            ),
            ("adapters:[rapid,", "adapters:[study,rapid,"),
        ],
    )
    return source.LAB.base.seal(folder.parent, files)


def observer(wait=False):
    files = scene.driver()
    install(
        files,
        "driver.mjs",
        [
            ("const {route:assignment}", "const {route:assignment,inquiry}"),
            (
                "    items: [],",
                "    items: [],adjacent:{wizard:'pillar-west',cleric:'pillar-west',warlock:'pillar-west'},",
            ),
            (
                "    const here = h.player.view(id).observation.visible;",
                """    const here = h.player.view(id).observation.visible;
    if(t.round===0 && here.room==='13'){
      if(inquiry==='cover' && id==='wizard') {
        assert.ok(spend(find('life-dodge')));
        h.end();
        return;
      }
      const first=id==='wizard' && inquiry==='look';
      if((first || inquiry==='silent' || inquiry==='gesture') &&
          spend(find('examine-runes'))){
        h.end();
        return;
      }
    }""",
            ),
            (
                "['notice','tested-shell'",
                "['vessel-test','studied','notice','tested-shell'",
            ),
        ],
    )
    if wait:
        install(
            files,
            "driver.mjs",
            [
                (
                    "if(t.round===0 && here.room==='13'){",
                    "if(t.round<(inquiry==='two'?2:1) && here.room==='13'){",
                ),
                (
                    "inquiry==='cover' && id==='wizard'",
                    "!stoppedHere(here) && find('life-dodge')",
                ),
            ],
        )
    return files


def run(root, workers, pilot=False, wait=False):
    require(
        not root.exists() and not root.is_relative_to(ROOT),
        "new external folder required",
    )
    originals, _ = source.setup(root)
    entry = source.LAB.base.seal(root, observer(wait)) / "driver.mjs"
    labels = []
    for who, base in originals.items():
        parent = scene.assemble(scene.shield.version(base, "hit"), "guard", "column")
        rows = source.queries("fresh", who)
        if pilot:
            rows = rows[:4]
        for plan in ("wait", "two") if wait else PLANS:
            actor = bind(parent, plan)
            actual = source.LAB.stone_days.jobs(
                [*source.LAB.stone_days.NODE, str(entry), str(actor)], rows, workers, 2
            )
            verify_bundle(actor, actor.name)
            require([r["q"] for r in actual] == rows, "misordered study")
            labels.append([who, plan, actor.name, digest(actual)])
            print(who, plan, len(rows), flush=True)
            write(
                root / (who + "-" + plan + ".jsonl"),
                source.LAB.stone_days.lines(actual),
            )
    write(
        root / "manifest.json",
        encode(
            {
                "pilot": pilot,
                "rankEligible": False,
                "driver": entry.parent.name,
                "batches": labels,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--wait", action="store_true")
    a = p.parse_args()
    run(a.out.resolve(), a.workers, a.pilot, a.wait)
