"""Verify both complete rulers, then publish retraceable conditional results."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import outpost_report as old
from . import pursuit_audit as audit
from . import pursuit_score as score
from . import pursuit_support as extra
from . import pursuit_trials as main
from .burden_report import compact
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = old.PUBLIC.parent / "pursuit-20261218"
STAGES = {"main": main, "extra": extra}


def programs():
    return {
        p.name: sha(p.read_bytes())
        for p in HERE.glob("pursuit_*")
        if p.suffix in (".mjs", ".py", ".inc")
    }


def pins():
    read = main.field.burden_sheets.read
    rules = read("spells/spells-xphb.json")["spell"]
    book = read("book/book-xdmg.json")["bookData"][0]["data"]
    monsters = read("bestiary/bestiary-mm.json")["monster"]
    mage = monsters[33]
    shell = monsters[238]
    require(
        shell["name"] == "Iron Golem"
        and shell["size"] == ["L"]
        and shell["speed"]["walk"] == 30
        and mage["name"] == "Archmage"
        and mage["speed"]["walk"] == 30,
        "changed chassis",
    )
    require(all(rules[k]["name"] == v for k, v in main.SPELLS.items()), "changed spell")
    require(rules[350]["entries"][2]["rows"][1][-1] == "01-00", "token accuracy")
    back = (old.PUBLIC / "summary.json").read_bytes()
    upstream = json.loads(back)
    require(
        upstream["programs"] == old.programs() and upstream["sources"] == old.pins(),
        "rescan previous room",
    )
    return {
        "prior": sha(back),
        "spell": {
            str(k): digest(rules[k]) for k in [36, 79, 99, 125, 200, 217, 309, 350]
        },
        "mageHand": digest(read("spells/spells-phb.json")["spell"][210]),
        "border": digest(book[5]["entries"][6]["entries"][15]),
        "bestiary": {v["name"]: digest(v) for v in [mage, shell, monsters[142]]},
        "entrance": digest(
            read("adventure/adventure-wdmm.json")["adventureData"][0]["data"][0]
        ),
        "movement": digest(read("book/book-xphb.json")["bookData"][0]["data"][1]),
        "terrain": {
            str(k): digest(read("variantrules.json")["variantrule"][k])
            for k in (53, 180, 200)
        },
        "parent": {
            p.name: sha(p.read_bytes())
            for p in [
                old.HERE / f
                for f in (
                    "escape_map.py",
                    "grid_policy.py",
                    "passage_audit.py",
                    "margin_review.py",
                )
            ]
        },
    }


def frozen(who):
    filename = who + ".json.gz"
    source = (old.PUBLIC / filename).read_bytes()
    require(
        sha(source)
        == json.loads((old.PUBLIC / "summary.json").read_bytes())["files"][filename],
        "changed comparison",
    )
    keys = [k for k in old.labels() if k[1][0] == who]
    ref = json.loads(gzip.decompress(source))[keys.index(("entry", (who, "two")))]
    for b in ref:
        old.audit.prepare(b)
    return {(v["q"]["grid"], v["q"]["seed"]): v for v in ref}


def manifest(obj, stage):
    expected = ["-".join(k) for k in STAGES[stage].schedule()]
    require(
        obj["rankEligible"] is False
        and not obj["pilot"]
        and len(obj["driver"]) == 64
        and set(obj["versions"]) == set(main.SUBJECTS)
        and all(len(h) == 64 for h in obj["versions"].values())
        and [n for n, _ in obj["results"]] == expected,
        "not a registered study",
    )
    return dict(obj["results"])


def cases(who):
    for name, m in STAGES.items():
        for key in m.schedule():
            if key[0] == who:
                yield name, key


def evaluate(who, groups, pending, counts, draws):
    ref = frozen(who)
    data = {}
    measured = {mode: {} for mode in grid.MODES}
    for (name, key), series in zip(cases(who), groups, strict=True):
        require(
            digest(series) == pending[name].pop("-".join(key))
            and [z["q"] for z in series] == STAGES[name].sample(*key),
            "changed actions or coordinates",
        )
        for b in series:
            q = b["q"]
            seed = q["seed"]
            mode = q["grid"]
            ent = (*key, mode, seed)
            require(ent not in data, "repeated route")
            audit.prefix(b, ref[mode, seed])
            if "volley" in b:
                audit.volley(b)
            else:
                audit.clock(b)
                audit.expenses(b)
                audit.common(b, draws, counts)
                if q["gate"] == "after":
                    matched = data[who, "two", q["method"], "west", mode, seed]
                    require(
                        matched["prefix"] == b["prefix"]
                        and matched["begin"] == b["begin"]
                        and [o for o in matched["orders"] if o[0] < 2]
                        == [o for o in b["orders"] if o[0] < 2]
                        and [e for e in matched["effects"] if e["at"] < 12]
                        == [e for e in b["effects"] if e["at"] < 12],
                        "different pre-breach history",
                    )
            data[ent] = b
            measured[mode]["/".join([*key, str(seed)])] = b
    return data, measured


def accepted(records, ruling):
    # Retain rejected logs for diagnosis but never export them as comparisons.
    use = {k: v for k, v in records.items() if k[-2] not in ruling["quarantined"]}
    require(use and any(k[-2] == ruling["primary"] for k in use), "no intact primary")
    return use


def execute(out=PUBLIC, root=None):
    create = root is not None
    if create:
        require(
            not out.exists()
            and not out.resolve().is_relative_to(ROOT)
            and not root.resolve().is_relative_to(ROOT),
            "outside workspace only",
        )
        out.mkdir(parents=True)
    else:
        known = json.loads((out / "summary.json").read_bytes())
        require(
            known["programs"] == programs()
            and known["sources"] == pins()
            and known["rankEligible"] is False,
            "stale evidence",
        )
    hashes = {}

    def emit(name, raw):
        if create:
            write(out / name, raw)
        else:
            require((out / name).read_bytes() == raw, "changed table " + name)
        hashes[name] = sha(raw)

    spec = (
        {
            name: json.loads((root / name / "complete.json").read_bytes())
            for name in STAGES
        }
        if create
        else json.loads((out / "manifest.json").read_bytes())
    )
    emit("manifest.json", encode(spec))
    pending = {name: manifest(spec[name], name) for name in STAGES}
    records = {}
    counts = Counter()
    draws = {}
    todo = {m: {} for m in grid.MODES}
    for who in main.SUBJECTS:
        fn = who + ".json.gz"
        if create:
            batches = [
                old.read_lines(root / name / ("-".join(k) + ".jsonl"))
                for name, k in cases(who)
            ]
            emit(fn, compact(batches))
        else:
            blob = (out / fn).read_bytes()
            hashes[fn] = sha(blob)
            require(hashes[fn] == known["files"][fn], "altered log")
            batches = json.loads(gzip.decompress(blob))
        data, measured = evaluate(who, batches, pending, counts, draws)
        del batches
        # Check earlier, score later. A single failure selects the
        # alternate for every class, seed and condition, never one row.
        for mode in grid.MODES:
            for key, b in measured[mode].items():
                try:
                    audit.geometry(mode, key, b)
                    error = None
                except grid.RangeConflict as fault:
                    error = str(fault)
                todo[mode][key] = error
        records.update(score.classify_all(data))
        del data, measured
        print(who, len(records), flush=True)
    require(not any(pending.values()), "missing trails")
    ruling = grid.choose(
        todo, lambda mode, k, error: grid.consistent(error is None, error)
    )
    admitted = accepted(records, ruling)
    for name, content in score.summaries(admitted).items():
        emit(name, content)
    result = {
        "rankEligible": False,
        "complete": False,
        "sources": pins(),
        "programs": programs(),
        "files": hashes,
        "draws": dict(counts),
        "ruling": ruling,
        "executions": len(records),
        "outerInterruptions": sum(m["alarm"] for _, _, m in records.values()),
        "verified": sum(bool(p) for _, p, _ in admitted.values()),
        "admitted": len(admitted),
    }
    if create:
        write(out / "summary.json", encode(result))
    else:
        require(
            known == result
            and {f.name for f in out.iterdir()} == {"summary.json", *hashes},
            "incomplete or altered evidence",
        )
    print(
        result["ruling"],
        result["executions"],
        result["outerInterruptions"],
        result["verified"],
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path)
    p.add_argument("--out", type=Path, default=PUBLIC)
    args = p.parse_args()
    execute(args.out, args.root)
