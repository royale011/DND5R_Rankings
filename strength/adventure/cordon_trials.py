"""Only the real interruptions need new combat. Verify their old witnesses before counting a turn."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import afterguard_report as old
from . import cordon_edition as edition
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

parent = edition.parent
PLANS = {
    "search": ("search", "spells"),
    "guard": ("guard", "spells"),
    "rays": ("search", "rays"),
    "darts": ("search", "darts"),
}


def inputs(work):
    info = old.public()
    for who in parent.entry.outer.SUBJECTS:
        for name in ("prior", "repeat", "one", "now"):
            if name in ("prior", "repeat"):
                f = who + "-" + name + ".json.gz"
                folder = "react"
                pin = info["workshop"]["raw"][f]
            else:
                f = who + ".json.gz"
                folder = "early" if name == "now" else "oneRound"
                pin = info["entry"][name]["raw"][who]
            rows = json.loads(gzip.decompress((work / folder / f).read_bytes()))
            require(digest(rows) == pin, "wrong parent record " + name)
            for b in rows:
                if b["q"]["hand"] == "current":
                    yield b


def key(q):
    return q["who"], q["seed"], q["grid"], q.get("arrangement", "evade" if q["openCover"] else q["gate"])


def receipt(r):
    return r["prefix"]["response"]


def verify(b, prior):
    r, old = receipt(b), receipt(prior)
    require(
        r["loss"] == old["loss"]
        and r["volley"] == old["volley"]
        and b["begin"] == prior["begin"]
        and b["epoch"] == prior["epoch"]
        and b["watch"] == prior["watch"]
        and b["q"]["hand"] == "current"
        and b["prepaid"] == prior["prepaid"]
        and b["before"] == prior["before"],
        "earlier action changed",
    )
    require(
        not b["rankEligible"]
        and b["withdrawal"]["deadline"] == 30
        and b["goal"]["at"] <= 30
        and b["stop"] in ("sheltered", "observed"),
        "bad clock",
    )


def execute(program, actor, qs, n):
    # Three compact rows fit within a worker's checked output cap.
    run = parent.entry.outer.core.prior.field.LAB.stone_days
    lines = run.jobs([*run.NODE, str(program), str(actor)], qs, n, 3)
    rows = [json.loads(gzip.decompress(base64.b64decode(v, validate=True))) for v in lines]
    require([r["q"] for r in rows] == qs, "moved opening")
    return rows


def run(base, work, out, n, plans):
    require(
        not out.exists() and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (base, work, out)),
        "external runs only",
    )
    require(len(set(plans)) == len(plans) and set(plans) <= PLANS.keys() and plans, "unregistered plan")
    out.mkdir()
    before = {key(r["q"]): r for r in inputs(work) if "loss" in receipt(r)}
    require(len(before) == 1410, "incorrect set of interruptions")
    program = edition.driver(out)
    print(len(before), program.parent.name, flush=True)
    count = 0
    for who, origin in parent.entry.actors(base).items():
        for changed, initial in ((True, parent.entry.variant(origin)), (False, origin)):
            version = edition.actor(initial)
            tasks = [
                b["q"]
                for k, b in sorted(before.items())
                if k[0] == who and ("arrangement" in b["q"]) == changed
            ]
            for policy in plans:
                order, rule = PLANS[policy]
                qs = [{**q, "pursuit": order, "volley": rule, "evade": True} for q in tasks]
                label = f"{who}-{int(changed)}-{policy}"
                rows = execute(program, version, qs, n)
                for b in rows:
                    verify(b, before[key(b["q"])])
                (out / (label + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
                count += len(rows)
                print(label, len(rows), digest(rows), flush=True)
            verify_bundle(version, version.name)
    verify_bundle(program.parent, program.parent.name)
    require(count == len(plans) * 1410, "incomplete reaction")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]), sys.argv[5:])
