"""Simultaneous impact and loss of concentration. Replay both orderings."""

import argparse
import json
import tempfile
from pathlib import Path

from . import expedition_review as core
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

RULE = "d67db679bf94acf7b48c4256445a997b71afc40d1690fa77c600cd2835da863d"


def build(root, base, address):
    require(not root.is_relative_to(ROOT), "external execution required")
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, address)}
    install(
        files,
        "adventure/stone_reentry.mjs",
        [
            (
                "    const before = actor.hp,",
                "    const mutedBeforeImpact=!!hush();\n    const before = actor.hp,",
            ),
            (
                "    if((hush()&&!opts.watchFire||alarm.vacant())&&actor.hp>0){",
                """    // New sounds after concentration ends are not suppressed.
    if(mutedBeforeImpact&&!hush()){
      assert.ok(actor.hp>0 && id==='cleric' && s.now<report.quiet.until);
      landing.suppressed=true;
      report.quiet.lost=s.now;
      io.step([id],'clear-coals',6,source('kitchen'),null,()=>{actor.prone=false;});
      return alarm('clear-coals',id);
    }
    if((hush()&&!opts.watchFire||alarm.vacant())&&actor.hp>0){""",
            ),
        ],
    )
    install(
        files,
        "adventure/expedition_alarm.mjs",
        [
            (
                "cue === 'landing' ? 5 : 10",
                "['landing','clear-coals'].includes(cue) ? 5 : 10",
            )
        ],
    )
    manifest = encode({k: sha(v) for k, v in files.items()})
    dest = root / sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            for k, b in files.items():
                write(Path(tmp) / "trial" / k, b)
            write(Path(tmp) / "trial/manifest.json", manifest)
            (Path(tmp) / "trial").rename(dest)
    verify_bundle(dest, dest.name)
    return dest


def audit(raw):
    rule = json.loads((ROOT / "5etools-src/data/variantrules.json").read_bytes())[
        "variantrule"
    ][199]
    require(digest(rule) == RULE, "check simultaneous effects")
    old = core.read(core.REPORT / "continuations.jsonl")
    expected = {(v["choice"], v["seed"]): v for v in old if v["plan"] == "silence"}
    require(
        len(raw) == len(expected)
        and len({(v["choice"], v["seed"]) for v in raw}) == len(raw),
        "lost participant",
    )
    diffs = []
    for row in raw:
        prior = expected[row["choice"], row["seed"]]
        lost = row["quiet"].get("lost")
        if lost is None:
            require(digest(row) == prior["witness"], "change before effect loss")
        else:
            impact = row["falls"][-1]
            require(
                impact["suppressed"]
                and lost == impact["at"]
                and impact["hp"] > 0
                and row["sound"][0]["at"] == lost + 6
                and row["sound"][0]["cue"] == "clear-coals",
                "retroactive noise",
            )
            core.check_scene(row, {"guide": False})
            require(
                [p["hp"] for p in row["final"]] == prior["hp"], "impact damage changed"
            )
            diffs.append(
                {
                    "seed": row["seed"],
                    "choice": row["choice"],
                    "before": prior["stop"],
                    "after": row["stop"],
                }
            )
    return {
        "rankEligible": False,
        "inputs": len(raw),
        "differences": diffs,
        "rule": RULE,
        "script": sha(Path(__file__).read_bytes()),
        "digest": digest(raw),
    }


def run(work, workers):
    base = work / "visible"
    require(not work.is_relative_to(ROOT), "use external work")
    root = work / "timing"
    root.mkdir(exist_ok=True)
    prior = json.loads((base / "policy.json").read_bytes())["editions"]
    attempts = core.read(base / "trials.jsonl")
    values = []
    for mode in core.run.MODES:
        ptr = prior[mode]
        path = build(root, base / ptr, ptr)
        jobs = [
            {k: r[k] for k in ("seed", "choice", "plan")}
            for r in attempts
            if r["choice"] == mode and r["plan"] == "silence"
        ]
        values.extend(
            core.run.old.jobs(
                [*core.run.old.NODE, str(core.run.SCRIPT), str(path), "journey"],
                jobs,
                workers,
                2,
            )
        )
    out = audit(values)
    write(root / "timing.jsonl", core.run.old.lines(values))
    write(root / "timing.json", encode(out))
    return out


def verify(path=core.REPORT):
    info = audit(core.read(path / "timing.jsonl"))
    require(info == json.loads((path / "timing.json").read_bytes()), "changed order")
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    print(run(args.work.resolve(), args.workers) if args.work else verify())
