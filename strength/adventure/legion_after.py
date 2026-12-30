"""Keep staff intervention, death and a return to the gate distinct."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import legion_checks as audit
from . import legion_court as court
from . import legion_results as old
from . import legion_vigil as vigil
from . import roving
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/vigil-20261224"
HERE = Path(__file__).parent
NAMES = ("closures", "waking", "limits")
TAPE = "aftermath.jsonl.xz"
PROGRAMS = {
    "longer": (vigil.PARENT, court.driver),
    "vigil": (
        "b0e021c612f5f54f03413f2bf69cefa85e6d16c97908b7f1127bc57e8611f106",
        vigil.driver,
    ),
}
FILES = ("court.py", "vigil.py", "after.py")
PARTS = (
    "/5/entries/4/entries/5/entries/3",
    "/5/entries/4/entries/4/entries/4",
    "/5/entries/4/entries/6/entries/1",
    "/5/entries/4/entries/6/entries/2",
    "/5/entries/8",
    "/9/entries/5/entries/1",
    "/9/entries/5/entries/2",
    "/17/entries/1",
)


def held(v):
    active = sum(x["hp"] > 0 for x in v["final"])
    dead = sum(bool(x["dead"]) for x in v["final"])
    stable = sum(x["stable"] and not x["hp"] and not x["dead"] for x in v["final"])
    return {
        "able": active,
        "dead": dead,
        "stable": stable,
        "unstable": 4 - active - dead - stable,
    }


def check(v, previous):
    for f in ("shots", "spells", "salvos", "activity", "care"):
        require(v[f][: len(previous[f])] == previous[f], "prior actions changed " + f)
    require(v["at"] >= previous["at"] and not v["rankEligible"], "rewound room")
    if v["passed"]:
        require(
            v["proof"]["custodian"] == v["key"]["holder"] == "follow-lead"
            and v["reusable"]
            and {
                e[1]
                for e in v["receipts"]
                if e[2] == "cross-black"
                and e[5] == "g33"
                and e[1].startswith("follow-")
            }
            == {"follow-lead", "follow-partner"},
            "no handover",
        )
        require(
            v["boundary"][0]["level"] == v["alert"]["book"] == 0
            and not v["boundary"][0]["covering"]
            and v["q"]["detail"]["kind"] != "unbound",
            "unbound draw",
        )
        t = roving.first(v)[0]
        audit.column(v, t)
        audit.magic(v, t)
        audit.original.response(v)
        audit.original.known.history.gate({k: x for k, x in v.items() if k != "salvos"})
    if previous["stop"] == "occupied return":
        first = min(
            (e["at"] for e in v["research"] if e["kind"] == "reading-start"),
            default=v["at"],
        )
        entrants = {
            i
            for at, i, op, dest in v["approachSteps"]
            if previous["at"] <= at < first
            and dest == "survey-north"
            and op in ("walk", "dash")
        }
        require(
            entrants == old.TEAM
            and not any(r["hp"] for r in v["residents"])
            and first < v["at"],
            "reader skipped guards",
        )


def examine(v):
    require(
        not roving.first(v) and not v["passed"] and not v["proof"], "premature goal"
    )
    (arrival,) = [
        t
        for t, g, op, to in v["approachSteps"]
        if g == "wizard"
        and to == "area32"
        and t >= next(r["at"] for r in v["decision"] if r["kind"] == "actual-departure")
    ]
    visited = set()
    wake = {}
    looked = []
    waits = []
    for z in v["vigil"]:
        a = z["at"]
        if z["kind"] == "examined-ally":
            require(
                z["actor"] == "wizard"
                and z["point"] == "area32"
                and a >= arrival
                and z["target"] not in visited
                and [a, "wizard", "check-court", z["target"], "main"]
                in v["examinations"]
                and (not looked or looked[-1] + 6 <= a),
                "unseen patient",
            )
            visited.add(z["target"])
            looked.append(a)
        elif z["kind"] == "stable-recovery":
            require(z["amount"] == 1 and z["actor"] not in wake, "extra recovery")
            wake[z["actor"]] = a
        else:
            require(
                z["kind"] == "guarded-wait"
                and z["point"] == "area32"
                and visited
                and a >= z["since"] >= arrival
                and not any(x["hp"] for x in v["residents"]),
                "wait under fire",
            )
            waits.append(a)
    after = [
        r
        for r in v["spells"]
        if waits and r[0] >= waits[0] and r[2] == "cast-healing-word"
    ]
    for when, who, op, rank, route, to in after:
        require(
            who == "cleric"
            and route == "slot"
            and wake.get(who, when + 1) <= when < wake.get(to, when + 1)
            and (to == "kelson" or v["q"]["assist"] and to in visited),
            "treating too early or too late",
        )
    if v["stop"] == "account received":
        require(
            v["examinations"][-1]
            == [v["at"], "wizard", "interview", "kelson", "exclusive"]
            and "lore" in v["knowledge"]["wizard"]
            and ("kelson" in wake or any(r[-1] == "kelson" for r in after))
            and not v["alert"]["book"]
            and held(v)["able"] == 4,
            "missing patient",
        )
    elif v["stop"] == "new alert":
        require(
            waits[-1] == v["at"] == 14412 and v["alert"]["book"] == 1, "missed alarm"
        )
    elif v["stop"] == "contested":
        require(
            not waits and not visited and any(z["hp"] for z in v["residents"]),
            "free search",
        )
    elif v["stop"] == "requested":
        call = v["calls"][-1]
        require(
            not waits
            and any(z.get("dead") for z in v["vigil"])
            and call["received"]
            and call["at"] == v["at"]
            and call["receiver"] == "syranna"
            and call["actor"] == v["key"]["holder"] == "wizard"
            and v["key"]["at"] == "stone32"
            and "rebel-key" in call["keys"]
            and any(
                looked[-1] < t <= call["at"] - 6 and who == "wizard" and to == "stone32"
                for t, who, _, to in v["approachSteps"]
            ),
            "no verified contact",
        )
    else:
        raise ValueError("review new outcome")
    return {
        "found": len(visited),
        "healer": wake.get("cleric"),
        "patient": wake.get("kelson"),
        "alert": v["alert"]["book"],
        "assisted": sum(e[-1] != "kelson" for e in after),
        "treated": sum(e[-1] == "kelson" for e in after),
        "ranks": sum(e[3] for e in after),
    }


def calculate(load):
    programs = {k: [h, digest(d())] for k, (h, d) in PROGRAMS.items()}
    info = {
        "schema": "2e-vigil-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "programs": programs,
        "prior": sha((roving.court_report.PUBLIC / "evidence.json").read_bytes()),
        "sources": {n: sha((HERE / ("legion_" + n)).read_bytes()) for n in FILES},
        "chapter": {p: digest(read(roving.BOOK, roving.ZONE + p)) for p in PARTS},
    }
    base = roving.sources()
    remain = {
        k[1:]: v for k, v in base.items() if k[0] == "post" and not roving.first(v)
    }
    follow = remain.copy()
    clocks = []
    counts = Counter()
    first = {}
    for tag, packets in [
        ("longer", court.cases(base)),
        ("vigil", vigil.requests(base, lambda q: follow[q["level"], q["seed"]])),
    ]:
        for q in packets:
            key = q["level"], q["seed"]
            v = load(tag, digest(q), q)
            require(
                v["q"] == q and [v["code"], v["driver"]] == programs[tag], "stale case"
            )
            counts[tag] += 1
            if tag == "longer":
                check(v, remain[key])
                follow[key] = v
            else:
                earlier = follow[key]
                check(v, earlier)
                require(
                    earlier["stop"] in ("Kelson", "laboratory companions"),
                    "already spoke",
                )
                row = examine(v)
                clocks.append(
                    dict(
                        level=key[0],
                        seed=key[1],
                        help=int(q["assist"]),
                        stop=v["stop"],
                        at=v["at"],
                        **row,
                    )
                )
                if not q["assist"]:
                    first[key] = v
                else:
                    require(
                        first[key]["examinations"][: row["found"]]
                        == v["examinations"][: row["found"]]
                        and first[key]["scuffle"] == v["scuffle"],
                        "moved encounter",
                    )
                    follow[key] = v
    require(
        counts == {"longer": 40, "vigil": 24} and len(follow) == 57,
        "unbalanced control",
    )
    info["counts"] = dict(counts)
    rows = []
    groups = Counter()
    for key, v in sorted(follow.items()):
        counters = held(v)
        label = (
            "complete"
            if old.old.full(v)
            else "alive-with-loss"
            if counters["able"] and counters["dead"]
            else "down-with-loss"
            if counters["dead"]
            else "alive"
            if counters["able"]
            else "down"
        )
        groups[label] += 1
        rows.append(
            dict(
                level=key[0],
                seed=key[1],
                original=remain[key]["stop"],
                initiallyAble=held(remain[key])["able"],
                stop=v["stop"] or "delivered",
                at=v["at"],
                **counters,
                cohort=label,
                complete=int(old.old.full(v)),
                contact=int(v["stop"] == "requested"),
                priestDead=int(
                    next(x for x in v["final"] if x["id"] == "cleric")["dead"]
                ),
                stamp=digest(v["q"]),
            )
        )
    return info, [
        rows,
        clocks,
        [{"cohort": k, "starts": n} for k, n in sorted(groups.items())],
    ]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    for addr, _ in PROGRAMS.values():
        verify_bundle(root / "vault" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v["q"] == q, "request swapped")
            raw = encode([tag, key, {x: y for x, y in v.items() if x != "q"}])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 300000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "closures")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed ledger")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(tag, key, q):
            label, k, v = json.loads(next(f))
            require((tag, key) == (label, k), "wrong room")
            require("q" not in v, "unexpected embedded declaration")
            return v | {"q": q}

        expected, rows = calculate(load)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "closures" else "")
            and n == len(table)
            and sha((folder / file).read_bytes()) == s
            and data(folder / file)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()}
                for r in table
            ],
            "changed table",
        )
    return expected["counts"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
