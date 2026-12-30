"""Summarize matched rolls and first opportunities, never average conditional leaves as independent starts."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import branch_tables, town_tables
from . import slot_report as previous
from . import slot_trials as trials
from . import turn_delay as delay
from . import turn_ledger as log
from . import turn_road_review as day
from .chain_catalog import require
from .margin_review import LABELS, classify

PANELS = ("A", "B", "all")
GRIDS = ("square", "alternating")
COSTS = (
    "safe",
    "dead",
    "unknown",
    "charges",
    "falls",
    *log.STEPS,
    "late",
    "timelyWord",
    "stood",
    "attacks",
    "ties",
)
DELIVER = (
    "openHostage",
    "guideDead",
    "denFirst",
    "denCleric",
    "denHP",
    "cargo",
    "hostage",
    "othersSafe",
    "clericSafe",
    "subjectSafe",
    "arrived",
    "otherLead",
    "exposed",
    "inTime",
    "canAttack",
    "emergency",
    "canHelp",
    "multiple",
    "retarget",
    "words",
)
PAIR = (
    "timely",
    "paired",
    "saved",
    "eventual",
    "natural",
    "again",
    "noTurn",
    "diedAtTurn",
    "tied",
    *log.RECORDED,
    "unspent",
)
TERMS = {
    "1A": (
        "hostage",
        "openHostage",
        "guideDead",
        "denFirst",
        "denCleric",
        "denHP",
        "safe",
        "dead",
        "unknown",
        "arrived",
        "words",
    ),
    "1B": (
        "gift",
        "score",
        "unresolvedGift",
        "delivery",
        "cleared",
        "safe",
        "dead",
        "unknown",
        "selfSafe",
        "othersSafe",
        "charges",
    ),
    "2A": (
        "kept",
        "gap",
        "escaped",
        "arrived",
        "message",
        "residentAlive",
        "safe",
        "dead",
        "unknown",
        "selfSafe",
        "othersSafe",
        "charges",
    ),
}
CAVE = ("regular0", "regular1", "translation0", "translation1", "reference0")
TOWN = ("party", "ref")


def dose(face):
    return F(1, 4) if int(face) else F(1)


def counts(c, keys):
    return {i: c[i] for i in keys}


def accumulate(c, k, w, values, fields):
    c[k] += w
    for field in fields:
        c[field] += w * F(values[field])


def reduce_group(records):
    groups = defaultdict(dict)
    for x in records:
        key = x["grid"], int(x["seed"]), x["arm"]
        f = int(x["face"])
        require(f not in groups[key] and x["arm"] in day.ROUTES, "duplicate result")
        groups[key][f] = x
    parent = {
        (x["grid"], int(x["seed"]), x["arm"]) for x in previous.rows("1A-records")
    }
    enrolled = {(g, s) for g, s, arm in parent if arm == "two"}
    require(
        {k[:2] for k in groups} == enrolled and len(enrolled) == 540, "different starts"
    )
    for group in groups.values():
        branch_tables.domains(group)
    for grid, seed in sorted(enrolled):
        for arm in day.ROUTES:
            here = (grid, seed, arm)
            base = day.BASE.get(arm)
            if base:
                origin = groups[grid, seed, base]
                if arm in delay.ARMS:
                    need = any(int(t[arm + "Case"]) for t in origin.values())
                elif arm in day.tactic.ARMS:
                    need = any(int(t["leadRisk"]) for t in origin.values())
                elif arm in ("front", "ordered", "intervene"):
                    need = here in parent  # pinned parent interventions
                else:
                    need = True
                require((here in groups) == need, "wrong activation")
                if not need:
                    groups[here] = origin
            require(groups.get(here), "missing treatment")
    require(len(groups) == len(enrolled) * len(day.ROUTES), "wrong arms")
    return groups


def validate_counts(t):
    require(
        F(t["safe"]) + F(t["dead"]) + F(t["unknown"]) == 4
        and sum(int(t[k]) for k in log.STEPS) == int(t["falls"])
        and int(t["late"]) <= int(t["miss"]),
        "unclassified state",
    )


def road(records, events):
    groups = reduce_group(records)
    stats = defaultdict(Counter)
    for x in records:
        validate_counts(x)
        require(
            not int(x["hostage"]) or not (int(x["openHostage"]) or int(x["guideDead"])),
            "contradictory delivery",
        )
        require(int(x["cargo"]) == 1, "unearned receipt")
    for event in events:
        k = (
            event["receipt"],
            (event["cause"] if event["room"] == "h4" else event["room"]),
        )
        s = stats[k]
        s["n"] += 1
        s[event["status"]] += 1
        s["tardy"] += int(event["late"])
        s["tie"] += int(event["tie"])
        s["byKit"] += int(event["status"] == "miss" and int(event["stableAtTurn"]))
        s["struck"] += int(event["status"] == "before" and event["used"] == "attack")
        s["paid"] += int(event["status"] == "before" and event["used"] != "none")
    meta = []
    pairing = []
    detail = []
    tag = {s: p for p in ("A", "B") for s in town_tables.seeds[p]}
    keys = tuple(k for k in COSTS if k != "charges") + DELIVER
    for grid, arm in product(GRIDS, day.ROUTES):
        ms = defaultdict(Counter)
        individual = defaultdict(Counter)
        chosen = {key[1] for key in groups if key[0] == grid}
        for seed in sorted(chosen):
            row = groups[grid, seed, arm]
            local = Counter()
            for f, x in row.items():
                w = dose(f)
                accumulate(local, "n", w, x, keys)
                for part in (tag[seed], "all"):
                    for area in day.PLACES:
                        src = stats[x["receipt"], area]
                        for name, value in src.items():
                            individual[part, area][name] += w * value
            require(local["n"] == 1, "duplicate branch")
            for part in (tag[seed], "all"):
                ms[part].update(local)
            pairing.append(
                dict(
                    grid=grid, arm=arm, part=tag[seed], seed=seed, **counts(local, keys)
                )
            )
        for part in PANELS:
            base = {"grid": grid, "arm": arm, "part": part}
            v = ms[part]
            require(
                v["safe"] + v["dead"] + v["unknown"] == 4 * v["n"]
                and sum(individual[part, area]["n"] for area in day.PLACES)
                == v["falls"],
                "wrong aggregate",
            )
            meta.append(base | counts(v, ("n", *keys)))
            for area in day.PLACES:
                c = individual[part, area]
                require(c["n"] == sum(c[k] for k in log.STEPS), "overlap")
                detail.append(
                    base
                    | {"area": area}
                    | counts(
                        c, ("n", *log.STEPS, "tardy", "tie", "struck", "paid", "byKit")
                    )
                )
    return meta, detail, pairing


def branch(row, day):
    if day == "1A":
        return row["grid"] + "/" + row["arm"]
    return row["site"] + "/" + row["config"]


def reductions(day, tracks, matches):
    items = {v["receipt"]: v for v in tracks}
    require(len(items) == len(tracks), "receipt shared across distinct observations")
    used = set()
    groups = defaultdict(Counter)
    details = []
    fields = TERMS[day]
    for z in matches:
        s = branch(z, day)
        seed = int(z["seed"])
        k = s, seed, int(z.get("face", 0))
        require(k not in used, "repeated contact")
        used.add(k)
        old, new = items[z["regularKey"]], items[z["laterKey"]]
        part = (
            ("A" if seed in town_tables.seeds["A"] else "B")
            if day == "1A"
            else z["part"]
        )
        w = dose(k[2])
        require(
            int(old["seed"]) == int(new["seed"]) == seed
            and int(z["saved"])
            == int(
                z["regular"] == "before"
                and z["deferred"] == "miss"
                and int(z["paired"])
            ),
            "invalid lost turn",
        )
        require(
            not int(z["eventual"])
            or int(z["saved"])
            and int(z["lateCast"]) >= int(z["knocked"]),
            "unexpected late recovery",
        )
        for subset in ("all", "eventual" if int(z["eventual"]) else "others"):
            for panel in ("all", part):
                d = groups[s, panel, subset]
                accumulate(d, "n", w, z, PAIR)
                for name in fields:
                    d["now_" + name] += w * F(old[name])
                    d["wait_" + name] += w * F(new[name])
                    d["delta_" + name] += w * (F(old[name]) - F(new[name]))
                label = fields[0]
                d["gain"] += w * (F(old[label]) > F(new[label]))
                d["loss"] += w * (F(old[label]) < F(new[label]))
        details.append(
            dict(
                day=day,
                site=s,
                seed=seed,
                part=part,
                weight=w,
                actor=z["patient"],
                action=z["action"],
                regular=z["regular"],
                alternative=z["deferred"],
                retained=z["saved"],
                redirect=z["redirect"],
                face=z.get("face", ""),
                later=z["eventual"],
                sameSecond=z["tied"],
                first=z["knocked"],
                paid=z["cast"],
                seat=z["turn"],
                delayed=z["lateCast"],
                initiative=z["castOrder"],
                next=z["turnOrder"],
                **{k: F(old[k]) - F(new[k]) for k in fields},
            )
        )
    out = []
    for (site, part, subset), d in sorted(groups.items()):
        require(0 <= d["eventual"] <= d["saved"] <= d["timely"] <= d["n"], "saved turn")
        require(
            sum(d[k] for k in (*log.RECORDED, "unspent")) == d["saved"],
            "overlapping action labels",
        )
        out.append(
            dict(
                day=day,
                site=site,
                part=part,
                subset=subset,
                **counts(
                    d,
                    (
                        "n",
                        *PAIR,
                        "gain",
                        "loss",
                        *(
                            v + "_" + k
                            for k in fields
                            for v in ("now", "wait", "delta")
                        ),
                    ),
                ),
            )
        )
    return out, details


def cross(day, records):
    table = defaultdict(dict)
    choices = defaultdict(Counter)
    arms = CAVE if day == "1B" else TOWN
    for x in records:
        validate_counts(x)
        key = x["site"], x["part"], int(x["seed"]), x["config"]
        box = table[key]
        mode = x["role"]
        require(
            x["config"] in arms and mode in ("now", "wait") and mode not in box,
            "bad enrolment",
        )
        box[mode] = x
    for q in trials.queries(day):
        case = (
            (q["geometry"] + "/" + q["policy"],)
            if day == "1B"
            else (q["mode"] + "/regular", q["mode"] + "/both")
        )
        for site in case:
            arm = (
                q["key"] + str(int(q["armor"]))
                if day == "1B"
                else ("ref" if q["control"] else "party")
            )
            group = table[site, q["block"], q["seed"], arm]
            require("now" in group, "missing opening")
            if day == "2A" and arm == "ref":
                require(
                    "wait" not in group, "ordinary priest substituted for spellcaster"
                )
            for panel in ("all", q["block"]):
                for label in ("now", "wait"):
                    physical = group.get(label, group["now"])
                    d = choices[site, panel, arm, label]
                    accumulate(
                        d, "n", 1, physical, tuple(dict.fromkeys(COSTS + TERMS[day]))
                    )
                    d["changed"] += int("wait" in group)
    require(len(table) == (2560 if day == "1B" else 384), "foreign day")
    metrics = []
    net = []
    targets = TERMS[day]
    for (site, part, arm, label), t in sorted(choices.items()):
        n = t["n"]
        require(
            n == (128 if day == "1B" else 48) // (1 if part == "all" else 2),
            "sample size",
        )
        metrics.append(dict(day=day, site=site, part=part, role=arm, action=label, **t))
        if arm == arms[-1] or label != "now":
            continue
        u = choices[site, part, arm, "wait"]
        a, b = [choices[site, part, arms[-1], key] for key in ("now", "wait")]
        line = {"day": day, "site": site, "part": part, "role": arm, "n": n}
        for key in targets:

            def value(x, name=key, total=n):
                return F(x[name], total)

            dx = value(t) - value(u)
            dy = value(a) - value(b)
            line[key + "Now"] = value(t) - value(a)
            line[key + "Wait"] = value(u) - value(b)
            line[key + "Team"] = dx
            line[key + "Sub"] = dy
            line[key + "Change"] = dx - dy
            line[key + "Direction"] = classify((dx, dx), (dy, dy))
        net.append(line)
    return metrics, net


def history(rows):
    out = previous.rows("history")
    for label, key in (("1B", "score"), ("2A", "arrived"), ("2A", "kept")):
        c = Counter(
            x[key + "Direction"]
            for x in rows
            if x["day"] == label and x["part"] != "all"
        )
        out.append(
            dict(
                scope=f"turn-{label}-{key}",
                n=sum(c.values()),
                **{k: c[k] for k in LABELS},
            )
        )
    return out


def outlook(records):
    # The first public opportunity is identical in all four strategies.
    # The paired control keeps its cantrip and all later choices.
    groups = defaultdict(Counter)
    origins = {
        (x["grid"], x["seed"], x["face"]): x for x in records if x["arm"] == "support"
    }
    seen = defaultdict(dict)
    costs = (
        "arrived",
        "denFirst",
        "denCleric",
        "denHP",
        "hostage",
        "openHostage",
        "guideDead",
        "dead",
        "safe",
        "unknown",
    )
    tag = {s: p for p in ("A", "B") for s in town_tables.seeds[p]}
    for x in records:
        if x["arm"] not in day.tactic.ARMS or not int(x["exposed"]):
            continue
        identity = x["grid"], x["seed"], x["face"]
        w = dose(x["face"])
        fields = tuple(
            x[k]
            for k in ("canHelp", "inTime", "canAttack", "baselineBite", "exposureKey")
        )
        seen[identity][x["arm"]] = fields
        mode = (
            "before"
            if int(x["inTime"])
            else "after"
            if int(x["canHelp"])
            else "unavailable"
        )
        other = int(x["canAttack"])
        for part in ("all", tag[int(x["seed"])]):
            for ready in ("all", str(other)):
                v = groups[x["grid"], part, mode, ready, x["arm"]]
                v["n"] += w
                v["cast"] += w * int(x["firstCast"])
                v["exception"] += w * int(x["emergency"])
                for name, src, bite in (
                    ("keep", origins[identity], "baselineBite"),
                    ("test", x, "actualBite"),
                ):
                    v[name + "_" + x[bite]] += w
                    for col in costs:
                        v[name + "_" + col] += w * int(src[col])
    require(
        set(seen) == {k for k, v in origins.items() if int(v["leadRisk"])}
        and all(
            set(t) == set(day.tactic.ARMS) and len(set(t.values())) == 1
            for t in seen.values()
        ),
        "unequal first threats",
    )
    items = []
    labels = (*log.STEPS, "standing")
    for (g, p, m, z, k), v in sorted(groups.items()):
        require(
            all(
                sum(v[s + "_" + field] for field in labels) == v["n"]
                for s in ("keep", "test")
            ),
            "missing next bite",
        )
        items.append(
            dict(
                grid=g,
                part=p,
                forecast=m,
                ready=z,
                rule=k,
                **counts(
                    v,
                    (
                        "n",
                        "cast",
                        "exception",
                        *(
                            s + "_" + field
                            for s in ("keep", "test")
                            for field in (*labels, *costs)
                        ),
                    ),
                ),
            )
        )
    return items
