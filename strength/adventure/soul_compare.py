"""Paired seats after a known call: physical delivery and ritual help are different endpoints."""

from collections import Counter
from dataclasses import replace
from fractions import Fraction as F

from . import soul_convoy as carry
from . import soul_ritual as ritual
from . import soul_seats as party
from .chain_catalog import require
from .margin_review import classify
from .soul_seats import SWAPS, C, L, W

# Cost at the chapter checkpoint. No claim about reaching this position as a substitute.
METHODS = {
    "first": ("defer", "one"),
    "care": ("aid", "one"),
    "natural": ("wait", "one"),
    "short": ("rest", "one"),
    "prepared": ("aimed", "one"),
    "assisted-other": ("aid", "outside"),
    "rest-other": ("aimed", "outside"),
    "high": ("aid", "high"),
    "high-other": ("aid", "high-outside"),
    "no-help": ("aid", "no-help"),
    "no-guidance": ("aid", "no-patient-help"),
    "solo": ("aid", "alone"),
    "still": ("defer", "no-self-aid"),
    "recheck": ("aid", "twice"),
    "exhaust": ("aid", "pay-again"),
    "keep": ("aid", "keep"),
    "no-text": ("aid", "missing-scroll"),
    "no-operator": ("defer", "not-returned"),
    "too-late": ("aid", "short-window"),
}


def prep(start, trace):
    # Same exposed and cleared court. A substitute is never handed another
    # class's actions. If they have the same time allowance, an already
    # stable companion can still wake and rejoin unaided.
    x = trace["transfer"]["extra"]
    group = trace["q"]["group"]
    status = {p["id"]: p for p in x["states"]}
    team = start.copy()
    resources = {i: tuple(s) for i, h, s in x["resources"]}
    if group in ("rest", "aimed") and team[W].cls == "Wizard":
        op = team[W]
        require(op.recovery and status[W]["hp"] > 0, "no rest")
        team[W] = replace(
            op,
            hp=status[W]["hp"],
            hd=x["held"][0][3],
            slots=resources[W],
            recovery=False,
        )
    have_ally = team[L].ready
    if team[L].stable:
        paid = group == "aid" and team[C].cls == "Cleric"
        have_ally = paid or group in ("rest", "aimed", "wait")
        if paid:
            require(
                "Healing Word" in trace["summary"]["register"][1]["known"]
                and resources[C][0] == team[C].slots[0] - 1,
                "no treatment",
            )
            team[C] = replace(team[C], slots=resources[C])
        if have_ally:
            require(
                status[L]["hp"] > 0 and status[L]["at"] == "area31", "helper absent"
            )
            team[L] = replace(team[L], where="area31", stable=False, hp=status[L]["hp"])
    if start[C].cls == "Cleric":
        require(
            have_ally == bool(status[L]["hp"]) and team[C].slots == resources[C],
            "different branch",
        )
    require(trace["transfer"]["ledger"]["issue"]["at"] == "area31", "no instruction")
    return team


def plain(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x


def experiment(start, observation, name):
    group, scenario = METHODS[name]
    row = observation[group]
    team = prep(start, row)
    config = ritual.RULES[scenario]
    require(
        row["transfer"]["at"] + config.cap * 1200 < 14412,
        "another book alert before the end",
    )
    result = ritual.simulate(team, config)
    ritual.audit(team, config, result)
    return team, result


def local_rows(k, before, source, observations):
    table = []
    audit = []
    physical = []
    for swap in SWAPS:
        team = party.seats(k[0], before, source, swap)
        for choice in METHODS:
            ready, result = experiment(team, observations, choice)
            head = result["actions"][:1]
            table.append(
                {
                    "level": k[0],
                    "seed": k[1],
                    "seat": swap,
                    "choice": choice,
                    "first": head[0]["operator"] if head else None,
                    "helper": head[0]["helper"] if head else None,
                    "guide": head[0]["guide"] if head else None,
                    "capacity": len(result["actions"]),
                    "chance": result["chance"],
                    "slots": result["expended"],
                    "levels": result["levels"],
                    "wizard": ready[W].slots[2] if ready[W].can_cast else 0,
                    "patient": ready[C].slots[2] if ready[C].can_cast else 0,
                    "awake": int(ready[L].ready),
                }
            )
            audit.append([*k, swap, choice, plain(result)])
        for tag, rule in carry.CASES.items():
            answer = carry.choose(team, rule)
            physical.append(
                {
                    "level": k[0],
                    "seed": k[1],
                    "seat": swap,
                    "condition": tag,
                    "carrier": answer["actor"] if answer else None,
                    "kind": answer["cls"] if answer else None,
                    "caster": answer["casting"] if answer else None,
                    "load": answer["total"] if answer else None,
                    "limit": answer["capacity"] if answer else None,
                    "toRim": int(bool(answer and answer["reached"])),
                    "toHouse": int(bool(answer and answer["delivered"])),
                    "seconds": answer["seconds"] if answer else None,
                    "incense": answer["incense"] if answer else None,
                    "lift": int(answer["lift"]) if answer else None,
                }
            )
            audit.append([*k, swap, tag, answer])
    return table, physical, audit


def margins(rows, column, metric):
    index = {}
    for r in rows:
        k = (r[column], r["level"], r["seed"], r["seat"])
        require(k not in index, "repeated opening")
        index[k] = F(r[metric])
    by = []
    for r in rows:
        mode = r[column]
        if r["seat"] == "party":
            continue
        k = r["level"], r["seed"]
        raw = index[mode, *k, "party"]
        other = index[mode, *k, r["seat"]]
        by.append(
            {
                "level": k[0],
                "seed": k[1],
                "choice": mode,
                "removed": r["seat"],
                "party": raw,
                "substitute": other,
                "delta": raw - other,
            }
        )
    return by


def summarize(records, baseline):
    entries = {}
    for row in records:
        entry = entries.setdefault((row["choice"], row["removed"]), Counter())
        entry["starts"] += 1
        for f in ("party", "substitute", "delta"):
            entry[f] += row[f]
    results = []
    for (choice, who), c in entries.items():
        before = entries[baseline, who]
        require(
            c["starts"] == before["starts"] == 4
            and c["party"] - c["substitute"] == c["delta"],
            "different denominator",
        )
        target = c["party"] - before["party"]
        ref = c["substitute"] - before["substitute"]
        label = classify((target, target), (ref, ref))
        results.append(
            {
                "choice": choice,
                "removed": who,
                "starts": 4,
                "party": c["party"] / 4,
                "substitute": c["substitute"] / 4,
                "delta": c["delta"] / 4,
                "change": label,
            }
        )
    return results


def thresholds(sets):
    # A mass sweep is a sensitivity check, not a population prior.
    out = []
    for name, team in sets.items():
        for conditions in ("strict", "no-strip", "goat", "lift"):
            for key in (50, 100, 200, 400):
                test = carry.CASES[conditions]

                def possible(pounds, team=team, test=test, key=key):
                    route = carry.choose(
                        team, replace(test, token=key, body=pounds * 100)
                    )
                    return bool(route and route["delivered"])

                lo, hi = 0, 400
                while lo + 1 < hi:
                    n = (lo + hi) // 2
                    if possible(n):
                        lo = n
                    else:
                        hi = n
                require(possible(lo) and not possible(hi), "invalid maximum")
                out.append(
                    {"position": name, "rule": conditions, "key100": key, "maxLb": lo}
                )
    return out
