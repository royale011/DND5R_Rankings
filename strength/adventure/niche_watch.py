"""Check the response from real posts. Keep the action clock separate from hearing."""

import gzip
import json
import sys
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

from . import grid_policy as grid
from . import niche_ledger as log
from . import niche_patrol as watch
from . import niche_proof as proof
from .chain_catalog import require
from .ritual_trials import record
from .validation import digest


def movement(a, b):
    signal = [(j, m) for j, m in enumerate(b["trace"]) if m["type"] == "inspect-noise"]
    require(len(signal) == 1, "missing patrol")
    j, m = signal[0]
    orig = log.run.anchor(a)
    require(
        a["q"] == b["q"]
        and a["trace"][:j] == b["trace"][:j]
        and orig["leave"] == m["time"] == log.run.anchor(b)["leave"],
        "prior intervention",
    )
    require(
        not orig["cues"]["warned"]
        and orig["shade"]
        and orig["contact"] == log.run.anchor(b)["contact"]
        and orig["cues"] == log.run.anchor(b)["cues"]
        and "Ripper" in proof.entry(a)[1]["active"],
        "abandoned setup",
    )
    noise = next(
        t for t in orig["cues"]["traces"] if t["heard"] and t["when"] <= m["time"] - 6
    )
    require(
        m["source"] == noise["kind"]
        and noise["when"] == m["heard"] == m["arrival"] - 6
        and m["arrival"] <= m["time"],
        "earlier than hearing",
    )
    require(proof.entry(a)[1] == proof.entry(b)[1], "changed room")
    log.day.timeline.episodes(b)
    return m


def path(mode, floor, move, guards):
    available = (
        floor
        - {tuple(proof.HOME[k][1]) for k in guards if k != "Ripper"}
        - {proof.FIRE, proof.MOUTH}
    )
    positions = list(map(tuple, move["path"]))
    grid.consistent(
        positions[0] == (23, 14)
        and positions[-1] == (20, 11)
        and set(positions) <= available,
        "investigator not on the floor",
    )
    diagonal = 0
    for (x, y), (i, j) in pairwise(positions):
        grid.consistent(
            max(abs(i - x), abs(j - y)) == 1 and (x, j) in floor and (i, y) in floor,
            "investigation cut wall",
        )
        diagonal += int(x != i and y != j)
    paid = 5 * (len(positions) - 1 + (diagonal // 2 if mode == "alternating" else 0))
    grid.consistent(move["used"] == paid <= move["speed"] == 40, "unpaid investigation")


def collect(home, folder, partial=False):
    refs = log.run.prior.selected()
    probes = log.recover(home)
    meta = {"geometry": {}, "blocks": {}}
    data = []
    trail = []
    for base in ("sample", "roles"):
        for label, phase, rows, parent, out, prog in watch.packages(home, folder, base):
            source = base + "/" + label
            floor = log.day.previous.book.evidence.floor(out, prog.name)
            groups = defaultdict(dict)
            stamps = []
            for k, orig in rows.items():
                fp = log.run.address(out, prog, k)
                if partial and not fp.exists():
                    continue
                if base == "roles":
                    raw = log.run.address(folder / base, parent, k)
                    orig = json.loads(gzip.decompress(raw.read_bytes()))["baseline"]
                block = json.loads(gzip.decompress(fp.read_bytes()))
                old = block["baseline"]
                check = movement(orig, old)
                c = refs[k]
                side = c["side"]
                require(
                    not block["same"]
                    and set(block["arms"]) == {"-".join(v) for v in watch.PROBE},
                    "unexpected aliases",
                )
                for key, x in ({"first": old} | block["arms"]).items():
                    point = proof.inspect(old, x, key, side) if key != "first" else None
                    require(
                        next(z for z in x["trace"] if z["type"] == "inspect-noise")
                        == check,
                        "different wolf",
                    )
                    log.prior.SCOUT.review.proof.verify(
                        x, probes[log.prior.SCOUT.review.book.v.address(x), side], side
                    )
                    idx = c["level"], c["seed"], c["face"], key
                    bucket = groups[c["grid"]]
                    require(idx not in bucket, "overlap")
                    bucket[idx] = (x, point, check, proof.entry(orig)[1]["active"])
                    suffix = ("lead/" if base == "roles" else "") + key
                    plan = "wolf/" + suffix
                    row = log.make(k, key, x, phase, key, point)
                    data.append(row | {"choice": plan, "actual": plan})
                    trail.append(
                        {"leaf": k, "key": plan, "move": check, "point": point}
                    )
                stamps.append([k, digest(block)])
            if stamps:
                keys = set().union(*(s.keys() for s in groups.values()))

                def audit(mode, ident, payload, floor=floor):
                    if payload is None:
                        return
                    x, m, move, occupants = payload
                    path(mode, floor, move, occupants)
                    log.prior.SCOUT.review.proof.field(mode, floor, x)
                    if m:
                        proof.geometry(floor, mode, m["study"], wolf=True)

                meta["geometry"][source] = grid.choose(
                    {g: {i: groups[g].get(i) for i in keys} for g in grid.MODES}, audit
                )
                meta["blocks"][source] = [len(stamps), digest(stamps), prog.name]
                print("guard", source, len(stamps), flush=True)
    return {"rows": data, "views": trail, "meta": meta}


if __name__ == "__main__":
    home, root = map(Path, sys.argv[1:3])
    partial = "partial" in sys.argv
    result = collect(home, root, partial)
    if not partial:
        record(root, "inspected-guard", result)
    print(len(result["rows"]))
