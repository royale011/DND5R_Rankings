"""Reconcile the closed sample and the entire station roster before producing any public numbers."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import afterguard_cases as cases
from .chain_catalog import require
from .validation import digest


def ledger(earlier, later, keys):
    first = json.loads((earlier / "sums.json").read_bytes())
    final = json.loads((later / "sums.json").read_bytes())
    require(
        digest(first) == cases.parent.patrol_review.public()["roster"]
        and digest(final) == cases.parent.public()["full"]["raw"],
        "signed parents required",
    )
    originals = {}
    waiting = set()
    indices = {k: j for j, k in enumerate(keys)}
    require(len(indices) == len(keys) == 548, "ambiguous identity")
    for s, batch in first:
        for j, m, _, _, arms in batch:
            prior = arms[2]
            loc = s, j, m
            require(loc not in originals, "duplicate original")
            originals[loc] = (prior, prior[0], prior[1], prior[4], 0)
            if not prior[4]:
                waiting.add(loc)
    for s, key, m, policy, record in final:
        loc = s, indices[tuple(key)], m
        waiting.remove(loc)
        original = originals[loc]
        require(policy == "hold" and original[0] == record[1], "mismatched earlier combat")
        if record[-1]:
            end = record[-1]["wait"]
            originals[loc] = (original[0], end["safe"], end["dead"], end["met"], int(bool(record[4])))
    require(not waiting, "missing previous continuation")
    return originals


def gather(sources):
    data = {}
    for root in sources:
        for s, j, m, changed, r in json.loads((root / "sums.json").read_bytes()):
            loc = s, j, m
            require(
                loc not in data and not r["dead"] & r["team"] and 0 <= r["dead"] | r["team"] <= 15,
                "duplicate or invalid state",
            )
            require(0 <= r["freed"] <= r["saves"] and (not changed or r["early"] > 0), "no reason for change")
            require(
                r["end"] in ("cleared", "fallen", "window")
                and (
                    not r["met"]
                    or (
                        r["end"] == "cleared"
                        and not r["out"]
                        and r["team"] >> r["actor"] & 1
                        and r["canWait"]
                        and r["at"] > r["ticks"]
                    )
                ),
                "unsupported delivery",
            )
            data[loc] = [changed, r]
    return data


def collect(files, earlier, later, old, sources, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (earlier, later, old, *sources, out)),
        "external runs",
    )
    jobs, *_ = cases.trial.load(files[:-1], files[-1], "whole")
    keys = [k for k, _ in jobs]
    originals = ledger(earlier, later, keys)
    seats = {s: t.index(0) for s, t, _ in cases.trial.cases("whole")}
    data = gather(sources)
    require(data.keys() == originals.keys() and len(seats) == 572, "incomplete station sample")
    checks = json.loads((old / "sums.json").read_bytes())
    index = {k: j for j, k in enumerate(keys)}
    audit = {(s, index[tuple(k)], m): r for s, k, m, r in checks}
    require(len(audit) == len(checks) and audit.keys() <= data.keys(), "duplicate settlement")
    follow = defaultdict(list)
    joined = []
    for loc, (changed, r) in sorted(data.items()):
        s, j, m = loc
        first, safe, dead, met, home = originals[loc]
        prior = audit.get(loc)
        require((not met or prior) and (not prior or prior["before"] == met), "unreconciled opening")
        # A missed save before departure can change either the first
        # combat or the rest of the encounter. A post-combat rescue
        # does not change any preceding death or resource payment.
        if not r["saves"]:
            require(
                (safe, dead, home) == (r["team"], r["dead"], r["out"])
                and (r["end"] == "cleared") == bool(prior),
                "unexplained body or evacuation",
            )
            require((prior["met"] if prior else met) == r["met"], "unexplained meeting")
        if r["end"] == "cleared" and (r["saves"] or r["out"] or not prior):
            follow[s].append([j, m, r, first])
        joined.append([s, j, m, seats[s], safe, dead, met, home, first[7], changed, r])
    out.mkdir()
    (out / "sums.json").write_text(json.dumps(joined, separators=(",", ":")))
    for s, v in follow.items():
        (out / f"{s}.json").write_text(json.dumps(v, separators=(",", ":")))
    print(len(joined), sum(map(len, follow.values())), digest(joined), digest(checks))


if __name__ == "__main__":
    *files, earlier, later, old, sources, out = map(Path, sys.argv[1:])
    collect(files, earlier, later, old, [sources / p for p in ("base", "other")], out)
