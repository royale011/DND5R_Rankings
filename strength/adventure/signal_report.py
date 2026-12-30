"""Rebuild the two rosters and the complete conditional response panel."""

import argparse
import csv as reader
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import signal_audit as audit
from . import signal_ledger as ledger
from . import signal_sources
from . import signal_tables as tables
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = ledger.PUBLIC


def observations(m, j, r):
    audit.opening(m, j, r)
    if j[2] == "sight" or len(j) == 6 and j[4] == "gate":
        audit.fixture(r)
    audit.initial_alarm(m, j, r)
    if r.get("rescue"):
        audit.settlement(m, j, r)


def fixed_alerts():
    p = ledger.crew.prior.PUBLIC
    require(
        sha((p / "cases.csv").read_bytes())
        == json.loads((p / "summary.json").read_bytes())["files"]["cases.csv"],
        "changed alert set",
    )
    with (p / "cases.csv").open(encoding="utf-8-sig") as f:
        return [
            [
                x["grid"],
                "fixed",
                x["seat"],
                x["plan"],
                "holdout" if x["study"] == "holdout" else x["arm"],
                int(x["seed"]),
            ]
            for x in reader.DictReader(f)
            if x["selected"] == "1"
            and x["reaction"] == "1"
            and x["arm"] in ("usual", "search")
            and x["seat"].startswith("Druid")
        ]


def choose(batches):
    def verify(_m, _seed, errors):
        if errors:
            raise grid.RangeConflict(" / ".join(errors))

    return grid.choose(batches, verify)


def prefix(j, r):
    # The engine edition is part of the earlier session log digest.
    # Keep both raw hashes in the ledger. Compare every returned event,
    # including the entire actor/payment history, before the new suffix.
    core = {k: v for k, v in r.items() if k not in ("visit", "first")}
    f = r["first"]
    core["first"] = {
        **f,
        "initial": {k: v for k, v in f["initial"].items() if k != "prior"},
    }
    return digest([j, core])


def render(read):
    out = {}
    fore = None
    cases = []
    allies = []
    relief = []
    roll = []
    receipts = []
    targets = fixed_alerts()
    needed = {}
    recovered = set()
    actual = {}
    matched = {}
    seen = defaultdict(dict)
    batches = {m: defaultdict(list) for m in grid.MODES}
    door = {}
    screen = {}
    gate = set()
    for name in ledger.MODULES:
        data = read(name)
        out.update(data)
        header = json.loads(data[name + ".json"])
        if name == "crew":
            fore = header
        if name in ("sight", "gate"):
            for m, _, _, app, _ in header["plan"][1]:
                token = header["programs"][app]["cove_attention.mjs"]
                require(door.setdefault(m, token) == token, "different door")
        counter = Counter()
        for m, j, r in ledger.unpack(name, data, fore):
            idx = counter[m]
            counter[m] += 1
            seed = r["seed"]
            problems = batches[m][seed]
            is_post = "visit" in r
            correction = is_post and ledger.renew.needed(r)
            use = not correction or name in ("restore", "limit")
            try:
                observations(m, j, r)
                if is_post and use:
                    audit.relay(m, j, r)
            except grid.RangeConflict as err:
                problems.append(f"{name}/{idx} {err}")
            basic = tables.point(name, m, idx, j, r, use)
            cases.append(basic)
            if not is_post:
                allies.append(basic)
                if name == "pressure" and r["escape"]:
                    targets.append([m, "mixed", *j[:3], seed])
                if name in ("sight", "crew"):
                    cap = "gate" if name == "sight" else "roster"
                    key = (cap, m, seed, j[0], j[1])
                    seen[key] = tuple(basic[k] for k in ("stage", "lock", "alert"))
                continue
            key = (m, *j[:2], j[3], j[4], seed)
            require(bool(r["escape"]) == bool(r["rescue"]), "missing response")
            if name == "rescue":
                require(r["rescue"], "unexpected selected opening")
                if j[2] == "code" and j[4] == "usual":
                    actual[key] = digest(r)
            if name in ("roster", "gate") and j[2] == "code":
                if name == "roster" and r["rescue"]:
                    matched[key] = digest(r)
                if name == "gate" and r["rescue"]:
                    gate.add((m, j[0], j[1], seed))
                if j[3] == "mixed":
                    k = (name, m, seed, "Druid" if name == "gate" else j[0], j[1])
                    require(
                        seen[k][:2] == (basic["stage"], basic["lock"])
                        and (j[0] != k[3] or seen[k][2] == basic["alert"]),
                        "changed approach",
                    )
            if name in ("rescue", "gate", "limit") and j[2] in (
                "code",
                "cloak",
                *ledger.limit.LIMITS,
            ):
                template = "cloak" if j[2] in ("cloak", "covered-lip") else "code"
                opening = prefix(
                    None,
                    {k: r[k] for k in ("seed", "first", "released", "route", "escape")},
                )
                if name == "limit":
                    require(
                        screen[key, template] == opening, "altered pre-search route"
                    )
                else:
                    screen[key, template] = opening
            if not use:
                require(name == "rescue", "unregistered correction")
                needed[key, j[2]] = (idx, prefix(j, r), r["first"]["initial"]["prior"])
                continue
            row = tables.course(basic, r)
            if name == "restore":
                old, stamp, prior = needed[key, j[2]]
                require(
                    correction
                    and stamp == prefix(j, r)
                    and (key, j[2]) not in recovered,
                    "different pre-rescue events",
                )
                recovered.add((key, j[2]))
                v = r["visit"]
                extra = v.get("first", v)["prior"]["next"]["renewal"]
                receipts.append(
                    {
                        "grid": m,
                        "original": old,
                        "originalLog": prior,
                        "renewedLog": r["first"]["initial"]["prior"],
                        "common": stamp,
                        "index": idx,
                        "seed": seed,
                        "seat": j[0],
                        "plan": j[1],
                        "arm": j[2],
                        "condition": j[4],
                        "start": extra["start"],
                        "end": extra["end"],
                        "rank": 2,
                        "target": extra["active"]["to"],
                        "payment": extra["active"]["token"],
                        "installed": row["installed"],
                    }
                )
            if name in ("roster", "gate") and j[2] == "code":
                roll.append(row.copy())
            if (
                name in ("rescue", "restore")
                or name in ("gate", "limit")
                and r["rescue"]
            ):
                relief.append(tables.intervention(row, r))
    require(
        sorted(targets) == json.loads(ledger.trials.CONTACTS.read_bytes())
        and len(set(map(tuple, targets))) == len(targets),
        "response sample changed",
    )
    require(
        actual == matched and len(actual) == 13,
        "conditional and declared paths disagree",
    )
    require(
        needed.keys() == recovered
        and sorted([["rescue", x["grid"], x["original"], x["seed"]] for x in receipts])
        == json.loads(ledger.renew.IDS.read_bytes()),
        "missing renewal",
    )
    # The ordinary scout screen determines where to run extra controls.
    # It cannot determine whether a different subclass actually raises an alarm.
    expected = {
        (m, "Druid", plan, seed)
        for (study, m, seed, role, plan), v in seen.items()
        if study == "gate" and role == "Druid" and v[2]
    }
    require(
        expected
        == {("square", "Druid", plan, seed) for plan, seed in ledger.gate.CONTACTS}
        and expected <= gate,
        "sight-line screen",
    )
    for key in gate:
        m, _role, _plan, seed = key
        labels = [
            r["arm"]
            for r in relief
            if r["condition"] == "gate"
            and (r["grid"], r["seat"], r["plan"], r["seed"]) == key
        ]
        require(
            set(labels)
            == (set(ledger.trials.ARMS) - ledger.trials.MIX) | {"lip", "corner"},
            "unmatched staff response",
        )
    require(
        len(relief)
        == ledger.SIZES["rescue"]
        + sum(2 + (team == "fixed") for _, team, *_ in targets)
        + len(gate) * (2 + len(ledger.trials.ARMS) - len(ledger.trials.MIX)),
        "incorrect denominator",
    )
    require(all(len(v) == 192 for v in batches.values()), "missing opening")
    decision = choose(batches)
    rates = tables.responses(relief)
    pairs = tables.paired(roll, allies)
    opening = tables.aggregate(
        allies,
        ["grid", "study", "condition", "team", "seat", "plan"],
        ["first", "lock", "flight", "alert", "bearing"],
    )
    for file, rows in (
        ("cases", cases),
        ("openings", opening),
        ("interventions", relief),
        ("responses", rates),
        ("paired", roll),
        ("parties", pairs),
        ("renewals", receipts),
    ):
        out[file + ".csv"] = csv(rows)
    out["sources.json"] = encode(signal_sources.evidence())
    out["summary.json"] = encode(
        {
            "scope": "2D-level-10-assistance-and-west-door",
            "rankEligible": False,
            "grid": decision,
            "records": len(cases),
            "cases": ledger.SIZES,
            "corrections": len(receipts),
            "paired": len(roll),
            "alerts": len(targets),
            "gateAlerts": len(gate),
            "interventions": len(relief),
            "programs": {k: digest(v.protocol()) for k, v in ledger.MODULES.items()},
            "scripts": {
                f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("signal_*.py"))
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    tables = render(lambda n: ledger.read(path, n))
    require(
        set(tables) == {f.name for f in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in tables.items()),
        "partial or stale evidence",
    )
    return json.loads(tables["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    args = p.parse_args()
    if args.generate:
        work, target = args.generate
        require(
            not target.exists() and not target.resolve().is_relative_to(ROOT),
            "fresh external output",
        )
        payload = render(lambda n: ledger.build(work, n))
        for k, v in payload.items():
            write(target / k, v)
        final = json.loads(payload["summary.json"])
    else:
        final = verify()
    print(final["grid"], final["records"])
