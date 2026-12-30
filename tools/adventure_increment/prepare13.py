"""Recreate the first-insertion protocol for the hero and the two spellcasters."""

import hashlib, sys, time
from pathlib import Path
from fractions import Fraction as F
from unittest.mock import patch
from itertools import product
from strength.adventure import (
    inputs,
    source_access,
    party_edition as party,
    social_roster as roster,
)
from strength.adventure import (
    inquiry_cards,
    tier_three_cards,
    chapter_hands,
    militia_hands,
    trail_cards,
    station_cards,
    fort_cards,
    relay_hands,
)
from strength.adventure.validation import digest
from strength.adventure.chain_catalog import require
from strength.resources.cold_cards import options
from strength.storage import ROOT
from stage_opening import SUB
from tools.adventure_newcomer.roster import TABLES, read, write
from tools.adventure_newcomer.sheets import block_prior

clock = time.perf_counter_ns


def authority(key):
    cls, name, src = key.split("/")
    path = ROOT / f"5etools-src/data/class/class-{cls.lower()}.json"
    obj = read(path)
    [sub] = [
        r
        for r in obj["subclass"]
        if r["source"] == src and r["name"] == name and r["className"] == cls
    ]
    [base] = [r for r in obj["class"] if r["name"] == cls and r["source"] == src]
    levels = [
        r["classFeature"]
        for r in base["classFeatures"]
        if isinstance(r, dict) and r.get("gainSubclassFeature")
    ]
    require(min(int(r.split("|")[3]) for r in levels) == 3, "inheritance")
    features = [
        (r["name"], r["level"], digest(r))
        for r in obj["subclassFeature"]
        if r["source"] == src
        and r["classSource"] == src
        and r["subclassShortName"] == sub["shortName"]
    ]
    return dict(
        short=sub["shortName"],
        source=hashlib.sha256(path.read_bytes()).hexdigest(),
        base=digest(base),
        grant=digest(sub),
        features=features,
    )


def build(key, out):
    block_prior()
    start = clock()
    cls = key.split("/")[0]
    roles = (key, cls, "Ref")
    auth = authority(key)
    trace = []
    for lv in range(1, 21):
        identity = key if lv >= 3 else cls
        before = inputs.produce(identity, lv)
        if lv >= 3:
            access = source_access.build(key, lv)
            require(
                access["input_sha256"] == source_access.stamp(before),
                "altered starting point",
            )
            for option in before["profiles"]:
                require(
                    all(q["short"] == auth["short"] for q in option["alternatives"]),
                    "unregistered choice",
                )
            for ref in access["sources"]:
                party.read_ref(ref)
        trace.append(
            [lv, digest(before), [r[2] for r in auth["features"] if r[1] <= lv]]
        )
    compiled = clock()
    entries = []
    for role in roles:
        for lv in range(3, 21):
            for w, s in product(range(4), repeat=2):
                q = inputs.produce(role, lv, window=w, stock=s)
                v = q["profiles"]
                require(
                    abs(sum(t["weight"] for t in v) - 1) < 1e-9
                    and all(t["alternatives"] for t in v),
                    "choice mass",
                )
                entries.append(
                    [
                        role,
                        lv,
                        w,
                        s,
                        digest(q),
                        digest(v),
                        [len(t["alternatives"]) for t in v],
                    ]
                )
    packed = clock()
    selected = [(key, roster.roster()[key][0], level) for level in (7, 13)]
    opening = roster.export(selected)
    tables = {"body": inquiry_cards.collect(selected)}
    weights = []
    with inputs.full_vocabulary() as modules:
        prep = modules[2]
        try:
            with patch.dict(prep.inputs.SKILLS, roster.EXTRA):
                for mass, (card,) in options(key, 13, 0, 0):
                    mark = digest(card)
                    weights.append([str(mass), mark])
                    for label, fn in (
                        ("casts", tier_three_cards.direct),
                        ("party", chapter_hands.port),
                        ("prices", militia_hands.ordinary),
                        ("stock", trail_cards.stock),
                        ("controls", station_cards.stock),
                        ("arms", fort_cards.ordinary),
                        ("health", relay_hands.wellness),
                    ):
                        tables.setdefault(label, {})[mark] = fn(card)
        finally:
            prep.normal.cache_clear()
    require(
        len(entries) == 864 and abs(sum(F(u[0]) for u in weights) - 1) < F(1, 10**9),
        "scope",
    )
    write(
        out / "fresh.json",
        dict(identity=key, observed=entries, openings=opening, tables=tables),
    )
    end = clock()
    report = dict(
        actor=key,
        authority=auth,
        history=digest(trace),
        cards=digest(entries),
        profiles=weights,
        first=compiled - start,
        windows=packed - compiled,
        project=end - packed,
        rankEligible=False,
    )
    write(out / "card.json", report)
    print(
        key,
        len(weights),
        [(k, report[k] / 1e9) for k in ("first", "windows", "project")],
    )


def insert(src, work, out):
    import shutil

    pending = [read(work / f"role{i}" / "fresh.json") for i in range(3)]
    require(tuple(p["identity"] for p in pending) == SUB, "unknown candidates")
    replace = {p["identity"]: {(r["level"],r["source"]):r for r in p["openings"]} for p in pending}
    require(all(len(replace[p["identity"]])==len(p["openings"]) for p in pending), "duplicate profile")
    old = read(src / "hands/openings.json")
    excluded = {r["source"] for r in old if r["key"] in SUB}
    require(
        all(r["source"] not in excluded for r in old if r["key"] not in SUB),
        "shared address",
    )
    fresh = []
    for row in old:
        if row["key"] not in SUB:
            fresh.append(row)
        else:
            group = replace[row["key"]]
            require(group, "different count")
            item = group.pop((row["level"],row["source"]))
            require(item["level"] == row["level"], "different ordering")
            fresh.append(item)
    require(not any(replace.values()), "incomplete")
    write(out / "hands/openings.json", fresh)
    for k, label in TABLES.items():
        a = read(src / k / (label + ".json"))
        current = {uid: row for uid, row in dict(a).items() if uid not in excluded}
        for pack in pending:
            for uid, value in pack["tables"][k].items():
                require(uid not in current, "duplicate source")
                current[uid] = value
        require(len(current) == len(a), "missing association")
        write(
            out / k / (label + ".json"),
            sorted(current.items()) if isinstance(a, list) else current,
        )
    shutil.copytree(src / "hands/cards", out / "hands/cards")
    print("replaced", len(excluded))


if __name__ == "__main__":
    if sys.argv[1] == "replace":
        insert(*map(Path, sys.argv[2:5]))
    else:
        build(SUB[int(sys.argv[1])], Path(sys.argv[2]))
