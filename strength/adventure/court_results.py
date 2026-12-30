"""Always put unaffected openings back. Never turn a conditional continuation into extra trials."""

from collections import defaultdict

from . import court_audit as audit
from . import (
    court_company,
    court_inquiry,
    court_patrol,
    court_pause,
    court_token,
    court_watch,
    exhibit_delay,
    exhibit_duty,
)
from .chain_catalog import require
from .handoff_study import full
from .validation import digest


def key(v):
    q = v["q"]
    return q["level"], q["seed"], q["tactic"]


def cost(r):
    return sum(
        e["at"] - e["start"]
        for e in r.get("research", [])
        if e["kind"] in ("reading-complete", "reading-broken")
    )


def describe(a):
    return dict(
        n=len(a),
        entered=sum(bool(t["terms"]) for t in a),
        offered=sum(
            any(z["kind"] == "consider-terms" for z in t["decision"]) for t in a
        ),
        heard=sum(any(v[2] == "phaia-bargain" for v in x["terms"]) for x in a),
        scout=sum(bool(audit.events(t, "checked-room")) for t in a),
        opened=sum(len(audit.events(t, "checked-room")) for t in a),
        read=sum(bool(audit.events(t, "reading-start")) for t in a),
        examined=sum(len(audit.events(t, "reading-complete")) for t in a),
        disrupted=sum(bool(audit.events(t, "reading-broken")) for t in a),
        relief=sum(bool(audit.events(t, "reinforcements", "patrol")) for t in a),
        studySeconds=sum(cost(t) for t in a),
        nodes=sum(len(t["halted"]) for t in a),
        received=sum(t["passed"] for t in a),
        complete=sum(full(t) for t in a),
        viaBooks=sum(full(t) and bool(audit.events(t, "reading-complete")) for t in a),
        deadAtCut=sum(x["dead"] for t in a for x in t["final"]),
        downAtCut=sum(not x["dead"] and not x["hp"] for t in a for x in t["final"]),
        maxAlert=max(t["alert"]["book"] for t in a),
        projectMax=max(t["alert"]["project"] for t in a),
    )


def parts(group):
    for tag in ("all", "A", "B", "9", "10"):
        a = [
            v
            for v in group
            if tag
            in ("all", str(v["q"]["level"]), "A" if v["q"]["seed"] < 1000 else "B")
        ]
        if a:
            yield tag, a


def same(v, w, fields, reason):
    for field in fields:
        require(v[field] == w[field], reason + " " + field)


def disclosure(v):
    q = v["q"]
    check = audit.events(v, "reading-start")[0]
    over = [e for e in v["research"] if e["at"] <= check["at"]]
    return (q["policy"], key(v), digest(over), check["at"])


def pair(a, b):
    right = {key(w): w for w in b}
    require(
        {key(v) for v in a} == set(right) and len(a) == len(right) == len(b),
        "wrong opening",
    )
    return dict(
        firstOnly=sum(full(v) and not full(right[key(v)]) for v in a),
        secondOnly=sum(not full(v) and full(right[key(v)]) for v in a),
        both=sum(full(v) and full(right[key(v)]) for v in a),
        neitherConfirmed=sum(not full(v) and not full(right[key(v)]) for v in a),
    )


def traces(folder, v):
    q = v["q"]
    started = audit.events(v, "reading-start")
    readings = audit.events(v, "reading-complete")
    contact = audit.events(v, "patrol-contact", "patrol")
    arrival = audit.events(v, "reinforcements", "patrol")
    opened = audit.events(v, "checked-room")
    return dict(
        run=folder,
        seed=q["seed"],
        level=q["level"],
        tactic=q["tactic"],
        proposal=q["policy"],
        source=q.get("source"),
        dispatch=q.get("dispatch"),
        option=q.get("token", q.get("company", q.get("pause"))),
        rooms=" ".join(e["door"] for e in opened),
        first=started[0]["at"] if started else None,
        relief=arrival[0]["at"] if arrival else None,
        seen=contact[0]["at"] if contact else None,
        interrupted=len(audit.events(v, "reading-broken")),
        hoursCompleted=len(readings),
        seconds=cost(v),
        at=v["at"],
        stop=v["stop"],
        nodes=len(v["halted"]),
        received=v["passed"],
        complete=full(v),
        dead=sum(t["dead"] for t in v["final"]),
        down=sum(not t["dead"] and not t["hp"] for t in v["final"]),
    )


def study(get, previous):
    hands = defaultdict(list)
    main = {}
    probe = {}
    visible = {}
    archive = {}
    details = []
    compare = []
    conditions = []

    def add(label, rows, scope):
        for t, values in parts(rows):
            conditions.append(
                dict(scope=scope, condition=label, part=t, **describe(values))
            )

    def contrast(l, r, a, b):
        for (tag, left), (s, right) in zip(parts(a), parts(b), strict=True):
            require(tag == s, "different block")
            compare.append(
                dict(first=l, second=r, part=tag, n=len(left), **pair(left, right))
            )

    for k in ("doors", "count", "rally"):
        for spec in court_watch.plans(k):
            t = get("garrison", spec)
            deployment = key(t)
            if k == "doors":
                visible[deployment] = t
            else:
                same(
                    t,
                    visible[deployment],
                    ("earlier", "preCourt", "scuffle"),
                    "unpaired muster",
                )
            parent = previous[deployment]
            require(
                parent["earlier"]["arrivals"] == t["earlier"]["arrivals"]
                and t["line"] == parent["line"],
                "altered white crossing",
            )
            hands[k, spec["tactic"]].append(t)
    for tactic in ("chase", "defend-chase"):
        for k in ("count", "rally", "doors"):
            add(k + "." + tactic, hands[k, tactic], "muster")
        for l, r in (("count", "rally"), ("rally", "doors")):
            contrast(
                l + "." + tactic, r + "." + tactic, hands[l, tactic], hands[r, tactic]
            )
    for label in ("assured", "clear"):
        for spec in court_inquiry.approaches(label):
            v = get("inquiry", spec)
            original = visible[key(v)]
            same(
                v,
                original,
                ("line", "scuffle", "responses", "salvos"),
                "earlier fight changed",
            )
            if label == "assured":
                same(v, original, ("decision", "terms"), "earlier speaker")
            identity = (label, key(v))
            main[identity] = v
            if not audit.events(v, "reading-start"):
                require(
                    v["at"] < min(t for t, g in v["scuffle"]) + 1800, "unbound shift"
                )
            for s in court_patrol.trials(v):
                w = get("watch", s)
                same(
                    v,
                    w,
                    ("decision", "terms", "line", "scuffle", "responses"),
                    "schedule leaked",
                )
                require(disclosure(v) == disclosure(w), "shelf known in advance")
                if s["dispatch"] == "post" and s["source"] == "d9":
                    same(
                        v,
                        w,
                        (
                            "phases",
                            "rolls",
                            "final",
                            "actors",
                            "at",
                            "passed",
                            "halted",
                            "proof",
                            "care",
                            "spells",
                        ),
                        "free gains during quiet relief",
                    )
                probe[identity, s["source"], s["dispatch"]] = w
                details.append(traces("watch", w))
            for s in court_company.probes(v):
                w = get("company", s)
                same(
                    v,
                    w,
                    ("line", "responses", "decision", "terms"),
                    "changed before return",
                )
                archive[identity, s["company"]] = w
                details.append(traces("company", w))
                if s["company"] in ("early", "resume"):
                    p = probe[identity, "d9", "court"]
                    same(
                        p,
                        w,
                        ("halted", "passed", "final"),
                        "timing effect requires review",
                    )
            for s in court_pause.probes(v):
                w = get("pause", s)
                same(
                    v,
                    w,
                    ("line", "responses", "decision", "terms"),
                    "rest before arrival",
                )
                hands[s["pause"]].append(w)
                details.append(traces("pause", w))
                relief = get("alternate", s)
                same(
                    relief,
                    w,
                    (
                        "hours",
                        "line",
                        "decision",
                        "terms",
                        "recovery",
                        "start",
                        "patrol",
                        "responses",
                    ),
                    "retroactive rescue",
                )
                audit.substitute(relief)
                hands[s["pause"] + "-relief"].append(relief)
                details.append(traces("alternate", relief))

    def fetch(label, tactic, source="d9", policy="post", option=None):
        result = []
        for ix, old in main.items():
            if ix[0] != label or ix[1][2] != tactic:
                continue
            row = probe.get((ix, source, policy), old)
            if option:
                row = archive.get((ix, option), row)
            result.append(row)
        require(len(result) == 128, "lost a court")
        return result

    totals = []
    routes = []
    for label in ("assured", "clear"):
        for tactic in ("chase", "defend-chase"):
            base = fetch(label, tactic)
            for source in court_inquiry.SOURCES:
                for response in ("post", "entrance", "court"):
                    test = fetch(label, tactic, source, response)
                    for block, values in parts(test):
                        totals.append(
                            dict(
                                policy=label,
                                tactic=tactic,
                                source=source,
                                dispatch=response,
                                part=block,
                                **describe(values),
                            )
                        )
                    routes.append(
                        dict(
                            policy=label,
                            tactic=tactic,
                            source=source,
                            dispatch=response,
                            **pair(base, test),
                        )
                    )
            engaged = fetch(label, tactic, "d9", "court")
            if tactic == "defend-chase":
                for version in ("early", "resume", "pair"):
                    tests = fetch(label, tactic, "d9", "court", version)
                    add(version + "." + label, tests, "search")
                    contrast("court." + label, version + "." + label, engaged, tests)
            if label == "assured":
                team = fetch(label, tactic, option="return")
                add("return." + tactic, team, "regroup")
                contrast("post." + tactic, "return." + tactic, base, team)
    for tag in court_token.ARMS:
        for spec in court_token.plans(tag):
            w = get("token", spec)
            hands[tag].append(w)
            details.append(traces("token", w))
        add(tag, hands[tag], "pendant")
    for tag in court_pause.OPTIONS:
        add(tag, hands[tag], "one-hour")
        add(tag + "-relief", hands[tag + "-relief"], "one-hour")
        contrast(tag, tag + "-relief", hands[tag], hands[tag + "-relief"])
    for a, b in (
        ("leave", "carry"),
        ("carry", "use"),
        ("use", "both"),
        ("delay", "waiting"),
        ("waiting", "light"),
    ):
        contrast(a, b, hands[a], hands[b])
    museum = defaultdict(list)
    memory = {}
    for folder, cases in (
        ("museum", exhibit_duty.plans()),
        ("delay/museum", exhibit_delay.plans()),
    ):
        for s in cases:
            v = get(folder, s)
            before = [e for e in v["timeline"] if e[0] < 7200]
            id = s["subject"], s["team"], s["seed"]
            require(
                memory.setdefault(id, before) == before, "future watch changed survey"
            )
            museum[s["opening"], s["decision"]].append(v)
    guard = []
    for (start, style), rows in sorted(museum.items()):
        for name in ("all", *exhibit_duty.PEOPLE):
            t = [r for r in rows if name == "all" or r["q"]["subject"] == name]
            require(len(t) == (64 if name == "all" else 16), "wrong museum size")
            guard.append(
                dict(
                    start=start,
                    plan=style,
                    subject=name,
                    n=len(t),
                    cues=sum(
                        any(k[2] == "listen" and k[3] for k in x["duty"]) for x in t
                    ),
                    delayedSeconds=sum(x["route"]["departure"] - 7200 for x in t),
                    delivered=sum(x["receipt"] for x in t),
                    unresolved=sum(not x["final"] for x in t),
                    returnedEmpty=sum(x["final"] and not x["receipt"] for x in t),
                )
            )
    return totals, conditions, compare, routes, details, guard
