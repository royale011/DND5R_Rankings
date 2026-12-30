"""How far can a settled party get before it has to come back? Exact four-object control."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import opening_checks as check
from strength.adventure import portrait_rules as paint
from strength.adventure import spire_resources as previous
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_people as people
else:
    import lily_people as people

PUBLIC = ROOT / "docs/work-notes/lily-rest-20261226"
STAGES = ("first", "short", "dice", "tomorrow", "again")
RULES = ("lost", "equal")


@lru_cache(None)
def body(p, cap, con):
    """Distribution truncated *before* four successes. Missing mass is completion.
    A failure always damages the worker. Healing never restores a spent die."""

    @lru_cache(None)
    def step(hp, dice, policy):
        if hp <= 24:
            if not dice or not policy:
                return paint.NO_TRY
            return spend(hp, dice, policy)
        after = [F()] * 4
        for cost, n in paint.BACKLASH.items():
            for i, u in enumerate(step(hp - cost, dice, policy)):
                after[i] += n * u
        for i in range(4):
            after[i] *= (1 - p) / 1296
            if i:
                after[i] += p * after[i - 1]
        return tuple(after)

    @lru_cache(None)
    def spend(hp, dice, policy):
        if policy == 1 and (not dice or hp == cap):
            return step(hp, (), 0)
        if policy == 2 and (not dice or hp > 24):
            return step(hp, dice, policy)
        faces = dice[0]
        scores = Counter(min(cap, hp + max(1, n + con)) for n in range(1, faces + 1))
        result = [F()] * 4
        for h, w in scores.items():
            for i, u in enumerate(spend(h, dice[1:], policy)):
                result[i] += w * u
        return tuple(v / faces for v in result)

    return step


@lru_cache(None)
def limited(p, cap, hp, con, dice, policy):
    require(
        type(p) is F
        and 0 <= p <= 1
        and type(hp) is type(cap) is type(con) is int
        and 1 <= hp <= cap
        and type(policy) is int
        and policy in (0, 1, 2)
        and all(type(v) is int and v in (4, 6, 8, 10, 12) for v in dice),
        "unverified capacity",
    )
    return body(p, cap, con)(hp, dice, policy)


def tag(c):
    return (
        c["skill"][0],
        "Athletics" in c["trained"],
        c["hp"],
        c["stat"][2],
        tuple(c["dice"]),
    )


@lru_cache(None)
def field(group):
    proficient = sum(t[1] for t in group)
    a, b, c = paint.NO_TRY, paint.NO_TRY, paint.NO_TRY
    for m, own, hp, con, ds in group:
        p = check.house.d20(m, 18, int(proficient > own))
        a = paint.combine(a, paint.capacity_until_stop(p, hp, True))
        b = paint.combine(b, limited(p, hp, hp, con, ds, 1))
        c = paint.combine(c, limited(p, hp, hp, con, ds, 2))
    # One and two separately eligible later days. Do not re-draw a team or
    # add any already-rescued person twice. New starts are not independent data.
    d = paint.combine(c, c)
    z = paint.combine(c, d)
    return a, b, c, d, z


def distribution(dist):
    require(
        len(dist) == 4 and min(dist) >= 0 and sum(dist) <= 1,
        "invalid incomplete states",
    )
    return (
        1 - dist[0],
        1 - sum(F(4 - i, 4) * q for i, q in enumerate(dist)),
        1 - sum(dist),
    )


def interval(values, w):
    first, equal, complete = values
    require(
        0 <= complete <= equal <= first <= 1 and type(w) is F and F() <= w <= 1,
        "invalid weighting",
    )
    return first * (1 - w) + (4 * equal - first) * w / 3


def metrics(dist):
    v = distribution(dist)
    return v[0], v[1], v[2], interval(v, F(1, 4))


def opening(rows):
    teams = {}
    roles = {}
    for name, v, role, choices in rows:
        options = Counter()
        for mass, c in choices:
            options[tag(c)] += F(mass)
        require(sum(options.values()) == 1, "prior changed")
        teams[name, v] = options
        roles[name, v] = role
    members = check.bin_companions(teams)

    @lru_cache(None)
    def evaluate(person):
        r = [[F()] * 4 for _ in STAGES]
        for trio, q in members.items():
            for state, distribution_ in zip(
                r, field(tuple(sorted((*trio, person)))), strict=True
            ):
                for j, x in enumerate(metrics(distribution_)):
                    state[j] += q * x
        return r

    for k, alts in teams.items():
        v = [[F()] * 4 for _ in STAGES]
        for person, p in alts.items():
            for t, parts in zip(v, evaluate(person), strict=True):
                for i, x in enumerate(parts):
                    t[i] += p * x
        yield k, roles[k], v


def tables(rows):
    prior = {
        (v["identity"], v["variant"]): v for v in data(paint.PUBLIC / "relay.csv.gz")
    }
    values = {k: (role, states) for k, role, states in opening(rows)}
    require(len(values) == 570 and prior.keys() == values.keys(), "missing cards")
    ref = values["Ref", ""][1]
    out = []
    changes = []
    for key, (role, states) in values.items():
        name, var = key
        require(
            all(
                float(v) == float(prior[key][k + "Help"])
                for k, v in zip(("first", "share", "four"), states[0][:3], strict=True)
            ),
            "changed no-rest baseline",
        )
        for j, (stage, total, control) in enumerate(
            zip(STAGES, states, ref, strict=True)
        ):
            row = {
                "identity": name,
                "variant": var,
                "role": role,
                "stage": stage,
                "rankEligible": False,
            }
            for i, x in enumerate(("first", "equal", "all", "lost")):
                row[x] = float(total[i])
                row[x + "Net"] = float(total[i] - control[i])
                if j and x in RULES and name != "Ref":
                    changes.append(
                        ledger.flow(
                            "5/lily/" + stage + "/" + x,
                            name,
                            var,
                            role,
                            "clear-pool",
                            "Ref",
                            (states[j - 1][i], total[i], ref[j - 1][i], control[i]),
                            lambda v: (v, v),
                        )
                    )
            out.append(row)
    history = data(previous.PUBLIC / "history.csv")
    require(len(history) == 2040, "incomplete sequence")
    for stage in STAGES[1:]:
        for policy in RULES:
            scope = "5/lily/" + stage + "/" + policy
            count = Counter(t["known"] for t in changes if t["scope"] == scope)
            require(sum(count.values()) == 569, "lost pair")
            history.append(
                dict(scope=scope, n=569, **{k: count[k] for k in ledger.LABELS})
            )
    # Classify differences with full precision. The CSV is only a display
    # of those results, not the source for a later net change.
    display = [
        {k: (float(x) if type(x) is F else x) for k, x in item.items()}
        for item in changes
    ]
    return {"rest": out, "changes": display, "history": history}


def run(src=None, out=None):
    previous.run()
    record = {
        "sources": people.verify(),
        "code": {
            Path(p).name: sha(Path(p).read_bytes())
            for p in (__file__, people.__file__, paint.__file__)
        },
        "previous": sha((previous.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }
    if out is not None:
        require(
            not out.exists()
            and all(not z.resolve().is_relative_to(ROOT.resolve()) for z in (src, out)),
            "external run only",
        )
        rows = people.load(src)
        out.mkdir()
        record["opening"] = sha((src / "party.json").read_bytes())
        record["tables"] = [
            save(out, n, t, compress=n != "history") for n, t in tables(rows).items()
        ]
        (out / "evidence.json").write_bytes(encode(record))
        return
    packet = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = packet.pop("tables")
    opening = packet.pop("opening")
    require(record == packet, "changed inputs")
    for (name, n, h), (f, count) in zip(
        tabs,
        (("rest.csv.gz", 2850), ("changes.csv.gz", 4552), ("history.csv", 2048)),
        strict=True,
    ):
        require(
            name == f
            and n == count == len(data(PUBLIC / name))
            and h == sha((PUBLIC / name).read_bytes()),
            "invalid result",
        )
    return opening


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
