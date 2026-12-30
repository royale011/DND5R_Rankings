"""Locked matched openings. Terrain, hearing and policy are separate comparisons."""

import argparse
import hashlib
import json
from pathlib import Path

from . import reach_edition as edition
from . import stone_days as runner
from .field_profiles import require
from .live_pilot import ROOT, write
from .reach_edition import CLERIC, MODES, REF, WIZARD, guide
from .validation import digest, encode, verify_bundle


def d6(n, k):
    for i in range(32):
        v = int(hashlib.sha256(encode(["2D/verbal", n, k, i])).hexdigest()[:8], 16)
        if v < 2**32 - 2**32 % 6:
            return v % 6 + 1
    raise ValueError("no hearing roll")


def plan(subject, place, selected):
    result = []

    def add(
        seed,
        host,
        cover,
        tag,
        method="consider",
        noise=None,
        reply="contest",
        item="loose",
    ):
        q = guide.pairs.case(
            seed, subject, host, 0, "lair" if cover == "open" else "regular"
        )
        q["label"] = tag
        if noise is None:
            noise = sum(d6(seed, i) for i in (0, 1))
        q["world"]["situation"] = {"object": item, "noise": noise, "reply": reply}
        q["policy"]["method"] = method
        result.append(q)

    for face, n in guide.face_controls():
        # The two extra locations reuse one early contact, one hearing
        # boundary and both orders of acting after a visible approach.
        if place != "original" and face not in (8, 10, 16, 20):
            continue
        for host in ("mixed", "bard"):
            main = subject in (REF, WIZARD if host == "mixed" else CLERIC)
            if not main and not (place == "original" and face == 20):
                continue
            for cover in ("open", "screened"):
                add(n, host, cover, "paired")
                if selected:
                    add(n, host, cover, "paired", "walk")
                    add(n, host, cover, "paired", "pace")
            if not selected or subject == REF or not main or face != 20:
                continue
            if place != "raised":
                for roll in range(2, 13):
                    add(n, host, "screened", "audibility", noise=roll)
            if place == "original":
                for reply in ("hail", "unknown"):
                    add(n, host, "screened", "reaction", noise=12, reply=reply)
                for item in ("buried", "blocked", "heavy", "unknown"):
                    add(n, host, "screened", "target", noise=2, item=item)
                add(n, host, "screened", "expired", method="wait", noise=2)
                add(n, host, "open", "ordinary-sight", noise=2)
    return result


def batches():
    for subject in (WIZARD, CLERIC, REF):
        for selected in (True, False):
            for place in guide.PLACES:
                jobs = plan(subject, place, selected)
                for mode in MODES:
                    yield subject, place, selected, mode, jobs


def run(work, source, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "reach.json").exists(),
        "external child required",
    )
    work.mkdir(exist_ok=True, parents=True)
    sources = edition.sources()
    for chosen in (True, False):
        candidate = work / edition.PACKS[chosen]
        if not candidate.exists():
            candidate = edition.packet(work, chosen)
        verify_bundle(candidate, edition.PACKS[chosen])
    versions = {}
    manifest = []
    for subject, place, b, mode, jobs in batches():
        parent = edition.spec_for(source, subject, place, mode)
        key = (parent["native"], b)
        if key not in versions:
            versions[key] = edition.enroll(work, source, parent, b)
        actors = versions[key]
        child = edition.build(work, source, parent, b, actors)
        print(
            len(manifest) + 1,
            len(jobs),
            subject,
            place,
            b,
            mode,
            child.name,
            flush=True,
        )
        path = work / (child.name + ".jsonl")
        stamp = work / (child.name + ".stamp")
        if path.exists():
            rows = list(map(json.loads, path.read_bytes().splitlines()))
            require(
                json.loads(stamp.read_bytes())
                == [child.name, digest(jobs), digest(rows)],
                "expired replay",
            )
        else:
            rows = runner.jobs(
                [*runner.NODE, str(child / "verify.mjs"), str(child)], jobs, workers, 2
            )
        verify_bundle(child, child.name)
        require(
            len(rows) == len(jobs)
            and all(
                (
                    r["team"]["subject"],
                    r["team"]["partner"],
                    r["seed"],
                    r["grid"]["mode"],
                    r["label"],
                    r["rankEligible"],
                )
                == (
                    subject,
                    q["world"]["partner"],
                    q["world"]["seed"],
                    mode,
                    q["label"],
                    False,
                )
                for r, q in zip(rows, jobs, strict=True)
            ),
            "different opening",
        )
        if not path.exists():
            write(path, runner.lines(rows))
            write(stamp, encode([child.name, digest(jobs), digest(rows)]))
        manifest.append(
            {
                "subject": subject,
                "place": place,
                "selected": b,
                "mode": mode,
                "native": actors.name,
                "packet": edition.PACKS[b],
                "parent": parent["edition"],
                "edition": child.name,
                "files": json.loads((child / "manifest.json").read_bytes()),
                "plan": digest(jobs),
                "records": digest(rows),
            }
        )
    write(
        work / "reach.json",
        encode({"rankEligible": False, "sources": sources, "groups": manifest}),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.work.resolve(), a.source.resolve(), a.workers)
