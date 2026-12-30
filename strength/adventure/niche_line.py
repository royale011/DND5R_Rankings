"""Check the queue from the last common point before assigning the light."""

import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

from . import niche_ledger as log
from . import niche_proof as proof
from . import niche_role as rotate
from . import turn_population_report as prior
from .chain_catalog import require
from .return_verify import meeting
from .ritual_trials import record
from .validation import digest


def lineup(a, b):
    require(
        b["q"] == a["q"] | {"nicheLead": "rogue"}
        and meeting(a) == meeting(b)
        and all(
            a[k] == b[k]
            for k in ("road", "survey", "west", "obstacles", "contact", "h6last", "h6")
        ),
        "different expedition",
    )
    la, lb = rotate.line(a), rotate.line(b)

    def earlier(x):
        i = next(
            i
            for i, m in enumerate(x["trace"])
            if m["type"] in ("lamp", "shade", "lineup")
        )
        return x["trace"][:i]

    require(
        lb
        and la
        and la["kind"] == lb["kind"] == "Light"
        and la["shade"]
        and lb["shade"]
        and earlier(a) == earlier(b),
        "different climb",
    )
    require(
        lb["order"] == ["rogue"] + [v for v in la["order"] if v != "rogue"]
        and lb["head"] == "rogue",
        "lost place",
    )
    logs = b["trace"]
    index = logs.index(lb)
    lamp, shade = logs[index - 2 : index]
    require(
        lamp["type"] == "lamp"
        and lamp["from"] == "cleric"
        and lamp["to"] == "rogue"
        and shade["type"] == "shade"
        and shade["id"] == "rogue"
        and lamp["time"] + 6 == shade["time"] == lb["time"]
        and la["time"] == lb["time"]
        and la["light"] == lb["light"],
        "impossible light",
    )
    require(
        [x for x in a["receipts"] if x["at"] <= la["time"]]
        == [x for x in b["receipts"] if x["at"] <= lb["time"]],
        "changed prior freight",
    )
    # Check the independent die address, including allies who fail their
    # climb and therefore never make it to the observation.
    up = [x for x in logs if x["type"] == "shaft" and x["direction"] == "up"]
    require(up and up[0]["who"] == "rogue", "wrong first climber")
    for v in up:
        k = b["q"]["seed"]
        roll = proof.roll(k, 20, "crag-deal", "shaft", "up", v["who"], v["attempt"])
        require(
            roll == v["die"]
            and v["damage"]
            == (
                proof.roll(k, 6, "crag-deal", "fall", "up", v["who"], v["attempt"])
                if roll + v["bonus"] <= 5
                else 0
            ),
            "wrong ascent",
        )
    log.day.timeline.episodes(b)


def run(source, folder, partial=False):
    root = folder / "roles"
    roster = log.run.prior.selected()
    probes = log.recover(source)
    meta = {"geometry": {}, "blocks": {}}
    data = []
    views = []
    for label, base, phase, group in rotate.choose(source):
        prog = rotate.assemble(base, phase, root)
        floor = log.day.previous.book.evidence.floor(root, prog.name)
        shots = defaultdict(dict)
        stamps = []
        for key, a in group.items():
            fp = log.run.address(root, prog, key)
            if not fp.exists() and partial:
                continue
            z = json.loads(gzip.decompress(fp.read_bytes()))
            b = z["baseline"]
            lineup(a, b)
            orig = roster[key]
            side = orig["side"]
            active = log.run.anchor(b)
            plans = {"-".join(v) for v in rotate.PLANS}
            expect = plans if active else set()
            require(
                set(z["arms"]) | set(z["same"]) == expect
                and not set(z["arms"]) & set(z["same"])
                and set(z["same"].values()) <= set(z["arms"]),
                "missing role",
            )
            tests = {"first": b} | z["arms"]
            readings = {}
            for name, x in tests.items():
                p = proof.inspect(b, x, name, side) if name != "first" else None
                prior.SCOUT.review.proof.verify(
                    x, probes[prior.SCOUT.review.book.v.address(a), side], side
                )
                ident = orig["level"], orig["seed"], orig["face"], name
                h = shots[orig["grid"]]
                require(ident not in h, "duplicate role branch")
                h[ident] = x, p
                readings[name] = p
                if p:
                    views.append({"leaf": key, "key": "lead/" + name, "point": p})
            for name in ("first", *sorted(plans)):
                src = z["same"].get(name, name) if active else "first"
                p = readings[src]
                if active and name != src:
                    require(
                        name == "embers-press"
                        and src == "embers-regular"
                        and p
                        and p["study"]["route"] != "back",
                        "cannot reuse withdrawal",
                    )
                row = log.make(key, name, tests[src], phase, src, p)
                data.append(row | {"choice": "lead/" + name, "actual": "lead/" + src})
            stamps.append([key, digest(z)])
        if stamps:
            keys = set().union(*(s.keys() for s in shots.values()))

            def audit(mode, idx, payload, area=floor):
                if payload is None:
                    return
                x, p = payload
                prior.SCOUT.review.proof.field(mode, area, x)
                if p:
                    proof.geometry(area, mode, p["study"])

            meta["geometry"][label] = proof.grid.choose(
                {m: {k: shots[m].get(k) for k in keys} for m in proof.grid.MODES}, audit
            )
            meta["blocks"][label] = [len(stamps), digest(stamps), prog.name]
            print("roles", label, len(stamps), flush=True)
    return {"rows": data, "views": views, "meta": meta}


if __name__ == "__main__":
    source, root = map(Path, sys.argv[1:3])
    partial = "partial" in sys.argv
    result = run(source, root, partial)
    if not partial:
        record(root, "inspected-roles", result)
    print(len(result["rows"]), len(result["views"]))
