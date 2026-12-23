"""Pair the reconstructed groups without assigning failures to missing continuations."""

from collections import Counter, defaultdict

from . import handoff_audit as audit
from . import handoff_cask as cask
from . import handoff_catalog as cat
from .chain_catalog import require
from .validation import digest


def barrels(get, programs, scripts):
    old = cask.before()
    rows = []
    blocked = {}
    for kind, s, latch in cask.trials():
        v = get("cask", digest([kind, s, latch]))
        cat.identify(v, s, kind, programs, scripts)
        require((v["latch"], v["kind"]) == (latch, kind), "wrong intervention")
        strict = "field" if kind == "probe" else "clear"
        result = audit.cask(v, old[kind, digest(s)], old[strict, digest(s)])
        rows.append(result)
        key = kind, digest(s)
        if result["passage"]:
            track = v["examination"]["track"]
            prefix = track[: next(i for i, e in enumerate(track) if "operation" in e)]
            if latch == "locked":
                blocked[key] = prefix
            else:
                require(blocked.pop(key) == prefix, "informed by hidden lock")
    require(not blocked and len(rows) == 25, "incomplete physical controls")
    return rows


def path(q):
    if "otherWall" in q:
        if not q["otherWall"]:
            return "one-wall-" + q["patrol"]
        if q["patrol"] != "pair":
            return q["patrol"]
        if q["delay"]:
            return "delay"
        if q["glass"]:
            return "glass"
    if q["kit"] != "class":
        return q["kit"]
    if q["condition"] != "gala":
        return q["condition"]
    return q["plan"]


def museum(rows):
    table = defaultdict(list)
    for name, items in rows.items():
        for row in items:
            q = row["q"]
            part = "A" if q["seed"] in cat.gallery_trials.SEEDS[:24] else "B"
            for batch, team in (("both", "both"), (part, "both"), ("both", q["team"])):
                table[name, path(q), team, batch, q["subject"]].append(row)

    def known(v):
        return 100 if v["receipt"] else 25

    for k, a in sorted(table.items()):
        name, plan, team, batch, subject = k
        refs = table[name, plan, team, batch, "Ref"]
        require(
            [(r["q"]["seed"], r["q"]["team"]) for r in a]
            == [(r["q"]["seed"], r["q"]["team"]) for r in refs],
            "unmatched museum",
        )
        n = len(a)

        def limits(row):
            return (known(row), known(row)) if row["final"] else (0, 100)

        pairs = [(limits(v), limits(ref)) for v, ref in zip(a, refs, strict=True)]
        lo = sum(x[0] - y[1] for x, y in pairs) / n if subject != "Ref" else 0
        hi = sum(x[1] - y[0] for x, y in pairs) / n if subject != "Ref" else 0

        def completed(row, act):
            return any(e[2:] == [act, "completion"] for e in row["timeline"])

        yield dict(
            program=name,
            choice=plan,
            team=team,
            batch=batch,
            subject=subject,
            paired=n,
            deliveries=sum(x["receipt"] for x in a),
            refDeliveries=sum(x["receipt"] for x in refs),
            unknown=sum(not x["final"] for x in a),
            refUnknown=sum(not x["final"] for x in refs),
            netLowPP=round(lo, 5),
            netHighPP=round(hi, 5),
            bothResolved=sum(
                v["final"] and ref["final"] for v, ref in zip(a, refs, strict=True)
            ),
            samePerson=sum(
                x["route"]["finder"] == x["route"]["opener"] == x["route"]["carrier"]
                for x in a
            ),
            reports=sum(len(x["findings"]) for x in a),
            foundAtV9=sum(
                x["route"].get("source") == "ore" and bool(x["route"]["finder"])
                for x in a
            ),
            noRoute=sum(not x["route"]["finder"] for x in a),
            lockpick=sum(completed(x, "pick-jade") for x in a),
            smashed=sum(completed(x, "break-case") for x in a),
            exchanges=sum(completed(x, "pass-jade") for x in a),
            swaps=sum(completed(x, "swap") for x in a),
            pedestalTriggered=sum(bool(x["alarm"]) for x in a),
            interruptedByCase=sum(
                x["route"]["why"] in ("bay return", "caught at cabinet") for x in a
            ),
            cutAtDoor=sum(x["route"]["why"] == "barred" for x in a),
        )


def full(v):
    return len(v["halted"]) == 2 and v["passed"]


def monitor(v):
    # Only the portion before the black-gate controller. Kelson and
    # emergency spellcasting at a gate have their own records.
    recorded = [
        e
        for e in v.get("care", [])
        if e["at"] <= v["start"]["at"] and e.get("target") != "kelson"
    ]
    fallen = set()
    saves = Counter()
    early = late = 0
    for e in recorded:
        who = e.get("target", e["actor"])
        if e["kind"] == "fallen":
            fallen.add(who)
            saves[who] = 0
        if e["kind"] == "approach-save":
            saves[who] += 1
        if e["kind"] == "healing" and not e["before"]["hp"]:
            if saves[who]:
                late += 1
            else:
                early += 1
    return dict(
        fall=int(bool(fallen)),
        wizardDown=int("wizard" in fallen),
        clericDown=int("cleric" in fallen),
        earlyAid=early,
        laterAid=late,
        dead=sum(t["dead"] for t in v.get("final", [])),
        unconscious=sum(not t["hp"] and not t["dead"] for t in v.get("final", [])),
    )


def vault(rows):
    grouped = defaultdict(list)
    for name, a in rows.items():
        for v in a:
            q = v["q"]
            mode = q.get("tactic", q.get("post", q["kind"]))
            for level, block in (
                (0, "both"),
                (q["level"], "both"),
                (0, "A" if q["seed"] < 1000 else "B"),
            ):
                grouped[name, mode, level, block].append(v)
    for key, a in sorted(grouped.items()):
        name, mode, level, block = key

        def count(fn):
            return sum(bool(fn(r)) for r in a)

        def measured(field):
            return sum(monitor(x)[field] for x in a) if "care" in a[0] else None

        yield dict(
            program=name,
            mode=mode,
            level=level,
            batch=block,
            n=len(a),
            crossWhite=count(
                lambda v: sum(e[2] == "cross-white" for e in v["line"]) == 4
            )
            if "line" in a[0]
            else None,
            followed=count(lambda v: v.get("passage")) if "line" in a[0] else None,
            firstNode=count(lambda v: v["phases"]),
            disruptedTwice=count(lambda v: len(v["halted"]) == 2),
            followup=count(lambda v: v["passed"]),
            both=count(full),
            oneNode=count(lambda v: len(v["halted"]) == 1),
            problem=count(lambda v: v.get("problem")) if "problem" in a[0] else None,
            preGateFall=measured("fall"),
            wizardDown=measured("wizardDown"),
            clericDown=measured("clericDown"),
            earlyAid=measured("earlyAid"),
            laterAid=measured("laterAid"),
            successfulAfterFall=count(lambda v: monitor(v)["fall"] and full(v))
            if "care" in a[0]
            else None,
            afterWizardDown=count(lambda v: monitor(v)["wizardDown"] and full(v))
            if "care" in a[0]
            else None,
            deathsAtStop=measured("dead"),
            unconsciousAtStop=measured("unconscious"),
            killedTroll=count(lambda v: any(t[-1] for t in v["troll"]))
            if "troll" in a[0]
            else None,
            evokerAttacked=count(lambda v: any(e[1] == "evoker" for e in v["salvos"]))
            if "salvos" in a[0]
            else None,
        )


def pairings(rows):
    for name, options in (
        ("aid", [("post", "chase"), ("chase", "hold"), ("unassisted", "chase")]),
        (
            "guards",
            [
                ("post", "chase"),
                ("chase", "hold"),
                ("post", "hold-post"),
                ("hold-post", "hold"),
                ("unassisted", "chase"),
                ("defend-post", "defend-chase"),
                ("defend-hold-post", "defend-hold"),
                ("defend-chase", "defend-hold"),
                ("defend-post", "defend-hold-post"),
                *[(m, "defend-" + m) for m in ("chase", "post", "hold", "hold-post")],
            ],
        ),
    ):

        def fetch(m):
            z = rows["guards"] if name == "guards" else rows["aid-" + m]
            return {
                (v["q"]["seed"], v["q"]["level"]): v for v in z if v["q"]["tactic"] == m
            }

        for x, y in options:
            one, two = fetch(x), fetch(y)
            require(one.keys() == two.keys() and len(one) == 128, "unpaired")
            for batch in ("both", "A", "B"):
                pairs = [
                    (a, two[k])
                    for k, a in one.items()
                    if batch == "both" or batch == ("A" if k[0] < 1000 else "B")
                ]
                if x != "unassisted" and ("hold" in x) == ("hold" in y):
                    require(
                        all(a["earlier"] == b["earlier"] for a, b in pairs),
                        "changed pre-door decisions",
                    )
                yield dict(
                    program=name,
                    first=x,
                    second=y,
                    batch=batch,
                    n=len(pairs),
                    sameApproach=sum(a["earlier"] == b["earlier"] for a, b in pairs),
                    firstOnly=sum(full(a) and not full(b) for a, b in pairs),
                    secondOnly=sum(full(b) and not full(a) for a, b in pairs),
                    both=sum(full(a) and full(b) for a, b in pairs),
                    neitherConfirmed=sum(not full(a) and not full(b) for a, b in pairs),
                    firstDeaths=sum(monitor(a)["dead"] for a, b in pairs),
                    secondDeaths=sum(monitor(b)["dead"] for a, b in pairs),
                )


def study(get, programs):
    scripts = cat.drivers()
    require(programs.keys() == scripts.keys(), "program count")
    casks = barrels(get, programs, scripts)
    rooms, ledger = {}, {}

    def enter(group, s):
        value = get(group, digest(s))
        cat.identify(value, s, group, programs, scripts)
        if group in ("1C", "wall"):
            audit.gallery(value, group == "wall")
            rooms.setdefault(group, []).append(value)
        else:
            audit.gate(value)
            ledger.setdefault(group, []).append(value)
        return value

    for name, subjects in cat.requests():
        for s in subjects:
            enter(name, s)
    openings = {}
    for v in ledger["2E"]:
        q = v["q"]
        key = q["level"], q["seed"]
        require(
            openings.setdefault(key, v["start"]) == v["start"],
            "different state before the choice",
        )
        down = any(t.get("down") for t in v["phases"])
        for label, condition in (
            ("rescue", down or q["seed"] == 3),
            ("reserve", any(t["stop"] == "reassess" for t in v["phases"])),
        ):
            if condition:
                other = enter(label, q)
                require(other["start"] == v["start"], "erased casualties")
                if down:
                    require(
                        any(t.get("down") and t.get("up") for t in other["phases"]),
                        "unverified rescue",
                    )
    return (
        casks,
        list(museum(rooms)),
        list(vault(ledger)),
        list(pairings(ledger)),
        [
            dict(program=k, mode=mode, stop=reason, n=n)
            for k, a in sorted(ledger.items())
            for (mode, reason), n in sorted(
                Counter(
                    (
                        x["q"].get("tactic", x["q"].get("post", x["q"]["kind"])),
                        x["stop"] or "returned",
                    )
                    for x in a
                ).items()
            )
        ],
    )
