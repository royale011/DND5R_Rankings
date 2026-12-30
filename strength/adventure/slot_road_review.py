"""H2 and H4 actions on the matched 1A returns. Audit all siblings before sharing a branch."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import branch_tables, captive_report, town_tables
from . import scout_review as earlier
from . import scout_timing as resources
from . import slot_evidence as proof
from . import slot_intervene as severe
from . import slot_order as turn
from . import slot_road as engine
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest

audit = earlier.proof
book = earlier.book
ROUTES = ("last", *engine.ARMS, "intervene", "ordered")
PREFIX = {
    "two": "last",
    "protect": "two",
    "press": "two",
    "front": "two",
    "intervene": "two",
    "ordered": "two",
}
COUNTS = (
    "cargo",
    "hostage",
    "dead",
    "unknown",
    "safe",
    "othersDead",
    "arrived",
    "west",
    "westFirst",
    "denFirst",
    "bites",
    "harm",
    "bitten",
    "fallen",
    "westMissiles",
    "snakeMissiles",
    "shields",
    "fought",
    "emergency",
    "guard",
    "released",
    "priorBite",
    "castBeforeBite",
    "beforeGuard",
    "biteAfter",
    "windows",
    "waitAlly",
)


def key(x):
    q = x["q"]
    return q["grid"], q["seed"]


def encounter(x):
    return [
        t for w in x.get("westHistory", []) + [x.get("west")] if w for t in w["log"]
    ]


def choose(plan, t):
    if plan == "front":
        return (
            "front"
            if t["front"] and t["first"] <= 2 and t["cantrip"]
            else proof.reason("two", t)
        )
    return proof.reason(plan, t)


def decision(x, plan):
    used = False
    fees = Counter(tuple(t) for t in x["cost"])
    for t in x["allocation"]:
        cost = int(t["spell"] == "Magic Missile")
        opportunity = bool(
            not used
            and t["front"]
            and t["wounded"]
            and t["first"] <= 2
            and t["cantrip"]
        )
        if plan == "ordered":
            require((t["forecast"] is not None) == opportunity, "untimely order")
            opportunity = opportunity and turn.check(t)
        expected = (
            choose(plan, t)
            if plan not in ("intervene", "ordered")
            else ("front" if opportunity else proof.reason("two", t))
        )
        used = used or expected == "front"
        require(
            t["first"] == t["before"] == t["after"] + cost > 0
            and t["higher"] == 0
            and t["after"] >= 0
            and 0 < t["range"] <= 120
            and (not t["cantrip"] or t["range"] <= 60)
            and t["front"]
            == (
                t["section"] == "west"
                and t["target"] == "slope-snake"
                and t["adjacent"] > 0
            )
            and t["reason"] == expected
            and t["spell"] == proof.action(t["reason"]),
            "unsupported decision",
        )
        item = t["at"], "wizard", t["spell"], cost
        require(fees[item] > 0, "missing actual payment")
        fees[item] -= 1
        if t["section"] == "post":
            require(
                any(
                    e["type"] == "counter"
                    and e["id"] == "wizard"
                    and e["selected"] == t["target"]
                    and e["at"] == t["at"]
                    and e["weapon"] == t["spell"]
                    for e in audit.v.op(x)["log"]
                ),
                "changed shot",
            )
        else:
            require(
                any(
                    e["kind"] == "attack"
                    and e["id"] == "wizard"
                    and e["at"] == t["at"]
                    and e["target"] == t["target"]
                    and e["name"] == t["spell"]
                    and e["range"] == t["range"]
                    for e in encounter(x)
                ),
                "unearned shot",
            )


def record(x, arm, phase):
    facts = book.facts(x, phase, "fresh", arm, None, None)
    state = facts["life"]
    west = encounter(x)
    bear = [e for e in west if e["kind"] == "bite"]
    injury = [e for e in west if e["kind"] == "injury" and e["why"] == "snake"]
    require(len(injury) == sum(e["hit"] for e in bear), "unrecorded damage")
    for t, b in zip(injury, (z for z in bear if z["hit"]), strict=True):
        require(
            t["id"] == b["id"]
            and t["at"] == b["at"]
            and t["damage"] == b["cut"] + b["toxin"] // (2 if b["save"] >= 11 else 1)
            and t["after"] == max(0, t["hp"] - t["damage"]),
            "wrong poison",
        )
    charges = resources.measurements(x)
    marks = [
        a
        for a in x.get("allocation", [])
        if a["reason"] in ("rescue", "pressure", "front")
    ]
    fore = [t for t in marks if t["front"]]
    first = fore[0] if fore else None
    opportunities = {}
    for label, allowed in (
        ("front", lambda t: True),
        ("intervene", lambda t: t["wounded"]),
    ):
        a = next(
            (
                a
                for a in x.get("allocation", [])
                if a["front"] and allowed(a) and a["first"] <= 2 and a["cantrip"]
            ),
            None,
        )
        opportunities[label + "Seen"] = (
            digest(
                {
                    k: a[k]
                    for k in a
                    if k not in ("spell", "after", "reason", "forecast")
                }
            )
            if a
            else ""
        )
        opportunities[label + "Status"] = (
            ("down" if a["fallen"] else "hurt" if a["wounded"] else "strong")
            if a
            else ""
        )
        opportunities[label + "Bloodied"] = int(a["bloodied"]) if a else ""
        strike = next(
            (
                e
                for e in west
                if a
                and e["kind"] == "attack"
                and e["id"] == "wizard"
                and e["target"] == a["target"]
                and e["at"] == a["at"]
                and e["round"] == a["round"]
            ),
            None,
        )
        if a:
            require(strike and strike["name"] == a["spell"], "missing target")
        opportunities[label + "Kill"] = int(strike["left"] == 0) if strike else 0
        opportunities[label + "Spell"] = a["spell"] if a else ""
    for k in ("Seen", "Status", "Bloodied", "Kill", "Spell"):
        opportunities["ordered" + k] = opportunities["intervene" + k]
    # Several initiative slots can have the same whole-second timestamp.
    # The registered west events retain their actual order within that second.
    cut = next(
        (
            i
            for i, e in enumerate(west)
            if first
            and e["kind"] == "attack"
            and e["id"] == "wizard"
            and e["round"] == first["round"]
            and e["at"] == first["at"]
            and e["target"] == first["target"]
        ),
        None,
    )
    require((cut is not None) == bool(first), "unmatched turn")
    bitten = bool(first and any(e["kind"] == "bite" for e in west[:cut]))
    return dict(
        grid=x["q"]["grid"],
        seed=x["q"]["seed"],
        arm=arm,
        face=facts["face"],
        forced=facts["forced"],
        life=state,
        cargo=facts["cargo"],
        hostage=facts["hostage"],
        safe=state.count("V"),
        unknown=state.count("?"),
        dead=state.count("D"),
        othersDead=state[1:].count("D"),
        arrived=int(any(l["to"] == "h6" for l in x["legs"])),
        west=facts["west"],
        westFirst=charges["westFirst"],
        denFirst=charges["denFirst"],
        bites=len(bear),
        harm=sum(a["damage"] for a in injury),
        bitten=int(bool(injury)),
        fallen=int(any(t["after"] == 0 and t["hp"] > 0 for t in injury)),
        westMissiles=charges["darts"],
        snakeMissiles=charges["snake"],
        shields=sum(
            t[2] == "Shield" and t[0] >= x["survey"]["shared"] for t in x["cost"]
        ),
        fought=int(
            any(t["kind"] == "attack" and t["target"] == "slope-snake" for t in west)
        ),
        emergency=len(marks),
        guard=len(fore),
        released=int(bool(fore)),
        priorBite=int(bitten),
        castBeforeBite=int(bool(first) and not bitten),
        windows=len([a for a in x.get("allocation", []) if a.get("forecast")]),
        waitAlly=sum(
            bool(a["forecast"]["ready"])
            for a in x.get("allocation", [])
            if a.get("forecast")
        ),
        beforeGuard=int(bool(first) and first["before"] == 2),
        biteAfter=int(
            bool(first) and any(e["kind"] == "bite" for e in west[cut + 1 :])
        ),
        canOrdered=int(any(severe.eligible(t) for t in x.get("allocation", []))),
        canIntervene=int(any(severe.eligible(t) for t in x.get("allocation", []))),
        canProtect=int(
            any(engine.changes(t, "protect") for t in x.get("allocation", []))
        ),
        canPress=int(any(engine.changes(t, "press") for t in x.get("allocation", []))),
        canFront=int(any(engine.changes(t, "front") for t in x.get("allocation", []))),
        receipt=facts["receipt"],
        **opportunities,
    )


def before_failure(t, y):
    a, b = t["allocation"], y["allocation"]
    for p, q in zip(a, b, strict=False):
        q = {k: v for k, v in q.items() if k != "forecast"}
        if p == q:
            continue
        require(
            {k: v for k, v in p.items() if k not in ("reason", "spell", "after")}
            == {k: v for k, v in q.items() if k not in ("reason", "spell", "after")},
            "different observation",
        )
        require(
            p["reason"] == "conserve"
            and (
                severe.eligible(p)
                if y["q"]["stockUse"] in ("intervene", "ordered")
                else engine.changes(p, y["q"]["stockUse"])
            ),
            "unregistered release",
        )
        break
    else:
        require(len(a) == len(b), "changed before spending")


def collect(old, work):
    previous = engine.previous.verified()
    originals = engine.read_prior(old)
    roots = {key(t): t for t in originals}
    probes = {audit.v.address(x): x for x in load(old / "starts", "full")}
    require(
        digest(load(old / "starts", "full"))
        == engine.road.census.proof.prior.public()["probes"]["full"],
        "different starts",
    )
    root = work / "road"
    codes = engine.road.old.edition(old / "whole" / "together", root, engine.patch)
    meta = {"geometry": {}, "blocks": {}}
    output = []
    base = []
    initial = {}
    for arm in ROUTES:
        folder = old / "carry/together" if arm == "last" else root / arm
        terms = (
            [x["q"] for x in originals]
            if arm == "last"
            else engine.inputs(originals, arm)
            if arm == "two"
            else engine.plan(base, originals, arm)
            if arm not in ("intervene", "ordered")
            else []
        )
        if arm == "intervene":
            folder = work / "intervene"
            terms = severe.enrolled(work, old)
            codes = engine.road.old.edition(
                old / "whole/together", folder, severe.patch
            )
        if arm == "ordered":
            folder = work / "ordered"
            terms = turn.inputs(work, old)
            codes = engine.road.old.edition(old / "whole/together", folder, turn.patch)
        groups = {}

        def take(
            phase,
            requests,
            *,
            arm=arm,
            folder=folder,
            groups=groups,
            codes=codes,
            initial=initial,
        ):
            if not requests:
                return
            stamp = arm + "/" + phase
            if arm == "last":
                area = folder
                code = previous["blocks"]["carry/together/" + phase][2]
            else:
                area = folder if arm in ("intervene", "ordered") else root
                code = codes[phase]
            xs = book.inspect(folder, area, stamp, code, requests, meta)
            if arm == "last":
                require(
                    meta["blocks"][stamp]
                    == previous["blocks"]["carry/together/" + phase],
                    "changed parent",
                )
            earlier.geometry(xs, meta, stamp, area, code)
            for x in xs:
                k = key(x)
                if phase == engine.TAG:
                    groups[k] = x
                else:
                    require(x["survey"] == groups[k]["survey"], "earlier action")
                    book.evidence.exact_join(groups[k], x)
                audit.verify(x, probes[audit.v.address(x)], "full")
                if arm != "last":
                    earlier.unchanged(roots[k], x)
                    require(
                        all(
                            roots[k]["contact"][f] == x["contact"][f]
                            for f in ("guards", "party", "at", "dc", "first")
                        ),
                        "changed approach",
                    )
                    decision(x, arm)
                    if arm == "two":
                        base.append(x)
                    elif phase == engine.TAG:
                        before_failure(initial[k], x)
                output.append(record(x, arm, phase))
            print("checked", stamp, len(xs), flush=True)

        take(engine.TAG, terms)
        for phase, requests in engine.road.faces(groups.values()).items():
            take(phase + "-main", requests)
        if arm == "two":
            initial = groups
    meta["primary"] = captive_report.primary(previous, meta["geometry"])
    return output, meta


def reduce(rows):
    data = defaultdict(dict)
    memo = {}
    for x in rows:
        k = x["grid"], int(x["seed"]), x["arm"]
        g = data[k]
        require(int(x["face"]) not in g and x["arm"] in ROUTES, "duplicate trial")
        g[int(x["face"])] = x
    reference = {
        (int(t["seed"]), t["grid"]): t
        for t in engine.previous.rows("leaves")
        if t["method"] == "carry" and not int(t["forced"])
    }
    expect = {(mode, s) for s, mode in reference}
    require(len(expect) == 540 and {t[:2] for t in data} == expect, "different sample")
    for mode, s in sorted(expect):
        origin = data[mode, s, "two"]
        for arm in ROUTES:
            trigger = arm in ("last", "two") or any(
                int(y["can" + arm.title()]) for y in origin.values()
            )
            require(
                ((mode, s, arm) in data) == trigger, "skipped or invented continuation"
            )
            g = data[mode, s, arm] if trigger else origin
            branch_tables.domains(g)
            if arm == "last":
                require(
                    next(t["receipt"] for t in g.values() if not int(t["forced"]))
                    == reference[s, mode]["receipt"],
                    "unverified source",
                )
            memo[mode, s, arm] = {
                k: F(sum(int(t[k]) for t in g.values()), len(g)) for k in COUNTS
            }
    result = []
    changes = []
    paired = []
    panels = town_tables.seeds
    for mode in ("square", "alternating"):
        for batch, ids in panels.items():
            seeds = [s for s in ids if (mode, s) in expect]
            for arm in ROUTES:
                total = Counter()
                different = Counter()
                for s in seeds:
                    x = memo[mode, s, arm]
                    total.update(x)
                    if arm == "last":
                        continue
                    y = memo[mode, s, PREFIX[arm]]
                    for k in COUNTS:
                        different[k] += x[k] - y[k]
                    different["saved"] += int(x["hostage"] > y["hostage"])
                    different["lost"] += int(x["hostage"] < y["hostage"])
                    if batch == "all":
                        paired.append(
                            dict(
                                grid=mode,
                                seed=s,
                                arm=arm,
                                **{k: x[k] - y[k] for k in COUNTS},
                            )
                        )
                n = len(seeds)
                base = {"grid": mode, "part": batch, "arm": arm, "n": n}
                require(
                    total["cargo"] == n
                    and total["safe"] + total["dead"] + total["unknown"] == 4 * n,
                    "unpaid freight or missing survivor",
                )
                result.append(base | dict(total))
                if arm != "last":
                    changes.append(base | {"previous": PREFIX[arm]} | dict(different))
    return result, changes, paired


def windows(rows):
    """Disjoint groups by the first chance on that approach, not the eventual result."""
    paths = {(t["grid"], int(t["seed"]), t["arm"], int(t["face"])): t for t in rows}
    stats = defaultdict(Counter)
    for (mode, s, arm, face), x in paths.items():
        if arm not in ("front", "intervene", "ordered"):
            continue
        if arm == "ordered" and not int(x["released"]):
            continue
        before = paths[mode, s, "two", face]
        require(x[arm + "Seen"] == before[arm + "Seen"], "not the same injury")
        if not x[arm + "Seen"]:
            continue
        require(
            before[arm + "Spell"] == "Ray of Frost"
            and x[arm + "Spell"] == "Magic Missile",
            "not a release",
        )
        group = x[arm + "Status"]
        require(arm != "intervene" or group == "hurt", "not preventive")
        wt = F(1, 4) if face else F(1)
        for key in ("all", str(x[arm + "Bloodied"])):
            dest = stats[mode, arm, group, key]
            dest["weight"] += wt
            for label, a in (("ray", before), ("missile", x)):
                dest[label + "Kill"] += wt * int(a[arm + "Kill"])
                for k in (
                    "bites",
                    "harm",
                    "fallen",
                    "hostage",
                    "safe",
                    "dead",
                    "unknown",
                    "denFirst",
                ):
                    dest[label + "_" + k] += wt * int(a[k])
            for k in ("fallen", "hostage", "dead"):
                diff = int(x[k]) - int(before[k])
                dest[k + "Up"] += wt * (diff > 0)
                dest[k + "Down"] += wt * (diff < 0)
    return [
        dict(grid=m, arm=a, player=p, enemy=b, **v)
        for (m, a, p, b), v in sorted(stats.items())
    ]
