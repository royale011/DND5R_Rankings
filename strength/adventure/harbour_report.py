"""Stage a correction instead of silently folding it into the former cave experiment."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cavern_archive as parent_archive
from . import cavern_metrics as metrics
from . import cavern_trial as previous
from . import grid_policy as grid
from . import harbour_audit as audit
from . import harbour_bundle as records
from . import harbour_trials as study
from . import signal_ledger as ledger
from . import tabletop_archive as historical
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv as sheet
from .validation import encode

PUBLIC = study.PUBLIC
KEYS = ("grid", "team", "seat", "plan", "seed", "arm")
POLICIES = (*study.PROFILES, "ready", "reserve", "covered", "corner")


def read_prior(root, name):
    f = root / (name + ".csv")
    require(
        sha(f.read_bytes())
        == json.loads((root / "summary.json").read_bytes())["files"][f.name],
        "stale baseline",
    )
    with f.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def key(x):
    return tuple(int(x[k]) if k == "seed" else x[k] for k in KEYS)


def origins():
    previous_cases = {
        key(x): x
        for x in read_prior(previous.PUBLIC, "cases")
        if x["arm"] in study.monitor.ARMS | {"quiet"}
    }
    needed = {k: row for k, row in previous_cases.items() if row["alert"] == "1"}
    require(set(needed) == set(study.openings()), "different event selection")
    planned = {}
    for k, v in needed.items():
        dest = (
            *k[:5],
            {"common": "original", "noCall": "ordinary"}.get(v["used"], k[-1]),
        )
        planned.setdefault(dest, []).append(k)
    answer = {}

    def remember(m, arm, j, r):
        target = study.monitor.key(m, arm, j)
        for k in planned.pop(target, []):
            answer[k] = audit.prefix(r)

    for m, j, r in historical.restore(
        historical.read(previous.base.PUBLIC, "scout"), "scout", None
    ):
        if r["rescue"]:
            remember(m, "original", j, r)
    for tag in ("ordinary", "paired", "muted"):
        for m, arm, j, r in parent_archive.restore(
            parent_archive.read(previous.PUBLIC, tag), tag
        ):
            if r["rescue"]:
                remember(m, arm, j, r)
    require(not planned and answer.keys() == needed.keys(), "missing control")
    return previous_cases, answer


def detail(k, j, r):
    m, *_, arm, policy = k
    z = r["rescue"]
    body = z["aid"]["bark"]
    row = metrics.describe(m, arm, j, r)
    visible = next((e for e in body if e["op"] in ("moving", "sight")), None)
    plan = next((e for e in body if e["op"] in ("plan", "assessment")), None)
    mid = next((e for e in body if e["op"] == "look"), None)
    aim = next((e for e in body if e["op"] == "sight"), None)
    event = next((e for e in body if e["op"] == "incoming"), None)
    helper, scout = z["people"][1], z["people"][0]
    return {
        **{n: row[n] for n in (*KEYS, "batch")},
        "policy": policy,
        "alarm": r["route"]["lookout"]["alarm"]["at"],
        "firstFrom": visible["from"] if visible else "",
        "firstSaw": visible["found"] if visible else "",
        "moving": int(bool(visible and visible["op"] == "moving")),
        "look": int(bool(mid)),
        "when": mid["at"] if mid else "",
        "fresh": mid and int(mid["data"]["freshRequest"]) if mid else "",
        "incoming": event["at"] if event else "",
        "underFire": int(bool(event)),
        "confirmed": int(any(e["op"] == "clear-post" for e in body))
        if policy in ("ready", "reserve", "covered", "corner")
        else "",
        "sawDown": int(bool(aim)),
        "found": aim["found"] if aim else "",
        "mode": (plan["mode"] if "mode" in plan else plan["choice"]["mode"])
        if plan
        else "",
        "protected": int(any(e.get("screened") for e in body)),
        "rechecked": int(any(e.get("retry") for e in body)),
        "decision": next((e["mode"] for e in reversed(body) if e["op"] == "plan"), ""),
        "heal": sum(e["op"] == "heal" for e in body),
        "rescuer": helper["role"],
        "scoutHome": metrics.signals.home(scout),
        "helperHome": metrics.signals.home(helper),
        "scoutDead": int(scout["dead"]),
        "helperDead": int(helper["dead"]),
        "status": z["status"],
        **{
            n: row[n]
            for n in (
                "earlyDoor",
                "lostAtPost",
                "postDeaths",
                "slots",
                "reported",
                "installed",
            )
        },
    }


def aggregate(cases, branches):
    group = defaultdict(list)
    for k, base in cases.items():
        for name in ("before", *POLICIES):
            obs = (
                branches[(*k, name)]
                if base["alert"] == "1" and name != "before"
                else base
            )
            group[k[:4] + (base["batch"], k[-1], name)].append(obs)
    out = []
    for k, rows in sorted(group.items()):
        require(
            len(rows) == len({int(q["seed"]) for q in rows}) == 64, "different starts"
        )
        stats = {
            "n": 64,
            "alert": sum(int(y["alert"]) if "alert" in y else 1 for y in rows),
        }
        for col in (
            "earlyDoor",
            "lostAtPost",
            "postDeaths",
            "slots",
            "reported",
            "installed",
        ):
            values = [int(x[col]) for x in rows if x[col] != ""]
            require(len(values) in (0, 64), "partial mission")
            stats[col] = sum(values) if values else ""
        out.append(
            {
                **dict(
                    zip(
                        ("grid", "team", "seat", "plan", "batch", "arm", "policy"),
                        k,
                        strict=True,
                    )
                ),
                **stats,
            }
        )
    return out


def reference():
    # All three alarms happened on the earlier Bard route. No substitution
    # for an unwitnessed injury: audit the actual contact squares again.
    results = {}
    for m, j, r in historical.restore(
        historical.read(previous.base.PUBLIC, "bard"), "bard", None
    ):
        z = r.get("rescue")
        if z:
            for e in z["aid"]["bark"]:
                if e["op"] in ("moving", "sight", "find-dead"):
                    grid.consistent(
                        audit.sight(e["from"], e["found"]), "reference needs new sight"
                    )
            for e in z["fire"]:
                grid.consistent(
                    not audit.blocked(e["from"], audit.board.TRACK[e["i"]]),
                    "reference needs new fire",
                )
        row = metrics.wing_report.count("bard", r)[1] if r["visit"] else {}
        results[m, j[-1]["world"]["seed"]] = int(row.get("installed", 0))
    require(len(results) == 256, "missing reference")
    return results


def compare(cases, branches):
    control = reference()
    pairs = []
    for k, x in cases.items():
        m, team, _seat, _plan, seed, arm = k
        if team != "fixed" or arm not in ("ordinary", "quiet"):
            continue
        row = {c: x[c] for c in (*KEYS, "batch")}
        row["reference"] = control[m, seed]
        row["before"] = int(x["installed"])
        for name in POLICIES:
            row[name] = int(branches.get((*k, name), x)["installed"])
        row["net"] = row["corner"] - row["reference"]
        row["changed"] = row["corner"] - row["before"]
        pairs.append(row)
    require(len(pairs) == 2048, "missing courier")
    return pairs


def render(load):
    cases, expected = origins()
    chosen = {}
    runs = Counter()
    out = {}
    faults = {m: defaultdict(list) for m in grid.MODES}
    for k in cases:
        faults[k[0]][k[4]]
    for tag in records.TAGS:
        data = load(tag)
        out.update(data)
        for k, j, r in records.restore(data, tag):
            require(
                k not in chosen and audit.prefix(r) == expected[k[:-1]],
                "different start",
            )
            try:
                audit.verify(k[0], j, r)
            except grid.RangeConflict as err:
                faults[k[0]][k[4]].append(str(err))
            chosen[k] = detail(k, j, r)
            runs[tag] += 1
    require(len(chosen) == len(expected) * len(POLICIES), "missing controls")

    def reject(m, seed, items):
        if items:
            raise grid.RangeConflict(str(items))

    selection = grid.choose(faults, reject)
    require(not selection["quarantined"], "separate faulty rows before use")
    out["contacts.csv"] = sheet(list(chosen.values()))
    out["groups.csv"] = sheet(aggregate(cases, chosen))
    out["delivered.csv"] = sheet(compare(cases, chosen))
    out["summary.json"] = encode(
        {
            "grid": selection,
            "rankEligible": False,
            "runs": runs,
            "code": {
                p.name: sha(p.read_bytes())
                for p in sorted(HERE.glob("harbour_*"))
                if p.is_file()
            },
            "ancestor": sha((previous.PUBLIC / "summary.json").read_bytes()),
            "source": audit.geography(),
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(root=PUBLIC):
    data = render(lambda tag: ledger.read(root, tag))
    require(
        set(data) == {p.name for p in root.iterdir()}
        and all((root / k).read_bytes() == v for k, v in data.items()),
        "altered release",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    a = p.parse_args()
    if a.generate:
        src, dst = a.generate
        require(
            not dst.exists() and not dst.resolve().is_relative_to(ROOT),
            "external output",
        )
        data = render(lambda tag: records.pack(src / tag, tag))
        for k, v in data.items():
            write(dst / k, v)
        print(json.loads(data["summary.json"])["runs"])
    else:
        print(verify()["runs"])
