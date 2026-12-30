"""Hold a real ninth-level slot for the plan announced before entering.
Prospective decision/availability is distinct from an executed action.
"""

from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction as F

from bell_evidence import held
from episode_pairs import bits, data, root, rows, visit

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def forecast(row):
    return any(v["kind"] == "foresight-paid" for v in row["seen"])


def early_decision(window):
    party = [a[0] for a in window["first"]]
    for view in window.get("choices", []):
        prior = [r for r in window["turns"] if r[0] < view["at"]]
        blows = [v for v in prior if v[1] == "Neverember" and v[2] == "blade"]
        budget = Counter()
        for r in blows:
            budget[r[0] // 6, r[3]] += r[5] - r[6]
        require(
            view["one"] == max((a[5] - a[6] for a in blows), default=0)
            and view["series"] == max(budget.values(), default=0)
            and view["follow"]
            == any(a[1] == "Neverember" and a[2] == "legendary" for a in prior),
            "used unseen damage",
        )
        require(
            view["order"] == window["order"]
            and set(view["need"]) <= set(view["wounded"]) <= set(party),
            "unknown risks",
        )
        if view["id"] == "Wizard":
            require(view["forecast"] and not view["paidSpell"], "wrong Wizard")
            require(
                view["priority"] == ("wish" if view["need"] else None),
                "spent purely on readiness",
            )
    for t, by, to, name, via, *_ in window["spells"]:
        if name != "Power Word Stun":
            continue
        require(
            any(
                x["at"] == t and x["id"] == by and x["priority"] == via
                for x in window["choices"]
            ),
            "missing declaration",
        )


def compare():
    labels = ["chapter-care", "chapter-self", "chapter-plan"]
    traces = defaultdict(list)
    cards = {
        ("Ref" if k["name"] == "Ref" else k["id"]): (k["name"], F(k["portion"]))
        for k in data("permissions.json")["cards"]
    }
    summ = defaultdict(Counter)
    pairs = defaultdict(Counter)
    examples = defaultdict(list)
    casts = defaultdict(Counter)
    extra = Counter()
    for j in range(144):
        group = defaultdict(Counter)
        for trio in zip(*(rows(k, j) for k in labels), strict=True):
            earlier, old, plan = trio
            identity = plan["id"]
            role, w = cards[identity]
            delay = plan["tags"]["behind"]
            require(
                all(o["id"] == identity and o["tags"] == plan["tags"] for o in trio),
                "identity drift",
            )
            for key, row in zip(labels, trio, strict=True):
                traces[key].append([j, (role, delay, identity), digest(row)])
            a = old["window"]
            b = plan["window"]
            held(plan)
            early_decision(b)
            if a["turns"] == b["turns"]:
                current = deepcopy(plan)
                current["window"].pop("choices", None)
                # Checking reach for a possible rescue can read the map
                # without any change in distance, actions, or end state.
                if a["grid"] != b["grid"]:
                    diff = b["grid"]["reads"] - a["grid"]["reads"]
                    require(
                        diff > 0
                        and b["grid"]["changed"] == a["grid"]["changed"]
                        and b.get("choices"),
                        "unverified map decision",
                    )
                    extra["unchangedEpisodes"] += 1
                    extra["extraQueries"] += diff
                before = deepcopy(old)
                for item in (before, current):
                    del item["window"]["grid"]["reads"]
                require(before == current, "different output for same operations")
            else:
                left, right = next(
                    (x, y) for x, y in zip(a["turns"], b["turns"]) if x != y
                )
                require(
                    left[:2] == right[:2]
                    and left[1:4] == ["Wizard", "spell", "Power Word Stun"]
                    and right[2:4] == ["spell", "Magic Missile"],
                    "unrelated decision",
                )
                require(
                    any(
                        x["id"] == "Wizard"
                        and x["at"] == left[0]
                        and x["wounded"]
                        and not x["need"]
                        for x in b["choices"]
                    ),
                    "unproved priority",
                )
            if a.get("window", {}).get("single"):
                own = casts[a["window"]["id"]]
                lost_foresight = int(forecast(earlier) and not forecast(old))
                fewer = int(earlier["report"]["won"] and not old["report"]["won"])
                fresh = int(
                    not earlier["report"]["entered"] and old["report"]["entered"]
                )
                if fresh:
                    examples["singleNewEntry"].append(j)
                own.update(
                    single=1,
                    lostForecast=lost_foresight,
                    lostWin=fewer,
                    lostWithForecast=fewer * lost_foresight,
                    newWin=int(not earlier["report"]["won"] and old["report"]["won"]),
                    newEntry=fresh,
                )
            totals = group[role, delay]
            moved = visit(plan)
            for field, truth in moved.items():
                totals[field] += int(truth) * w
            totals["starts"] += w
            totals["foresight"] += w * int(forecast(plan))
            totals["changed"] += w * int(a["turns"] != b["turns"])
            totals["gained"] += w * int(
                not old["report"]["won"] and plan["report"]["won"]
            )
            totals["lost"] += w * int(
                old["report"]["won"] and not plan["report"]["won"]
            )
            totals["claimedEarlier"] += w * int(old["report"]["won"])
            totals["restoredForecast"] += w * int(not forecast(old) and forecast(plan))
            totals["usedWishTreating"] += w * int(
                any(x[3:5] == ["Heal", "wish"] for x in b["spells"])
            )
        for k, r in group.items():
            require(
                r["starts"] == 1
                and r["ended"] == r["claimedEarlier"] + r["gained"] - r["lost"],
                "lost mass",
            )
            for wave in ("all", 1 + j // 72):
                summ[k + (wave,)].update(r)
        for delay in (0, 1):
            subject = group["Cleric/Life Domain/XPHB", delay]
            for role, d in [
                ("Ref", 0),
                ("Cleric", delay),
                ("Cleric/Life Domain/XPHB", 1),
            ]:
                if role.startswith("Cleric/") and delay:
                    continue
                for field in ("entered", "ended", "balconyKO", "everKO"):
                    delta = subject[field] - group[role, d][field]
                    stats = pairs[delay, role, field]
                    stats["plus"] += max(F(0), delta)
                    stats["minus"] += max(F(0), -delta)
                    stats["net"] += delta
                    stats["changed"] += int(bool(delta))
                    if role.startswith("Cleric/") and field == "ended" and delta:
                        examples["byHistory"].append([j, str(delta)])
    for k, v in traces.items():
        require(digest(v) == data(k + "-audit.json")["trace"], "input changed")
    doc = dict(
        eligible=False,
        observations=dict(casts),
        geometryQueries=dict(extra),
        examples=dict(examples),
        summary=[[*k, bits(v)] for k, v in summ.items()],
        pairs=[[*k, bits(v)] for k, v in pairs.items()],
        proof={k: digest(v) for k, v in traces.items()},
    )
    for k, v in summ.items():
        if k[-1] == "all":
            print(
                k,
                *(
                    round(float(v[f]), 3)
                    for f in (
                        "changed",
                        "foresight",
                        "restoredForecast",
                        "gained",
                        "lost",
                        "greater",
                        "held",
                        "entered",
                        "ended",
                    )
                ),
            )
    print(dict(casts), digest(doc))
    (root / "decision-record.json").write_bytes(encode(doc))


if __name__ == "__main__":
    compare()
