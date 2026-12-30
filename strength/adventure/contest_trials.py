"""Paired policy controls and two separate cohorts at the same B13 contact."""

import argparse
import json
from pathlib import Path

from . import contest_edition as edition
from . import harbor_matching as match
from . import reach_trials as arrival
from . import stone_days as jobs
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import ROOT, write
from .reach_edition import CLERIC, REF, WIZARD
from .validation import digest, encode, verify_bundle


# Same Guide roll stream as the previous study. The second set of seeds
# was reserved after observing the first set. Neither set selects on combat.
def eligible(start, count):
    result = []
    for seed in range(start, start + 10000):
        if match.face(seed, "cove", "Stealth", 1) >= 10:
            result.append(seed)
            if len(result) == count:
                return result
    raise ValueError("not enough qualifying openings")


def cases(who):
    out = []

    def add(
        seed,
        peer,
        policy,
        formation="pair",
        form=True,
        method="consider",
        tag="matched",
        focus="nearest",
        casualties="together",
        cover="three-quarters",
        noise=None,
    ):
        q = match.pairs.case(seed, who, peer, 0, "lair")
        q["label"] = tag
        q["policy"]["method"] = method
        q["world"]["b13Cover"] = cover
        q["world"]["situation"] = {
            "object": "loose",
            "reply": "contest",
            "strategy": policy,
            "formation": formation,
            "form": form,
            "focus": focus,
            "casualties": casualties,
            "noise": (
                sum(arrival.d6(seed, v) for v in (0, 1)) if noise is None else noise
            ),
        }
        out.append(q)

    for _, seed in match.face_controls():
        for host in ("mixed", "bard"):
            for plan in ("observe", "escape", "recover", "clear"):
                add(seed, host, plan)
            for plan in ("recover", "clear"):
                add(seed, host, plan, "team", "prior")
            if host == "bard":
                add(seed, host, "clear", "team")
                add(seed, host, "recover", method="pace")
            if seed == match.face_controls()[-1][-1]:
                add(
                    seed,
                    host,
                    "recover",
                    "team",
                    "prior",
                    tag="unseen",
                    cover="total",
                    noise=2,
                )
    if who == WIZARD:
        for seed in eligible(9146201, 144):
            add(seed, "bard", "clear", "team", "prior", tag="exploration", noise=8)
        for seed in eligible(12104001, 128):
            for plan in ("recover", "clear"):
                add(seed, "bard", plan, "team", "prior", tag="replication", noise=8)
            add(
                seed,
                "bard",
                "clear",
                "team",
                "prior",
                tag="opponent",
                focus="caster",
                noise=8,
            )
        # Purposefully chosen from exploration for trace checks only.
        for seed in (9146242, 9146341, 9146374):
            add(
                seed,
                "bard",
                "clear",
                "team",
                "prior",
                tag="salvage",
                casualties="survivors",
                noise=8,
            )
    return out


def batches():
    for person in (REF, CLERIC, WIZARD):
        batch = cases(person)
        for mode in MODES:
            yield edition.get(person, mode), batch


def run(work, source, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "contest.json").exists(),
        "isolated work required",
    )
    index = {"sources": edition.evidence(), "groups": [], "rankEligible": False}
    for parent, batch in batches():
        child = edition.build(work, source, parent)
        print(parent["subject"], parent["mode"], child.name, len(batch), flush=True)
        rows = []
        for i in range(0, len(batch), 128):
            group = batch[i : i + 128]
            piece = work / f"{child.name}-{i}.json"
            if piece.exists():
                stamp = json.loads(piece.read_bytes())
                require(
                    stamp["plan"] == digest(group)
                    and stamp["sha"] == digest(stamp["rows"]),
                    "stale replay",
                )
                data = stamp["rows"]
            else:
                data = jobs.jobs(
                    [*jobs.NODE, str(child / "contest_observer.mjs")], group, workers, 1
                )
                write(
                    piece,
                    encode({"plan": digest(group), "rows": data, "sha": digest(data)}),
                )
            rows.extend(data)
            print(
                len(rows),
                sum(
                    bool(r["battle"]["combat"] and r["battle"]["combat"]["victory"])
                    for r in rows
                ),
                flush=True,
            )
        verify_bundle(child, child.name)
        require(
            len(rows) == len(batch)
            and all(
                (r["seed"], r["label"], r["mode"], r["rankEligible"])
                == (q["world"]["seed"], q["label"], parent["mode"], False)
                for q, r in zip(batch, rows, strict=True)
            ),
            "invalid replay order",
        )
        write(work / (child.name + ".jsonl"), jobs.lines(rows))
        index["groups"].append(
            {
                "edition": child.name,
                "parent": parent["edition"],
                "native": parent["native"],
                "manifest": json.loads((child / "manifest.json").read_bytes()),
                "plan": digest(batch),
                "records": digest(rows),
            }
        )
    write(work / "contest.json", encode(index))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    run(args.work.resolve(), args.source.resolve(), args.workers)
