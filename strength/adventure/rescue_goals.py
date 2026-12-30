"""Check the escort deadline separately from an achieved rescue. A second party outcome is not a second receipt."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import fire_receipt as fire
from strength.adventure import harbor_report as harbor
from strength.adventure import review_scope as scope
from strength.adventure import wagon_report as wagon
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_window import Checkpoint, Rescue
from strength.adventure.validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/rescue-goals-20261225"


def delivery(key, freed, at, done, still_open):
    require(
        type(done) is bool and type(still_open) is bool and not (done and still_open),
        "invalid delivery status",
    )
    require(
        (at is not None) == done
        and (
            at is None or (type(freed) is int and type(at) is int and at > freed >= 0)
        ),
        "missing escort or destination",
    )
    # There may be a record of release but no safety certificate at the cave.
    # Only the village witness in the archived audited route supplies this one.
    first = Checkpoint(key, freed or 0, ("guide",), 0, 0, 0, 0, 0)
    end = Checkpoint(key, at, first.roster, 1, 0, 0, 0, 1) if done else None
    return Rescue(first, end).escort(
        present=int(done),
        conditions_met=int(done),
        failed=int(not still_open and not done),
    )["guide"]


def escorts():
    parts = next(
        t
        for t in json.loads((wagon.PUBLIC / "proof.json").read_bytes())["files"]
        if t[0] == "entries.csv.gz"
    )
    require(parts[2] == sha((wagon.PUBLIC / parts[0]).read_bytes()), "wagon evidence")
    rows = data(wagon.PUBLIC / parts[0])
    require(len(rows) == parts[1], "missing hauls")
    groups = defaultdict(Counter)
    receipts = set()
    for t in rows:
        if t["arm"] == "two":
            continue
        key = tuple(t[k] for k in ("arm", "grid", "side", "level", "seed"))
        require(key not in receipts and t["source"] != "two", "mixed wagons")
        receipts.add(key)
        freed = int(t["release"]) if t["release"] else None
        at = int(t["atHome"]) if t["atHome"] else None
        require(bool(freed) == bool(int(t["rescued"])), "release mismatch")
        for k in ("escort", "cargo", "open", "cargoUnknown"):
            require(t[k] in ("0", "1"), "missing verdict")
        guide = delivery("/".join(key), freed, at, t["escort"] == "1", t["open"] == "1")
        cart = None if t["cargoUnknown"] == "1" else t["cargo"] == "1"
        low, high = scope.confirmed_bounds(
            "1A", int(t["level"]), {"guide": guide, "cargo": cart}
        )
        require(
            low * 4 == int(t["total"]) and (high - low) * 4 == int(t["uncertain"]),
            "double credit",
        )
        groups[key[:-1]].update(
            n=1,
            freed=int(freed is not None),
            delivered=int(guide is True),
            failed=int(guide is False),
            unresolved=int(guide is None),
            afterRelease=(at - freed) if at else 0,
            alone=int(guide is True and cart is not True),
            beforePayment=int(bool(at and t["atShop"] and at < int(t["atShop"]))),
            afterPayment=int(bool(at and t["atShop"] and at > int(t["atShop"]))),
        )
    require(
        len(receipts) == 26624 and len(groups) == 104, "unverified escort conditions"
    )
    return [
        dict(arm=a, grid=b, side=c, level=d, **stats)
        for (a, b, c, d), stats in sorted(groups.items())
    ]


def replay(registry, root=None):
    version = json.loads((harbor.PUBLIC / "inputs.json").read_bytes())["replay"]
    require(
        digest(version) == fire.REGISTRY
        and len(registry) == len(version["versions"]) == 15,
        "different harbor",
    )
    earlier = harbor.archive.restore(harbor.PUBLIC, harbor.archive.history())
    out = []
    for (name, jobs), item in zip(fire.plans(), registry, strict=True):
        orig = version["versions"][name]
        pre, updated, n, stamp = item
        records = earlier[name]
        require(
            pre == orig["edition"] != updated
            and len(updated) == 64
            and len(records) == len(jobs) == n
            and digest(jobs) == orig["plan"]
            and digest(records) == stamp == orig["records"],
            "changed outcomes",
        )
        if root is not None:
            verify_bundle(root / updated, updated)
            require(
                digest(
                    [
                        json.loads(x)
                        for x in (root / (updated + ".jsonl")).read_bytes().splitlines()
                    ]
                )
                == stamp,
                "unreplayed",
            )
        counts = Counter({f"saved{i}": 0 for i in range(4)})
        for x in records:
            value = x["saved"]
            require(
                not x["rankEligible"]
                and len(x["arrived"]) == 3
                and 0 <= value <= 3
                and sum(v is not None for v in x["arrived"]) == value,
                "unearned crossing",
            )
            counts["saved" + str(value)] += 1
        out.append(
            dict(
                group=name,
                source=pre,
                program=updated,
                n=n,
                recordDigest=stamp,
                **counts,
            )
        )
    require(sum(x["n"] for x in out) == 6000, "missing fire runs")
    return out


def tables(registry, root=None):
    return {"village": escorts(), "fire": replay(registry, root)}


def provenance():
    files = [Path(__file__), Path(fire.__file__), Path(scope.__file__)]
    files.extend(
        Path(scope.__file__).with_name(k)
        for k in ("review_goals.mjs", "fire_rescue.mjs", "rescue_window.py")
    )
    return {
        "rankEligible": False,
        "programs": {p.name: sha(p.read_bytes()) for p in files},
        "catalog": fire.REGISTRY,
        "caravans": sha((wagon.PUBLIC / "proof.json").read_bytes()),
    }


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external output",
    )
    registry = json.loads((root / "equivalent.json").read_bytes())
    evidence = tables(registry, root)
    out.mkdir()
    state = provenance()
    state["files"] = [save(out, k, rows) for k, rows in evidence.items()]
    (out / "evidence.json").write_bytes(encode(state) + b"\n")


def verify(out=PUBLIC):
    state = json.loads((out / "evidence.json").read_bytes())
    records = state.pop("files")
    require(
        state == provenance()
        and {p.name for p in out.iterdir()}
        == {"evidence.json", "village.csv", "fire.csv"},
        "wrong source",
    )
    entries = [
        [r["source"], r["program"], int(r["n"]), r["recordDigest"]]
        for r in data(out / "fire.csv")
    ]
    for (k, t), (file, n, h) in zip(tables(entries).items(), records, strict=True):
        require(
            file == k + ".csv"
            and sha((out / file).read_bytes()) == h
            and len(t) == n
            and [{p: str(q) for p, q in row.items()} for row in t] == data(out / file),
            "different " + file,
        )
    return len(entries)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
