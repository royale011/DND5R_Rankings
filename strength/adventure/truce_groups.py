"""Outcomes at fixed windows. Never pool mutually exclusive choices or assign unknowns zero."""

from collections import Counter

from . import terms, truce_patience, truce_pressure
from . import truce_audit as audit
from . import truce_relief as relief
from . import truce_shelf as shelf
from .chain_catalog import require
from .handoff_study import full

SOURCES = ("assured", "clear")


def key(v):
    q = v["q"]
    return q["seed"], q["level"], q["tactic"]


def keyset():
    for label in sorted(terms.PROFILES, key=lambda k: k != "assured"):
        yield (
            ("obstruction" if label == "door" else "terms"),
            label,
            terms.registered(label),
        )
    for pace in truce_pressure.OPTIONS:
        yield "pressure", pace, truce_pressure.cases(pace)
    yield "dodge", "dodge", truce_patience.cases()
    for time in ("first", "second"):
        yield "relief", time, relief.cases(time)


def both(a, b):
    for k in ("earlier", "line", "passage", "approachStamp"):
        require(a[k] == b[k], "unmatched opening " + k)


def books_guard(variants):
    # For any given stop, the information actually revealed must be the first
    # thing to diverge. Future material cannot cause an earlier search.
    a, b, c = variants
    for v in variants:
        require(
            v["decision"] == a["decision"]
            and v["care"] == a["care"]
            and v["leverage"] == a["leverage"],
            "read ahead",
        )

    def before(r):
        t = next((e["at"] for e in r["books"] if e["kind"] == "examined-shelf"), 10**8)
        return [u for u in r["trail32"] if u[0] < t], [
            (e["at"], e["room"]) for e in r["books"] if e["at"] <= t
        ]

    require(before(a) == before(b) == before(c), "future clue moved first search")
    require(
        [(e["at"], e["room"]) for e in b["books"]]
        == [(e["at"], e["room"]) for e in c["books"]],
        "future clue moved second search",
    )


def run(get, parents):
    scenarios = {}
    facts = []
    for name, label, queue in keyset():
        g = scenarios[label] = {}
        for q in queue:
            v = get(name, q)
            audit.check(v)
            opening = key(v)
            require(opening not in g, "duplicate condition")
            audit.same_start(v, parents[opening])
            if label != "assured":
                ref = scenarios["assured"][opening]
                both(v, ref)
                if label in (
                    "half",
                    "promise",
                    "clear",
                    "no-protection",
                    "door",
                    "temple",
                ):
                    require(
                        [e for e in v["leverage"] if e[1] != "phaia"]
                        == ref["leverage"],
                        "changed injury before proposal",
                    )
                if label == "dodge":
                    attack = scenarios["wait"][opening]
                    require(
                        v["leverage"] == attack["leverage"][:1]
                        and [t for t in v["spells"] if t[5] == "phaia"]
                        == [t for t in attack["spells"] if t[5] == "phaia"][:1],
                        "double attack in time control",
                    )
                    if len(attack["leverage"]) > 1:
                        require(
                            any(
                                t[:4]
                                == [
                                    attack["leverage"][1][0],
                                    "wizard",
                                    "2e-dodge",
                                    "main",
                                ]
                                for t in v["entry"]
                            ),
                            "defensive action not paid",
                        )
                if label == "first" and audit.choice(ref):
                    require(
                        audit.choice(v) == audit.choice(ref),
                        "replaced a standing decision",
                    )
                if label in (
                    "promise",
                    "half",
                    "clear",
                    "no-protection",
                    "door",
                    "temple",
                    "volley",
                    "quiet",
                ):
                    require(
                        bool(audit.choice(ref)) == bool(audit.choice(v)),
                        "lost opportunity",
                    )
            g[opening] = v
            if v["terms"]:
                facts.append(record(label, v))
    for label in SOURCES:
        for room in shelf.SHELVES:
            scenarios[label + "-" + room] = {}
        for k, old in scenarios[label].items():
            probes = []
            for room in shelf.SHELVES:
                if old["stop"] == "no bargain":
                    v = get("shelf", old["q"] | {"books": room})
                    audit.check(v)
                    audit.shelf(v, old)
                    probes.append(v)
                else:
                    v = old
                scenarios[label + "-" + room][k] = v
            if probes:
                books_guard(probes)
    return (
        list(summary(scenarios)),
        list(pairs(scenarios)),
        facts,
        list(research(scenarios)),
        list(halt(scenarios)),
    )


def record(label, v):
    q = v["q"]
    d = audit.choice(v) or {}
    h = audit.exit_row(v)
    heard = any(e[2] == "phaia-bargain" for e in v["terms"])
    return dict(
        condition=label,
        tactic=q["tactic"],
        level=q["level"],
        seed=q["seed"],
        entry=v["terms"][0][0],
        actor=d.get("actor"),
        offered=d.get("at"),
        danger=d.get("danger"),
        canLeave=d.get("clear"),
        answer=d.get("answer"),
        helped=d.get("helped"),
        faces="/".join(str(z) for z in d.get("faces", [])),
        check=d.get("total"),
        dc=d.get("dc"),
        trusted=d.get("trust"),
        received=heard,
        exit=h["destination"],
        left=h["at"],
        passed=v["passed"],
        nodes=len(v["halted"]),
        both=full(v),
        at=v["at"],
        stop=v["stop"],
    )


def batches(g):
    for tactic in ("chase", "defend-chase"):
        for block in ("both", "A", "B", "L9", "L10"):
            a = [
                k
                for k in g
                if k[2] == tactic
                and block in ("both", "A" if k[0] < 1000 else "B", "L" + str(k[1]))
            ]
            require(
                a and len(a) == (len(g) // 2 if block == "both" else len(g) // 4),
                "missing batch",
            )
            yield tactic, block, a


def summary(groups):
    for label, g in groups.items():
        for tactic, batch, keys in batches(g):
            a = [g[k] for k in keys]
            declarations = [e for r in a if (e := audit.choice(r))]
            old = [r for r in a if "books" in r]
            yield dict(
                condition=label,
                tactic=tactic,
                batch=batch,
                n=len(a),
                inLab=sum(bool(v["terms"]) for v in a),
                offered=len(declarations),
                danger=sum(d["danger"] for d in declarations),
                clear=sum(d["clear"] for d in declarations),
                preferredFlight=sum(
                    d["answer"] == "prefer flight" for d in declarations
                ),
                secondShots=sum(
                    sum(e[1] == "wizard" and e[5] == "phaia" for e in r["spells"]) > 1
                    for r in a
                ),
                checks=sum(bool(d["faces"]) for d in declarations),
                helped=sum(d["helped"] for d in declarations),
                trusted=sum(d["trust"] for d in declarations),
                heard=sum(any(e[2] == "phaia-bargain" for e in v["terms"]) for v in a),
                exits=sum(bool(audit.exit_row(v)) for v in a),
                rogue=sum(d["actor"] == "rogue" for d in declarations),
                relay=sum(
                    any(e[2] == "report" and e[4] == "wizard" for e in v["activity"])
                    for v in a
                ),
                rescued=sum(
                    any(
                        e["kind"] == "healing"
                        and e.get("target") == "kelson"
                        and e["after"]["hp"]
                        for e in v["care"]
                    )
                    for v in a
                ),
                returns=len(old),
                read=sum(bool(v.get("books")) for v in old),
                bothViaBooks=sum(full(v) for v in old),
                nodes=sum(len(v["halted"]) for v in a),
                followup=sum(v["passed"] for v in a),
                complete=sum(full(v) for v in a),
                deathsAtCut=sum(p["dead"] for v in a for p in v["final"]),
                downAtCut=sum(
                    p["hp"] == 0 and not p["dead"] for v in a for p in v["final"]
                ),
            )


def pairs(groups):
    options = [
        ("half", "assured"),
        ("promise", "assured"),
        ("promise", "volley"),
        ("clear", "assured"),
        ("assured", "first"),
        ("first", "second"),
        ("second", "wait"),
        ("first", "wait-brief"),
        ("wait-half", "wait"),
        ("dodge", "wait"),
        ("second", "dodge"),
    ]
    options.extend(("clear-" + k, "assured-" + k) for k in shelf.SHELVES)
    for x, y in options:
        require(groups[x].keys() == groups[y].keys(), "unpaired")
        for tactic, batch, keys in batches(groups[x]):
            status = Counter((full(groups[x][k]), full(groups[y][k])) for k in keys)
            yield dict(
                first=x,
                second=y,
                tactic=tactic,
                batch=batch,
                n=len(keys),
                secondOnly=status[False, True],
                firstOnly=status[True, False],
                both=status[True, True],
                neitherConfirmed=status[False, False],
            )


def research(groups):
    for label in SOURCES:
        for k, o in groups[label].items():
            if o["stop"] != "no bargain":
                continue
            for room in shelf.SHELVES:
                v = groups[label + "-" + room][k]
                read = [e for e in v["books"] if e["kind"] == "examined-shelf"]
                yield dict(
                    terms=label,
                    tactic=k[2],
                    level=k[1],
                    seed=k[0],
                    relevant=room,
                    found=len(read),
                    seconds=sum(e["at"] - e["start"] for e in read),
                    departed=o["at"],
                    end=v["at"],
                    received=v["proof"]["at"] if v["passed"] else None,
                    nodes=len(v["halted"]),
                    complete=full(v),
                    stop=v["stop"],
                )


def halt(groups):
    for name, values in groups.items():
        for (t, s), n in sorted(
            Counter((k[2], v["stop"] or "returned") for k, v in values.items()).items()
        ):
            yield dict(condition=name, tactic=t, stop=s, n=n)
