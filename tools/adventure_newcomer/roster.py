"""Replace every member-specific sheet before reading any scenario outcome."""

from __future__ import annotations
import json, sys, shutil
from pathlib import Path
from time import perf_counter_ns as tick
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require

if __package__:
    from .sheets import SUB, BASE
else:
    from sheets import SUB, BASE

TABLES = {
    "body": "bodies",
    "casts": "spells",
    "party": "profiles",
    "prices": "extra",
    "stock": "stock",
    "controls": "controls",
    "arms": "sums",
    "health": "sums",
}


def read(path):
    return json.loads(path.read_bytes())


def write(path, v):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as f:
        f.write(encode(v))


def rebuild(src, forms, out):
    # Only partner inputs (not logs) may contribute to the new deck. Replace all
    # target rows from the fresh source. The legacy multi-seat loader has a fixed
    # schema and a full-deck checksum, which we verify rather than updating it.
    start = tick()
    old = read(src / "hands/openings.json")
    fresh = read(forms / "openings.json")
    excluded = set(q["source"] for q in old if q["key"] == SUB)
    required = {q["source"] for q in fresh}
    require(
        len(excluded) == len(required) == 2
        and not any(v["source"] in excluded for v in old if v["key"] != SUB),
        "overlapping signature",
    )
    before = [a for a in old if a["key"] != SUB]
    replacement = {v["level"]: v for v in fresh}
    combined = [v if v["key"] != SUB else replacement[v["level"]] for v in old]
    require(
        all(v["key"] != SUB for v in before) and len(combined) == len(before) + 2,
        "isolation",
    )
    write(out / "hands/openings.json", combined)
    for folder, name in TABLES.items():
        file = folder + "/" + name + ".json"
        source = read(src / file)
        new = read(forms / (folder + ".json"))
        rest = {k: v for k, v in dict(source).items() if k not in excluded}
        require(
            not rest.keys() & new.keys() and len(new) + len(rest) == len(source),
            "changed projection " + folder,
        )
        rest.update(new)
        if isinstance(source, list):
            rest = sorted(rest.items())
        write(out / file, rest)
    shutil.copytree(src / "hands/cards", out / "hands/cards")
    elapsed = tick() - start
    print("updated deck", len(old), len(before), len(replacement), elapsed, flush=True)
    return elapsed


def prepare(src):
    from strength.adventure import volunteer_rescue as patrol

    start = tick()
    data, _, config = patrol.led.prepare(src)
    pool = patrol.led.bundles(data)
    table = patrol.model.fresh()
    require(
        len(table) == 572 and len(set(q[0] for q in table)) == 572,
        "insufficient scenarios",
    )
    return config, pool, table, tick() - start


if __name__ == "__main__":
    from sheets import block_prior

    block_prior()
    src, forms, out = map(Path, sys.argv[1:4])
    ns = rebuild(src, forms, out)
    cfg, pool, table, spent = prepare(out)
    print("new source integrated", len(cfg[0]), list(cfg[2]), len(table), spent)
    for k, v in cfg[0].items():
        if k[0] in (BASE, SUB, "Ref"):
            print(k, len(v), v[0][0].stats, v[0][0].far)
    write(out / "preparation.json", dict(replace=ns, load=spent, roster=digest(table)))
