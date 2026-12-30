"""Review the causal triggers for each 2D team, in event rather than timestamp order."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import recovery_run as gate
from . import relief_response as study
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

BASE = "5etools-src/data/adventure/adventure-drde-bts.json"
PINS = {
    5: "58a5c94b37ea1b60f85132ea25c20f503ac8074a864e12759a434dcbeb3cb3ca",
    6: "334be09ef2ea8b821295912738056725a2166dc19eabb53a845ad77e14e3d537",
}
TEAM = {"wizard", "cleric", "warlock", "rogue"}


def inspect(row, mode):
    require(mode in study.MODES and not row["rankEligible"], "unauthorized branch")
    time = -1
    seq = -1
    water = False
    volunteers = False
    relay = None
    started = None
    roll = None
    for e in row["flow"]:
        require(e["step"] > seq and e["at"] >= time, "reordered actions")
        time = e["at"]
        seq = e["step"]
        if e["act"] == "rally":
            require(
                e["id"] in TEAM and roll is None and e["passed"] == (e["total"] >= 12),
                "bad Influence",
            )
            roll = e
            if e["passed"]:
                water = True
            if e["passed"] or mode not in ("strict", "tavern-strict"):
                volunteers = True
        elif e["act"] == "onsite":
            require(e["id"] in TEAM, "false PC rescue")
            water = True
        elif e["act"] == "rain":
            require(e["id"] in TEAM and e["rank"] >= 3, "unpaid rain")
            volunteers = True
            if mode in ("previous", "rain"):
                water = True
        elif e["act"] == "volunteer":
            require(e["id"].startswith("rescuer-") and volunteers, "unprompted rescue")
            if not water:
                relay = e
        elif e["act"] == "water":
            require(e["id"].startswith("bucket-") and not started, "not first bucket")
            require(
                water or (mode == "previous" and relay is not None),
                "no authorized bucket crew",
            )
            started = "indirect" if not water else "direct"
        else:
            raise ValueError("unknown activity")
    require(
        sum(at is not None for at in row["arrived"]) == row["saved"], "unverified exits"
    )
    if row["label"] == "declined":
        require(
            not row["flow"] and row["lost"] == 3 and not row["saved"], "unearned rescue"
        )
    if row["brief"] is not None:
        require(
            not row["remaining"] and row["fireOut"] and row["state"] == "clear",
            "briefed before fire resolved",
        )
    if row["vane"]:
        require(
            row["brief"] is not None and all(t is not None for t in row["installed"]),
            "false restoration",
        )
    if mode.startswith("tavern"):
        require(
            not any(t.startswith("house-") for t in row["remaining"]), "extra barrier"
        )
    return {
        "failed": bool(roll and not roll["passed"]),
        "indirect": started == "indirect",
        "launched": bool(started),
    }


def report(index, values):
    chapter = json.loads((ROOT / BASE).read_bytes())["adventureData"][0]["data"][1][
        "entries"
    ]
    require(all(digest(chapter[k]) == v for k, v in PINS.items()), "re-read chapter")
    original, extra = study.conditions()
    past = {(x["seed"], x["label"]): x for x in gate.read(study.EVIDENCE)}
    old = set(past)
    require(
        len(old) == len(original) and len({x["world"]["seed"] for x in extra}) == 64,
        "change in openings",
    )
    pos = {}
    summary = {}
    for mode in study.MODES:
        inputs = (
            original + extra
            if mode in ("previous", "separated")
            else [x for x in original if x["label"] in study.TOPICS] + extra
        )
        entries = [r for r in values if r["mode"] == mode]
        require(
            [(x["seed"], x["label"]) for x in entries]
            == [(v["world"]["seed"], v["label"]) for v in inputs],
            "different cases",
        )
        seen = {}
        for r in entries:
            key = r["seed"], r["label"]
            require(key not in seen, "duplicate trial")
            if mode == "previous" and key in past:
                q = past[key]
                require(
                    all(
                        q[k] == r[k]
                        for k in [
                            "vane",
                            "arrived",
                            "saved",
                            "lost",
                            "gaps",
                            "installed",
                            "brief",
                        ]
                    )
                    and q["relief"]["state"] == r["state"]
                    and q["witness"] == r["original"],
                    "prior edition changed",
                )
            seen[key] = inspect(r, mode)
            pos[mode, key] = r
        old_rows = [r for r in entries if (r["seed"], r["label"]) in old]
        result = {
            "total": len(entries),
            "old": len(old_rows),
            "fresh": len(entries) - len(old_rows),
        }
        for tag, match in [("old", True), ("fresh", False)]:
            for label in study.TOPICS:
                rr = [
                    r
                    for r in entries
                    if r["label"] == label and (((r["seed"], label) in old) == match)
                ]
                require(len(rr) == (32 if match else 64), "wrong comparison group")
                status = [seen[r["seed"], label] for r in rr]
                result[tag + "/" + label] = {
                    "n": len(rr),
                    "rallyFailed": sum(v["failed"] for v in status),
                    "unauthorized": sum(v["indirect"] for v in status),
                    "buckets": sum(v["launched"] for v in status),
                    "spells": sum(
                        any(t["act"] == "rain" for t in r["flow"]) for r in rr
                    ),
                    "fullRescue": sum(r["saved"] == 3 for r in rr),
                    "dead": sum(r["lost"] for r in rr),
                    "people": sum(r["saved"] for r in rr),
                    "tavernOut": sum(r["fireOut"] for r in rr),
                    "briefed": sum(r["brief"] is not None for r in rr),
                    "installed": sum(r["vane"] is True for r in rr),
                    "unknown": sum(r["vane"] is None for r in rr),
                }
        summary[mode] = result
    require(
        index["source"] == study.PARENT
        and not index["rankEligible"]
        and index["results"] == digest(values)
        and len(pos) == len(values),
        "bad measurement index",
    )
    changes = []
    for (mode, key), x in pos.items():
        if mode == "previous":
            continue
        before = pos["previous", key]

        def common(r):
            return next((a for a in r["flow"] if a["act"] == "rally"), None)

        require(common(before) == common(x), "changed decision before the first call")
        if mode == "separated" and any(
            x[k] != before[k] for k in ["brief", "arrived", "saved", "vane", "lost"]
        ):
            changes.append(
                {
                    "seed": x["seed"],
                    "label": x["label"],
                    "old": key in old,
                    "fromValue": before["vane"],
                    "toValue": x["vane"],
                    "people": x["saved"],
                    "remaining": x["remaining"],
                }
            )
    return {
        "rankEligible": False,
        "measurement": digest(values),
        "conditions": summary,
        "changes": changes,
        "source": {str(k): v for k, v in PINS.items()},
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in ("relief_response.py", "relief_ledger.py", "feedback_edition.py")
        },
    }


def generate(work):
    require(not work.is_relative_to(ROOT), "external output")
    index = json.loads((work / "runs.json").read_bytes())
    rows = []
    for mode in study.MODES:
        h = index["editions"][mode]
        verify_bundle(work / h, h)
        rows.extend(dict(mode=mode, **r) for r in gate.read(work / (mode + ".jsonl")))
    info = report(index, rows)
    write(work / "public/relief.jsonl", gate.batch.lines(rows))
    write(work / "public/relief-inputs.json", encode(index))
    write(
        work / "public/relief.json",
        (
            json.dumps(info, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode(),
    )
    return info


def verify(where=gate.PUBLIC):
    result = report(
        json.loads((where / "relief-inputs.json").read_bytes()),
        gate.read(where / "relief.jsonl"),
    )
    require(
        result == json.loads((where / "relief.json").read_bytes()),
        "changed response evidence",
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    args = p.parse_args()
    r = generate(args.work.resolve()) if args.work else verify()
    print(Counter(v["label"] for v in r["changes"]))
