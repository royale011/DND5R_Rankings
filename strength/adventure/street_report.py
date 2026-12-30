"""Verify each return from the actual assembly point. Unfinished episodes stay open."""

import argparse
import json
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as draws
from . import draw_trials as trial
from . import grid_policy as grid
from . import street_residents as residents
from . import street_return as party
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/street-20261215"


def scenarios():
    for q in trial.inputs("2A"):
        yield {**q, "arm": "return"}
    for q in residents.requests():
        yield {**q, "arm": "residents"}


def turn(q):
    return trial.address(q) + (q.get("load", 0),)


def raw(root):
    data = []
    versions = []
    for house, schedule, fn, app, programs, stamp, pins in (
        (
            "return",
            party.header(),
            "return.mjs",
            party.observer(),
            "versions.json",
            "header",
            "seals",
        ),
        (
            "residents",
            residents.label(),
            "watch.mjs",
            residents.observer(),
            "editions.json",
            "plan",
            "pins",
        ),
    ):
        work = root / house
        require(
            (work / "plan.json").read_bytes() == encode(schedule)
            and (work / fn).read_bytes() == app,
            "changed street",
        )
        index = json.loads((work / "complete.json").read_bytes())
        require(index[stamp] == digest(schedule), "wrong labels")
        for *key, n in json.loads((work / programs).read_bytes()):
            verify_bundle(root / "bases/giants" / n, n)
            versions.append([*key, *([0] if house == "return" else []), n])
        for q, pin in zip(
            (s for s in scenarios() if s["arm"] == house), index[pins], strict=True
        ):
            item = trial.old.load(work / (digest(q) + ".json.gz"))
            require(digest(item) == pin, "changed expedition")
            data.append(item)
    return versions, old.condense("2A", data), data


def check_events(q, r):
    visits = set()
    carried = {}
    for e in r["events"]:
        k = e["action"]
        if k == "visible-return":
            t = e["target"]
            kind = t.startswith("civil-")
            require(
                (e["id"], kind) not in visits
                and (not kind or q.get("load") in residents.MASS)
                and e["id"] in old.audit.NAMES
                and e["id"] != t
                and e["from"][1] <= -245 < e["to"][1]
                and not e["seen"]
                and (e["hands"] >= 2 or e["hasSpell"]),
                "unavailable rescue",
            )
            visits.add((e["id"], kind))
            d = [a - b for a, b in zip(e["from"], e["to"], strict=True)]
            grid.consistent(
                old.audit.span(q["mode"], [*d, 0]) == e["distance"],
                "incorrect distance to casualty",
            )
        elif k == "aid-lift" and e["target"].startswith("civil-"):
            require(
                e["body"] == q.get("load")
                and e["weight"] >= e["body"]
                and (e["actorId"], True) in visits,
                "unassigned resident",
            )
            carried[e["target"]] = e["actorId"]
        elif k == "carried-resident":
            (row,) = [x for x in r["arriving"] if x[0] == e["id"]]
            require(
                e["carrier"] == carried.get(e["id"])
                and e["alive"]
                and e["point"][1] <= -245
                and row[1] == e["at"]
                and row[2] == "south-safe",
                "no delivery",
            )
    return len(visits)


def inspect(mode, key, row):
    old.inspect(mode, key, row)
    if key != ("coverage",):
        check_events(row["request"], row)


def render(source, versions, hist, rows):
    basev, basehist, originals = draws.restore(source, "2A")
    earlier = draws.geometry("2A", basev, basehist, originals)
    before = {
        digest({k: v for k, v in x["input"].items() if k != "arm"}): x["observation"]
        for x in originals
        if x["input"]["arm"] == "separate"
    }
    refs = {tuple(k): v for *k, v in versions}
    require(
        len(refs) == len(versions) and set(refs) == {turn(q) for q in scenarios()},
        "incomplete editions",
    )
    packs = {k: {} for k in grid.MODES}
    for q, row in zip(scenarios(), rows, strict=True):
        require(
            row["input"] == q
            and row["edition"] == refs[turn(q)]
            and row["rankEligible"] is False,
            "wrong street condition",
        )
        r = row["observation"]
        draws.verify_words(q, "separate", r["words"])
        k = q["plan"], q["control"], q["seed"], q.get("load", 0)
        require(k not in packs[q["mode"]], "duplicate return")
        packs[q["mode"]][k] = {**r, "request": q}
    groups = {m: {**g, ("coverage",): (hist[m], g)} for m, g in packs.items()}
    decision = grid.choose(groups, inspect)
    require(
        earlier["primary"] == decision["primary"]
        or "square" in decision["quarantined"],
        "incompatible comparison",
    )
    evidence = [
        [
            "mode",
            "seed",
            "team",
            "plan",
            "load",
            "out",
            "target",
            "at",
            "sourceY",
            "destinationY",
            "distance",
            "hands",
            "raised",
            "arrived",
            "end",
            "stop",
        ]
    ]
    cases = [
        [
            "mode",
            "seed",
            "team",
            "plan",
            "load",
            "trips",
            "peopleBefore",
            "peopleAfter",
            "priorCrew",
            "crew",
            "beforeGap",
            "afterGap",
            "lastSecond",
        ]
    ]
    for item in rows:
        q = item["input"]
        r = item["observation"]
        if q["mode"] in earlier["quarantined"] or q["mode"] in decision["quarantined"]:
            continue
        k = digest({k: v for k, v in q.items() if k not in ("arm", "load")})
        b = before[k]
        visits = [e for e in r["events"] if e["action"] == "visible-return"]
        if not visits:
            require(b == r, "changed play without a return")
        elif visits[0]["at"] >= q["until"]:
            require(r["prior"] == b["prior"], "changed first phase")
        actor = "Ref" if q["control"] else "Cleric"
        head = [q["mode"], q["seed"], actor, q["plan"], q.get("load", "party")]

        def people(x):
            return sum(v[2] == "south-safe" and not v[4] for v in x["arriving"])

        def code(x, q=q):
            return draws.facts("2A", q, x)["code"]

        cases.append(
            [
                *head,
                len(visits),
                people(b),
                people(r),
                code(b),
                code(r),
                int(bool(b["gap"])),
                int(bool(r["gap"])),
                r["now"],
            ]
        )
        for e in visits:
            who = e["id"]
            t = e["target"]

            def moment(action, r=r, t=t, who=who, e=e):
                return next(
                    (
                        v["at"]
                        for v in r["events"]
                        if v["action"] == action
                        and v.get("target") == t
                        and v.get("id", v.get("actorId")) == who
                        and v["at"] >= e["at"]
                    ),
                    None,
                )

            evidence.append(
                [
                    *head,
                    who,
                    t,
                    e["at"],
                    e["from"][1],
                    e["to"][1],
                    e["distance"],
                    e["hands"],
                    moment("aid-lift"),
                    moment("aid-set-down"),
                    r["now"],
                    r["stop"],
                ]
            )
    data = {
        **draws.pack("2A", versions, hist, rows),
        "cases.csv": table(cases),
        "returns.csv": table(evidence),
    }
    meta = {
        "rankEligible": False,
        "grid": decision,
        "runs": len(rows),
        "trips": len(evidence) - 1,
        "source": sha((source / "summary.json").read_bytes()),
        "plan": residents.label(),
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in ("street_return.py", "street_residents.py", "street_report.py")
        },
        "files": {k: sha(v) for k, v in data.items()},
    }
    data["summary.json"] = encode(meta)
    return data


def verify(folder=PUBLIC):
    result = render(draws.PUBLIC, *draws.restore(folder, "2A"))
    require(
        set(result) == {p.name for p in folder.iterdir()}
        and all((folder / k).read_bytes() == v for k, v in result.items()),
        "changed return records",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=3)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        work, source, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh, isolated report required",
        )
        result = render(source, *raw(work))
        for k, v in result.items():
            write(out / k, v)
        print(result["returns.csv"].decode()[:1800])
    else:
        print(verify(a.verify)["runs"])
