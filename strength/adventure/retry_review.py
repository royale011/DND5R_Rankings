"""Validate each local trial against its actual price, clock and authoritative receipt."""

import json
from collections import Counter, defaultdict

from . import retry_caution as caution
from . import retry_cost as cost
from . import retry_local as local
from . import retry_proof as proof
from .field_profiles import require
from .live_pilot import HERE, sha
from .receipt_report import csv
from .validation import digest, encode

BLOCKS = {
    "1C": ("museum",),
    "1E": local.STYLE,
    "4B": ("treaty",),
    "4D": ("mass-cleric", "mass-ref", "care-cleric", "care-ref"),
    "qualified": ("trained", "aligned"),
    "cost": ("4E", "2E"),
}
SECTIONS = {
    k + ".jsonl": ("cost/" if d == "cost" else "local/" + d + "/") + k + ".jsonl"
    for d, ks in BLOCKS.items()
    for k in ks
}
SECTIONS.update(
    {
        d + "-seal.json": ("cost/" if d == "cost" else "local/" + d + "/") + "seal.json"
        for d in BLOCKS
    }
)
SECTIONS.update(
    {
        "bar.jsonl": "completion/bar.jsonl",
        "immediate.jsonl": "completion/immediate.jsonl",
        "proof-seal.json": "completion/seal.json",
    }
)


for group in ("leave", "third", "hurt"):
    SECTIONS.update(
        {
            group + "-" + name + ".jsonl": group + "/" + name + ".jsonl"
            for name in BLOCKS["4D"]
        }
    )
    SECTIONS[group + "-seal.json"] = group + "/seal.json"


SECTIONS.update(
    {"injured-" + x: "caution/" + x for x in ("seal.json", "4E.jsonl", "2E.jsonl")}
)


def registry():
    import subprocess

    script = "import {bindings} from './retry_days.mjs';console.log(JSON.stringify(bindings))"
    pairs = json.loads(
        subprocess.check_output(
            ["node", "--v8-pool-size=1", "--input-type=module", "-e", script], cwd=HERE
        )
    )
    require(len({x["key"] for x in pairs}) == 23, "missing day or 4E level")
    return pairs


def workshop(x, group="leave"):
    for style, r in x["result"].items():
        q = x["q"]
        require(
            q["day"] == "4D"
            and r["roster"][1] == ("Ref" if q["control"] else "Cleric")
            and r["at"] <= 60
            and r["withdrawal"]["deadline"] == 30,
            "wrong workshop roster or clock",
        )
        selected = [u for u in r["orders"] if u[3] == "dispel-pillar"]
        decisions = [v for v in r["decisions"] if v[4] in ("first", "retry")]
        paid = {v[0]: v for v in r["paid"] if v[4] == "Dispel Magic"}
        counter = {
            v[0] for v in r["reactions"] if v[1:3] == ["Dispel Magic", "countered"]
        }
        require(
            not counter & paid.keys()
            and counter | paid.keys() == {u[2] for u in selected},
            "unknown or duplicated spell",
        )
        if style == "wounded":
            tried = set()
            for rnd, who, room, target, choice, rank, move, hp, maxhp in r["decisions"]:
                require(
                    room == "13"
                    and 0 < hp <= maxhp
                    and choice
                    == (
                        "first"
                        if who not in tried
                        else "reassess"
                        if 2 * hp <= maxhp
                        else "retry"
                    )
                    and (choice != "reassess" or move == "exit"),
                    "used other actors or future harm",
                )
                tried.add(who)
        used = set()
        by = Counter()
        for act, order in zip(selected, decisions, strict=True):
            rnd, who, token, _, target, rank = act
            require(
                (rnd, who) not in used
                and 0 <= rnd <= 3
                and order[:6]
                == [rnd, who, "13", target, "retry" if by[who] else "first", rank]
                and who != "rogue"
                and (who != "cleric" or (not q["control"] and q["layout"] == "near"))
                and (r["clock"] is None or rnd * 6 <= r["clock"]),
                "unseen pillar, late attempt or extra action",
            )
            used.add((rnd, who))
            by[who] += 1
            require(
                by[who] <= {"usual": 4, "third": 3, "short": 2, "wounded": 4}[style],
                "over short budget",
            )
            if token in paid:
                require(paid[token][1:4] == [who, rnd * 6, rank], "wrong spell slot")
        a = r["withdrawal"]["arrivals"]
        require(
            len(a) == len({u["id"] for u in a})
            and all(z["at"] < 30 for z in a)
            and r["withdrawal"]["all"] == (len(a) == 4)
            and r["goal"]["disabled"] == (r["clock"] is not None and r["clock"] < 30)
            and all(
                y[1] == "rogue" and y[0] < 3
                for y in r["orders"]
                if y[3] == "dagger-body"
            ),
            "foreign withdrawal or distant information",
        )
    require(
        x["result"].keys()
        == (
            {"third"}
            if group == "third"
            else {"wounded"}
            if group == "hurt"
            else set(local.STYLE)
        ),
        "incomplete pair",
    )


def museum(label, x):
    pre = defaultdict(list)
    timing = {}
    count = Counter()
    for z in x["evidence"]:
        who, t, op = z["who"], z["at"], z["action"]
        name = "vent" if op == "climb-vent" else op
        seq = pre[who, op]
        require(
            z["start"] + {"investigate": 300, "unlatch": 60, "climb-vent": 6}[op] == t
            and z["sequence"] == len(seq) + 1
            and z["choice"] == ("retry" if seq else "first")
            and (x["mode"] != "short" or len(seq) < 2),
            "undeclared time",
        )
        if seq:
            require(
                seq[-1]["signal"] == "failure"
                and seq[-1]["at"] == z["start"]
                and (op != "investigate" or x["search"] == "informed"),
                "unknown or late retry",
            )
        seq.append(z)
        timing[who, t, name] = z["signal"]
    require(len(timing) == len(x["checks"]), "unmatched action")
    for t, who, op, dc, d, mod, ok in x["checks"]:
        count[who, op] += 1
        need, bonus = {
            "investigate": (12, 6),
            "unlatch": (14, 3 if label == "museum" else 5),
            "vent": (10, -1),
        }[op]
        require(
            (need, bonus) == (dc, mod)
            and 1 <= d <= 20
            and ok == (d + mod >= dc)
            and (timing[who, t, op] == "success") == ok,
            "unearned skill or result",
        )
        if label == "aligned":
            for j in range(32):
                raw = encode(["1C/check", x["seed"], who, op, count[who, op], j])
                n = int(sha(raw)[:8], 16)
                if n < 2**32 - 2**32 % 20:
                    break
            require(n % 20 + 1 == d, "wrong paired check")
    hand = [s for s in x["steps"] if s[2] == "receipt" and s[5] == "completion"]
    require(
        bool(hand) == x["received"] == (x["held"] == "recipient")
        and all(v[0] - v[3] == 12 and v[0] < 14400 for v in hand)
        and (
            not x["finder"]
            or len([s for s in x["steps"] if s[2] == "report" and s[5] == "completion"])
            == 3
        ),
        "no relay or custody proof",
    )


def door(r):
    records = defaultdict(list)
    for t, who, action, face, modifier, passed in r["attempts"]:
        if action != "force-door":
            continue
        seq = records[who]
        require(
            modifier == -1
            and not passed
            and (face is None if r["style"] == "certain" else 1 <= face <= 20)
            and (not seq or seq[-1] + 6 <= t),
            "impossible door or missing action",
        )
        if seq:
            require(
                any(
                    x[:3] == [t, who, "retry"] and x[4] == "force-door" and x[5]
                    for x in r["choices"]
                ),
                "no personal decision",
            )
        seq.append(t)
    require(
        r["at"] <= 510
        and (not r["out"] or len(set(r["entered"])) == 4)
        and (r["style"] != "certain" or all(len(x) == 1 for x in records.values())),
        "door reset or false exit",
    )


def gate(r):
    rows = [(p["gate"], *x) for p in r["phases"] for x in p["rows"]]
    prior = {}
    for (gate, t, hp, end, status), check, paid in zip(
        rows, r["checks"], r["paid"], strict=True
    ):
        g, at, ds, floor, mod, total, adv = check
        require(
            (gate, t) == (g, at)
            and paid[0:2] == [t, "wizard"]
            and paid[3] == "main"
            and (
                not prior.get(gate)
                or prior[gate][0] + 6 <= t
                and prior[gate][1] == "failure"
            )
            and len(ds) == 1 + int(adv)
            and all(1 <= v <= 20 for v in ds)
            and total == max(floor, *ds) + mod
            and (status == "success") == (total >= 15),
            "unpaid gate attempt",
        )
        if status == "failure":
            require(0 < hp - end <= 12, "unpriced failed disruption")
        prior[gate] = (t, status)
    require(
        sorted(g for g, (_, s) in prior.items() if s == "success")
        == sorted(r["activated"])
        and (not r["reusable"] or r["accepted"]),
        "disabled without proof",
    )


def rod(r):
    earlier = []
    spends = 0
    damage = iter(r["howls"])
    for action, trial, check in zip(
        r["actions"], r["attempts"], r["checks"], strict=True
    ):
        t, hp, after, flag = trial
        at, dc, ds, natural, mod, floor, penalty, base, extra, total, spent, passed = (
            check
        )
        require(
            at == t + 6
            and action[:2] == [at, "Fighter"]
            and action[3] == "main"
            and dc == (10 if r["tower"] else 25)
            and all(1 <= v <= 20 for v in ds)
            and natural == max(ds)
            and base == max(natural, floor) + mod - penalty
            and ((extra == 0 and base >= dc) or (base < dc and 1 <= extra <= 10))
            and total == base + extra
            and passed == (total >= dc) == (flag == "success")
            and spent == int(extra > 0 and passed)
            and (not earlier or earlier[-1] == [t, hp, "failure"]),
            "invalid tactical mind or retry",
        )
        earlier.append([at, after, flag])
        spends += spent
        if not passed:
            instant, d, save, harm = next(damage)
            require(
                instant == at
                and 1 <= d <= 20
                and d + 5 == save
                and (2 <= harm <= 24 if save < 20 else not harm)
                and max(0, hp - harm) == after,
                "unsettled Howl",
            )
    require(
        next(damage, None) is None
        and spends <= 1
        and bool(r["impact"]) == r["tower"]
        and bool(r["sealed"])
        == (r["holder"] == "Fighter")
        == bool(earlier and earlier[-1][-1] == "success")
        and len(earlier) <= {"short": 2, "previous": 3}.get(r["mode"], len(earlier)),
        "unproved removal",
    )


def check_cases(label, rows):
    for r in rows:
        require(not r["rankEligible"], "unpublished diagnostic only")
        if label in ("museum", "trained", "aligned"):
            museum(label, r)
        elif label in local.STYLE or label == "bar":
            door(r)
        elif label == "treaty":
            for t, _, _, by, pre, post in r["denied"]:
                require(
                    t < by < t + 86400 and pre == "cooldown" and post == "out-of-time",
                    "reused persuasion",
                )
        elif label == "2E":
            gate(r)
        elif label == "4E":
            rod(r)
        else:
            workshop(r)


def results(data):
    sizes = {}
    rows = {}
    for day, labels in BLOCKS.items():
        seals = json.loads(data[day + "-seal.json"])
        require([x[0] for x in seals] == list(labels), "wrong arms")
        for label, engine, inputs, out in seals:
            if day == "cost":
                qs = cost.plan(label)
            elif day == "qualified":
                qs = [
                    x
                    for x in local.plan("1C")["museum"]
                    if label == "aligned" or x["path"] == "latch"
                ]
            else:
                qs = local.plan(day)[label]
            items = list(map(json.loads, data[label + ".jsonl"].splitlines()))
            require(
                len(engine) == 64 and digest(qs) == inputs and digest(items) == out,
                "wrong field manifest",
            )
            for q, v in zip(qs, items, strict=True):
                if day == "4D":
                    require(v["q"] == q, "mismatched pair")
                else:
                    require(all(v[n] == x for n, x in q.items()), "different start")
            check_cases(label, items)
            rows[label] = items
            sizes[label] = len(items) * (2 if day == "4D" else 1)
    meta = json.loads(data["proof-seal.json"])
    bars = list(map(json.loads, data["bar.jsonl"].splitlines()))
    triggered = [
        {"seed": r["seed"], "style": "certain"}
        for r in rows["usual"]
        if any(x[2] == "force-door" for x in r["attempts"])
    ]
    require(
        digest(triggered) == meta["bar"]["jobs"]
        and meta["bar"]["result"] == digest(bars)
        and [b["seed"] for b in bars] == [b["seed"] for b in triggered],
        "wrong impossible cases",
    )
    check_cases("bar", bars)
    probes = list(map(json.loads, data["immediate.jsonl"].splitlines()))
    keys = list(proof.selected({k: rows[k] for k in BLOCKS["4D"]}))
    require(
        meta["exit"]["jobs"] == digest(keys)
        and meta["exit"]["result"] == digest(probes),
        "different proof set",
    )
    counterparts = {}
    extras = set()
    for (_, q, mode, actual), x in zip(keys, probes, strict=True):
        counterparts[digest(q), mode] = x["witness"]["observation"]["tape"]
        if proof.verify_branch(q, mode, actual, x):
            extras.add((digest(q), mode))
    sizes.update(bar=len(bars), immediatePairs=len(probes))
    cases = []
    for arm in BLOCKS["4D"]:
        for row in rows[arm]:
            q = row["q"]
            for mode, v in row["result"].items():
                a = int(v["withdrawal"]["all"])
                p = int((digest(q), mode) in extras)
                s = int(v["goal"]["disabled"])
                b = int(not v["goal"]["mageFree"])
                require(a + p <= 1, "double-counted retreat")
                cases.append(
                    {
                        **q,
                        "policy": mode,
                        "casts": len(
                            [x for x in v["orders"] if x[3] == "dispel-pillar"]
                        ),
                        "slots": sum(x[4] == "Dispel Magic" for x in v["paid"]),
                        "disabled": s,
                        "moved": a,
                        "proof": p,
                        "mage": b,
                        "observed": 42.5 * (a + s) + 15 * b,
                        "verified": 42.5 * (a + s + p) + 15 * b,
                        "dead": sum(bool(x[2]) for x in v["end"]),
                        "down": sum(x[1] == 0 for x in v["end"]),
                    }
                )
    for group in ("leave", "third", "hurt"):
        labels = json.loads(data[group + "-seal.json"])
        originals = json.loads(data["4D-seal.json"])
        for record, parent in zip(labels, originals, strict=True):
            require(record[:3] == parent[:3], "different positions or party")
            tag = record[0]
            active = list(
                map(json.loads, data[group + "-" + tag + ".jsonl"].splitlines())
            )
            require(digest(active) == record[3], "unconfirmed party")
            for x, before in zip(active, rows[tag], strict=True):
                require(
                    x["q"] == before["q"] and not x["rankEligible"], "changed preorders"
                )
                workshop(x, group)
                for mode, outcome in x["result"].items():
                    q = x["q"]
                    if group == "leave":
                        seed = (digest(q), mode)
                        old = before["result"][mode]
                        require(
                            outcome["decisions"] == old["decisions"]
                            and outcome["clock"] == old["clock"]
                            and outcome["goal"]["mageFree"] == old["goal"]["mageFree"]
                            and outcome["withdrawal"]["all"]
                            == (old["withdrawal"]["all"] or seed in extras)
                            and (
                                seed not in counterparts
                                or counterparts[seed] == outcome["tape"]
                            ),
                            "lost counterfactual identity",
                        )
                    val = outcome["goal"]
                    earned = int(val["disabled"])
                    moved = int(outcome["withdrawal"]["all"])
                    mage = int(not val["mageFree"])
                    total = 42.5 * (earned + moved) + 15 * mage
                    cases.append(
                        {
                            **q,
                            "policy": "move-" + mode,
                            "casts": sum(
                                z[3] == "dispel-pillar" for z in outcome["orders"]
                            ),
                            "slots": sum(
                                z[4] == "Dispel Magic" for z in outcome["paid"]
                            ),
                            "disabled": earned,
                            "moved": moved,
                            "proof": 0,
                            "mage": mage,
                            "observed": total,
                            "verified": total,
                            "dead": sum(z[2] for z in outcome["end"]),
                            "down": sum(z[1] == 0 for z in outcome["end"]),
                        }
                    )
        sizes[group] = sum(len(rows[p]) for p in BLOCKS["4D"]) * (
            2 if group == "leave" else 1
        )
    for spec, prev in zip(
        json.loads(data["injured-seal.json"]),
        json.loads(data["cost-seal.json"]),
        strict=True,
    ):
        day, _program, req, result = spec
        inputs = caution.plan(day)
        sample = list(map(json.loads, data["injured-" + day + ".jsonl"].splitlines()))
        require(
            spec[:2] == prev[:2] and digest(inputs) == req and digest(sample) == result,
            "different ability or actions",
        )
        baseline = [u for u in rows[day] if u["mode"] == "usual"]
        for x, v, b in zip(inputs, sample, baseline, strict=True):
            require(all(v[q] == w for q, w in x.items()), "foreign encounter")
            if day == "4E":
                n = len(v["attempts"])
                require(
                    v["attempts"] == b["attempts"][:n]
                    and v["checks"] == b["checks"][:n]
                    and (
                        v["stop"] != "bloodied" or 0 < v["attempts"][-1][2] <= 213 // 2
                    ),
                    "unverified time to stop",
                )
            else:
                for one, two in zip(v["phases"], b["phases"]):
                    require(one["gate"] == two["gate"], "different node")
                    if one["stop"] == "bloodied":
                        require(
                            one["rows"] and one["rows"][-1][3] == "failure",
                            "no actual damage",
                        )
                        break
        check_cases(day, sample)
        sizes[day + "-hurt"] = len(inputs)
    return sizes, cases


def prepare(read):
    data = {name: read(name) for name in SECTIONS}
    sizes, cases = results(data)
    data["workshop.csv"] = csv(cases)
    data["scope.json"] = encode(registry())
    return data, sizes
