"""Conditional terminal bounds for the exact 3rd-level Mountain Door party.

Keep the unconditioned observations unchanged. An event already earned cannot
be undone by later deaths. Incapacitation, unimplemented aftermath and the
engine cutoff have no implication that a death has occurred.
"""

from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
import argparse
import json
import multiprocessing

from . import retreat_risk as risk
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, sha, write
from .validation import verify_bundle, digest, encode

MEMBERS = frozenset(("wizard", "cleric", "warlock", "rogue"))


def cap(record, arrivals):
    parts = record["parts"]
    dead = set(record["dead"])
    seen = set(arrivals)
    require(
        seen <= MEMBERS and dead <= MEMBERS and len(record["dead"]) == len(dead),
        "unknown party",
    )
    require(
        (parts["entrance"] is True) == (seen == MEMBERS)
        and not (parts["withdrawal"] is True and dead),
        "different entry proof",
    )
    if not dead:
        return F(record["upper"])
    # No one who still needs to cross can be replaced by their body.
    # If all who died already crossed, the missing *living* members might still enter.
    return F(0) if dead - seen else F(1, 2)


def read_inputs(root):
    plan = json.loads((root / "retreat.json").read_bytes())
    rows = list(map(json.loads, (root / "retreat.jsonl").read_bytes().splitlines()))
    require(
        digest(rows) == plan["measurements"] and plan["plan"]["rankEligible"] is False,
        "different observation set",
    )
    return plan, rows


def limits(rows, proof, seeds):
    require(
        len(seeds) == len(set(seeds)) and seeds and len(seeds) % 2 == 0, "bad split"
    )
    require(
        [(r["choice"], r["seed"]) for r in rows]
        == [(mode, i) for mode in risk.OPTIONS for i in seeds],
        "mixed observation table",
    )
    index = {(r["choice"], r["seed"]): r for r in proof}
    require(len(index) == len(proof), "duplicate witnesses")
    by = {}
    for mode in risk.OPTIONS:
        sample = [r for r in rows if r["choice"] == mode]
        results = []
        for r in sample:
            closed = bool(r["dead"])
            full = r["parts"]["entrance"] is True
            if closed and not full:
                witness = index.pop((mode, r["seed"]))
                require(witness["prior"] == r["witness"], "different casualty history")
                entered = witness["entered"]
            else:
                entered = MEMBERS if full else ()
            ceiling = cap(r, entered)
            base = F(r["lower"])
            require(
                0 <= base <= ceiling <= F(r["upper"]) <= 1, "invalid narrowed interval"
            )
            results.append((r["seed"], base, ceiling))
        by[mode] = results
    require(not index, "unused boundary witness")

    def stats(values):
        n = len(values)
        return dict(
            n=n,
            stillOpen=sum(lo != hi for _, lo, hi in values),
            low=str(sum(r[1] for r in values) / n),
            high=str(sum(r[2] for r in values) / n),
        )

    mid = len(seeds) // 2
    result = {
        k: dict(total=stats(v), halves=[stats(v[:mid]), stats(v[mid:])])
        for k, v in by.items()
    }
    delta = {}
    for mode in ("react", "hurry"):
        diff = risk.contrast(by["ordinary"], by[mode])
        delta[mode] = {k: str(x) if type(x) is F else x for k, x in diff.items()}
    return dict(conditional=result, comparedWithOrdinary=delta)


def one(script, folder, sample):
    worlds = [
        dict(risk.days.experiments("1E")["entry"][r["choice"]], seed=r["seed"])
        for r in sample
    ]
    data = risk.days.execute([script, folder], worlds)
    records = []
    for prior, row, world in zip(sample, data, worlds, strict=True):
        require(
            digest(row) == prior["witness"] and row["world"] == world,
            "replay does not match",
        )
        live = risk.mission_outcomes.mountain(row)["proof"]["throughStop"]
        require(
            live["deaths"] == prior["dead"] and not live["allReached"],
            "death or crossing changed",
        )
        entry = risk.mountain_entry.front(row)
        records.append(
            dict(
                choice=prior["choice"],
                seed=prior["seed"],
                entered=entry["events"],
                prior=prior["witness"],
                gaps=row["end"]["gaps"],
            )
        )
    return records


def eligibility(folder):
    raw = json.loads((ROOT / "5etools-src/data/spells/spells-xphb.json").read_bytes())[
        "spell"
    ][291]
    require(
        digest(raw)
        == "53c0cb56b7bc6f063be797a0c659e83c7755faa7821f86f9483d29f49be2df99",
        "changed Revivify",
    )
    source = json.loads(
        (ROOT / "5etools-src/data/adventure/adventure-tftyp-tfof.json").read_bytes()
    )
    town = source["adventureData"][0]["data"][1]["entries"][4]["entries"][5]["entries"][
        1
    ]["entries"]
    require(
        digest(town[0])
        == "c9978c17f467e24ea81130dbfed070e95240e96e5f156542e86167d2ba5695c0"
        and digest(town[6])
        == "d6e1613db7659a8174fde08a2d51d0f47dca7585f98f129edfed7611a015c1d7",
        "changed location",
    )
    group = json.loads((folder / "packet.json").read_bytes())["selections"]
    require(
        len(group) == 4 and {m["identity"].lower() for m in group.values()} == MEMBERS,
        "not this party",
    )
    for s in group.values():
        p = s["profile"]
        require(
            s["level"] == 3
            and not any(p["slots"][2:])
            and not p["gear"]
            and not p["free"]
            and "Revivify" not in p["known"],
            "recheck assistance",
        )
    return dict(
        characters=digest(group),
        town=[digest(town[i]) for i in (0, 6)],
        spell=digest(raw),
    )


def run(work, script, workers):
    meta, rows = read_inputs(work)
    require(
        sha(script.read_bytes())
        == json.loads((risk.REFERENCE / "feedback.json").read_bytes())["referee"],
        "different control",
    )
    checks = []
    groups = []
    for k, path in meta["plan"]["editions"].items():
        folder = work / path
        verify_bundle(folder, path)
        checks.append(eligibility(folder))
        selected = [
            r
            for r in rows
            if r["choice"] == k and r["dead"] and r["parts"]["entrance"] is not True
        ]
        groups.extend(
            [(folder, selected[i : i + 3]) for i in range(0, len(selected), 3)]
        )
    require(len(checks) == 3 and all(x == checks[0] for x in checks), "changed party")
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        data = [
            r
            for f in [
                pool.submit(one, script, folder, sample) for folder, sample in groups
            ]
            for r in f.result()
        ]
    summary = limits(rows, data, meta["plan"]["seeds"])
    write(
        work / "bounded.json",
        encode(
            dict(
                program=sha(Path(__file__).read_bytes()),
                source=checks[0],
                prior=meta["measurements"],
                observations=data,
                rankEligible=False,
                **summary,
            )
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("script", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.work, a.script, a.workers)
