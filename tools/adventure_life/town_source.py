"""Only positions with actual looting can enter these scenarios. The 10 and 40 GP limits are loans."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from strength.adventure import town_loss
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import physical_cpus

from village_facts import config

CASES = ("empty", "worn", "bulky", "small", "advance", "mixed")


def market():
    source = "adventure/adventure-pabtso.json"
    first = read(source, "/adventureData/0/data/1/entries/6")
    store = read(source, "/adventureData/0/data/2/entries/6/entries/4")
    arms = read(source, "/adventureData/0/data/2/entries/6/entries/6")
    require(
        "loot them and the wagon, then head to the Cragmaw hideout" in str(first)
        and "buy new gear" in str(first)
        and "25 gp" in str(store)
        and "armor and weapons" in str(arms),
        "wrong assignment",
    )
    goods = town_loss.prices()
    staff = read("items-base.json", "/baseitem/155")
    require(
        staff["source"] == "XPHB"
        and staff["name"] == "Quarterstaff"
        and staff["weight"] == 4
        and staff["value"] == 20,
        "changed staff",
    )
    goods["Quarterstaff"] = dict(
        cp=20, lb=4, ref="items-base.json#/baseitem/155", source=digest(staff)
    )
    weapons = ("Dagger", "Sickle", "Quarterstaff", "Shortbow", "Shield")
    prices = {}
    for k in (*weapons, "Amulet", "Quiver", "Arrows (20)", "Tinderbox", "Torch"):
        prices[k] = dict(**goods[k], shop="linene" if k in weapons else "barthen")
    return dict(
        field=config(),
        source=digest([first, store, arms]),
        goods=prices,
        rules=[
            dict(
                policy=k,
                theft="worn"
                if k == "worn"
                else "bulk"
                if k in ("mixed", "bulky")
                else "strip",
                limit=town_loss.stance(k)["limit"] if k in town_loss.BAGS else 0,
            )
            for k in CASES
        ],
    )


def lost(folder):
    def section(tag):
        return json.loads(gzip.decompress((folder / tag / f"{j}.gz").read_bytes()))

    cases = []
    store = []
    for j in range(572):
        original = section("road-2")["rows"]
        journey = section("crossing-2")
        purchases = section("intake-2")
        other = section("history-first/near-travel/intake-2")
        affected = []
        require(
            len(original) == len(journey) == len(purchases) == len(other) == 8,
            "missing mate",
        )
        for i, (r, o, v) in enumerate(zip(original, journey, purchases, strict=True)):
            if r["result"] != "robbed":
                continue
            require(
                all(z[3] for z in r["after"])
                and not o["won"]
                and len(o["immobile"]) == 4
                and not v["actual"]
                and v["q"]["mode"] == "robbed"
                and other[i] == v
                and v["q"]["initial"] == digest(r)
                and v["q"]["after"] == digest(o),
                "no verified loss",
            )
            affected.append(i)
            store.append([j, i, digest(r), digest(o), digest(v)])
        if affected:
            cases.append([j, affected])
    return cases, digest(store)


def run(dest, sample):
    folder = Path(os.environ["LC"])
    require(
        not dest.exists()
        and not dest.resolve().is_relative_to(Path.cwd())
        and dest.is_absolute()
        and os.environ["LIFE_ROAD_AID"] == "next"
        and __debug__,
        "condition",
    )
    addr = (folder / "level-one/address").read_text()
    verify_bundle(folder / "level-one" / addr, addr)
    groups, proof = lost(folder)
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 16, "cores")
    chosen = groups[:8] if sample else groups
    dest.mkdir()
    cfg = market()
    (dest / "sites.json").write_bytes(encode(cfg))

    def segment(i):
        indices = chosen[i :: len(cpus)]
        if not indices:
            return
        with (dest / f"{i}.log").open("xb") as log:
            subprocess.run(
                [
                    "taskset",
                    "-c",
                    str(cpus[i]),
                    "node",
                    "--v8-pool-size=1",
                    Path(__file__).with_name("town_trial.mjs"),
                    dest,
                    json.dumps(indices),
                ],
                check=True,
                env={
                    **os.environ,
                    "LIFE_FORK": "ranged",
                    "WEST_PAUSE": "actual",
                    "H6_POLICY": "corners",
                    "WEST_LIGHT": "restore",
                    "WEST_TEND": "individual",
                    "WEST_POOL": "on",
                },
                stdout=log,
                stderr=subprocess.STDOUT,
            )

    with ThreadPoolExecutor(len(cpus)) as tasks:
        list(tasks.map(segment, range(len(cpus))))
    signature = []
    for j, slots in chosen:
        rows = json.loads(gzip.decompress((dest / f"{j}.gz").read_bytes()))
        require(
            [(row["key"][1], row["mode"]) for row in rows]
            == [(i, k) for i in slots for k in CASES],
            "missing case",
        )
        signature.append([j, digest(rows)])
    meta = dict(
        eligible=False,
        source=digest(cfg),
        cases=proof,
        observed=digest(signature),
        actors=addr,
        sample=sample,
        starts=572,
        affected=sum(len(q) for j, q in chosen),
    )
    (dest / "proof.json").write_bytes(encode(meta))
    print(meta)


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--sample" in sys.argv[2:])
