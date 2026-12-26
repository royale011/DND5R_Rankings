"""Put each continuation back at the actual crossing. Never backfill an unbound draw."""

from . import reader_aid, roving, roving_aid, roving_front
from . import roving_alert as ledger
from . import roving_audit as audit
from .chain_catalog import require
from .handoff_study import full
from .validation import digest

STAGES = ("old", "turn", "aim", "aid")
KINDS = ("off", "single", "file")


def clocks():
    (v,) = [t["record"] for t in reader_aid.verify() if t["record"]["alert"]["book"]]
    require(
        v["alert"]["book"] == 1 and v["q"]["company"] == "pair", "different alert run"
    )
    when = v["at"] - v["alert"]["insideRemainder"]
    wake = next(
        e["at"]
        for e in v["treatment"]
        if e["kind"] == "stable-recovery" and e["actor"] == "cleric"
    )
    t = roving.first(v)[0]
    require(
        when < wake < t and v["alert"]["outsideRemainder"] == 0, "merged distant time"
    )
    cases = [
        ledger.Occasion("readers", "four-hours", when, "hall", "hall", 0, 1, False),
        ledger.Occasion("party", "g31-g33", t, "hall", "outpost", 1, 1, True),
    ]
    require(ledger.check_sequence(cases) == (2, 2, 2), "lost decision")
    for e in cases:
        yield dict(
            level=v["q"]["level"], seed=v["q"]["seed"], wake=wake, **ledger.describe(e)
        )


def checked(get):
    base = roving.sources()
    records = {}
    for tag, cases in [
        ("roving", roving.cases(base)),
        ("response", roving_front.cases(base)),
    ]:
        for q in cases:
            v = get(tag, q)
            original = base[q["dispatch"], q["level"], q["seed"]]
            audit.verify(original, v)
            records[tag, digest(q)] = v
    for q in roving_aid.plans(lambda q: records["response", digest(q)]):
        v = get("triage", q)
        audit.verify(base[q["dispatch"], q["level"], q["seed"]], v)
        old = records["response", digest(q)]
        require(
            old["boundary"] == v["boundary"]
            and old["salvos"] == v["salvos"]
            and old["blasts"] == v["blasts"],
            "different rescue",
        )
        records["triage", digest(q)] = v
    return base, records


def choose(records, v, kind, stage):
    if not roving.first(v):
        return v
    mode = v["q"]["dispatch"]
    if kind == "off" and mode == "post":
        return v
    require(kind in KINDS and stage in STAGES, "unknown replay")
    q = roving.option(
        v,
        mode,
        "file" if kind == "off" else kind,
        "vacant" if kind == "off" else "once",
    )
    if stage == "old":
        return records["roving", digest(q)]
    # A sole ranged wight cannot satisfy the two-target rule.
    q["aim"] = stage in ("aim", "aid") and (mode == "entrance" or kind != "single")
    row = records["response", digest(q)]
    if stage == "aid" and roving_aid.eligible(row):
        return records["triage", digest(q)]
    return row


def costs(v):
    t = roving.first(v)[0]
    used = [r for r in v["spells"] if r[0] >= t and r[3] and r[4] == "slot"]
    return dict(
        seconds=v["at"] - t,
        actions=sum(e[1].startswith("roaming-") for e in v["salvos"]),
        usages=len(used),
        ranks=sum(e[3] for e in used),
        words=sum(e[2] == "cast-healing-word" for e in used),
        offset=len(v.get("blasts", [])),
        fallen=sum(e["kind"] == "fallen" and e["at"] >= t for e in v["care"]),
        died=sum(a["dead"] for a in v["final"]),
        incapable=sum(not a["hp"] and not a["dead"] for a in v["final"]),
    )


def summary(vs):
    return dict(
        n=len(vs),
        complete=sum(full(v) for v in vs),
        passage=sum(v["passed"] for v in vs),
        g31=sum("g31" in v["halted"] for v in vs),
        g33=sum("g33" in v["halted"] for v in vs),
    )


def metrics(base, records):
    openings = []
    branches = []
    totals = []
    for mode in ("post", "entrance"):
        allv = [v for k, v in sorted(base.items()) if k[0] == mode]
        require(
            len(allv) == 128
            and len(set((v["q"]["seed"], v["q"]["level"]) for v in allv)) == 128,
            "duplicates",
        )
        for v in allv:
            q = v["q"]
            e = audit.crossing(v)
            key = dict(
                garrison=mode, level=q["level"], seed=q["seed"], entered=int(bool(e))
            )
            if e:
                die = ledger.draw(e, q["level"], q["seed"])
                kind = {
                    "Orc": "file",
                    "Gnoll": "file",
                    "Wight": "single",
                    "none": "off",
                }.get(die["detail"])
                if kind in ("file", "single"):
                    actual = roving.option(v, mode, kind)["detail"]
                    require(
                        (actual["type"], actual["count"])
                        == (die["detail"], die["count"]),
                        "unmatched table result",
                    )
            else:
                kind = "off"
                die = dict.fromkeys(("a", "b", "kind", "sub", "detail", "count"))
            # A deferred result is not a failed receipt. This is an illustration
            # of the table conditional on deciding to roll in the first place.
            results = {}
            for rule in ledger.POLICIES:
                rolls = e.rolls(rule) if e else 0
                require(rolls <= 1, "not a single draw")
                branch = kind if rolls else "off"
                value = choose(records, v, branch, "aid") if branch else None
                results[rule] = rolls
                results[rule + "Status"] = (
                    "pending-table"
                    if value is None
                    else "complete"
                    if full(value)
                    else "partial"
                    if value["passed"] or value["halted"]
                    else "before-return"
                )
            openings.append(
                key
                | dict(
                    at=e.at if e else None,
                    blocking=" ".join(e.blocking) if e else "",
                    book=v["alert"]["book"],
                    project=v["alert"]["project"],
                )
                | die
                | results
            )
        for stage in STAGES:
            quiet = [choose(records, v, "off", stage) for v in allv]
            for kind in KINDS:
                run = [choose(records, v, kind, stage) for v in allv]
                for scope in (
                    "opening",
                    "before-relief",
                    "books",
                    "books-A",
                    "books-B",
                ):
                    indices = [
                        j
                        for j, v in enumerate(allv)
                        if scope == "opening"
                        or (
                            scope == "before-relief"
                            and roving.first(v)
                            and "lag" not in v["q"]
                        )
                        or (
                            scope.startswith("books")
                            and "lag" in v["q"]
                            and scope
                            in (
                                "books",
                                "books-A" if v["q"]["seed"] < 1000 else "books-B",
                            )
                        )
                    ]
                    active = [j for j in indices if roving.first(allv[j])]
                    cases = [run[j] for j in indices]
                    extra = [costs(run[j]) for j in active]
                    totals.append(
                        dict(
                            garrison=mode,
                            stage=stage,
                            patrol=kind,
                            scope=scope,
                            returns=len(active),
                            **summary(cases),
                            lost=sum(
                                full(quiet[j]) and not full(run[j]) for j in active
                            ),
                            gained=sum(
                                full(run[j]) and not full(quiet[j]) for j in active
                            ),
                            **{k: sum(c[k] for c in extra) for k in extra[0]},
                        )
                    )
                    if scope != "opening":
                        continue
                    for j in active:
                        before = allv[j]
                        v = run[j]
                        q = v["q"]
                        branches.append(
                            dict(
                                garrison=mode,
                                stage=stage,
                                patrol=kind,
                                level=q["level"],
                                seed=q["seed"],
                                book=int("lag" in before["q"]),
                                presence=len(audit.crossing(before).blocking),
                                at=roving.first(v)[0],
                                end=v["at"],
                                both=int(full(v)),
                                nodes=" ".join(v["halted"]),
                                passage=int(v["passed"]),
                                stop=v["stop"],
                                **costs(v),
                            )
                        )
    return totals, openings, branches, list(clocks()), list(ledger.edges())
