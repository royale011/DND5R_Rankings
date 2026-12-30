"""Separate conditions on actual incomplete departures. No extrapolation to other teams."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from strength.adventure import continuity_audit as reference
from strength.adventure import grid_policy
from strength.adventure import sanctuary_branch as goals
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.cordon_grants import roll
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import sanctum_dispatch as dispatch
else:
    import sanctum_dispatch as dispatch

OUTPUTS = (
    "eligible",
    "tried",
    "one",
    "two",
    "four",
    "slot2",
    "slot3plus",
    "no-awake-mage",
    "need-carer",
    "lack-partner",
    "no-slot",
    "incomplete",
    "no-heading",
    "cover",
    "unsafe",
    "charted",
    "afterExit",
    "atRidge",
    "paidDose",
    "unverifiedTrail",
    "completeAll",
    "canStay",
    "danger",
)
COLS = ("grid", "wave", "policy", "carry", "substitute", "why", "option")


def life(material, elapsed):
    require(
        material in ("spell", "dust", "potion")
        and type(elapsed) is int
        and elapsed >= 0,
        "clock",
    )
    durations = dispatch.DURATIONS if material == "dust" else (3600,) * 16
    return sum(d > elapsed for d in durations)


def verify_plan(q, r):
    counts = Counter(eligible=1)
    if type(q) is str:
        require(r is None and q in OUTPUTS, "invented movement")
        counts[q] = 1
        return counts
    ids = [p["id"] for p in q["party"]]
    n = len(ids)
    counts.update(tried=1)
    counts[{1: "one", 2: "two", 4: "four"}[n]] = 1
    mat = q["material"]
    counts["canStay"] = int(bool(q["remain"]))
    require(
        q["key"] == r["key"]
        and q["payment"] == r["slot"]
        and mat == r["material"]
        and set(ids).isdisjoint(q["remain"])
        and all(p["hp"] > 0 and not p["dead"] for p in q["party"]),
        "actor mismatch",
    )
    if mat == "spell":
        caster = q["party"][ids.index("Wizard")]
        rank = q["payment"]
        require(
            rank > n and caster["slots"][rank - 1] > 0 and q["consumed"] is None,
            "unpaid invisibility",
        )
        if not r.get("stop"):
            spent = caster["slots"].copy()
            spent[rank - 1] -= 1
            require(spent == r["debit"], "canceled payment")
        counts["slot2" if rank == 2 else "slot3plus"] = 1
    else:
        cost = q["consumed"]
        require(
            cost["holder"] == ids[0]
            and cost["unspent"] is False
            and cost["index"] == dispatch.SOURCES[mat]
            and cost["collect"] == 6
            and cost["consumption_allowed"] is True,
            "missing inventory",
        )
        counts["paidDose"] = 1
    seed = q["seed"]
    sheets = dispatch.route.study.combat.cards()
    for name, (attempt, check) in zip(ids, r["hide"], strict=True):
        all_checks = [
            max(10 if name == "Rogue" else 1, roll(seed, 20, "outlook-hide", name, j))
            + sheets[name]["stealth"]
            for j in range(1, attempt + 1)
        ]
        require(
            all_checks[-1] == check >= 15 and max(all_checks[:-1], default=0) < 15,
            "late retry",
        )
    hidden = 6 * max(x[0] for x in r["hide"])
    require(r["starts"] == q["at"] + 6 + (hidden if q["late"] else 0), "timing")
    if r.get("stop"):
        require(
            r["stop"] == "no-heading"
            and len(r["clues"]) == n
            and max(x[2] for x in r["clues"]) < 20,
            "unsupported termination",
        )
        counts[r["stop"]] = 1
        return counts
    require(
        len(r["crossed"]) == n
        and len(r["passes"]) == 5
        and r["clues"][-1][2] >= 20
        and min(r["crossed"]) > q["at"] + 6 + hidden,
        "missing crossing",
    )
    counts["charted"] = 1
    for through, t, end, hp, proof, hits in r["passes"]:
        require(
            len(hp) == n
            and t > r["atCliff"]
            and len({u[0] for u in proof}) == len(proof),
            "lost phase",
        )
        counts["danger"] += bool(hits)
        if not through:
            continue
        require(end == t + 120 and min(hp) > 0, "missing arrival")
        if q["withStaff"]:
            good = False
            for i, sec, die, score in proof:
                who = ids[i]
                require(
                    die == roll(seed, 20, "west-sign", who)
                    and r["atCliff"] <= sec < t
                    and score
                    == max(10 if who == "Rogue" else 1, die) + sheets[who]["survival"],
                    "wrong investigator",
                )
                if score >= 16:
                    hint = goals.Trail(
                        who, "footprints", q["at"], r["crossed"][i], sec, end, True
                    )
                    good |= goals.Sanctuary(
                        False, None, False, True, False, None, hint
                    ).followed
            if not good:
                counts["unverifiedTrail"] += 1
                continue
        counts["afterExit"] += life(mat, t - r["starts"])
        counts["atRidge"] += life(mat, end - r["starts"])
    require(0 <= counts["atRidge"] <= counts["afterExit"] <= 80, "wrong denominator")
    counts["completeAll"] = int(counts["atRidge"] == 80)
    return counts


def geometry(mode, key, raw):
    if raw is None:
        return
    q, r = raw
    n = len(q["party"])
    start, stop, feet = r["front"]
    gate = next(
        i for i in range(len(reference.PATH)) if reference.nearest(mode, i) <= 30
    )
    last = next(
        i
        for i, p in enumerate(reference.PATH)
        if p[1] >= 16 and reference.nearest(mode, i) > 5
    )
    grid_policy.consistent(
        (start, stop, feet) == (gate, last, reference.price(mode, 3, gate)),
        "front or route",
    )
    pos = [gate - i for i in range(n)]
    blows = 0
    for row in r["steps"]:
        k, i, *move = row
        if i < 0:
            grid_policy.consistent(
                move[0] == pos and len(set(pos)) == n and k == blows,
                "different vent positions",
            )
            for j, (_, _, _, _, _, hits) in enumerate(r["passes"]):
                victims = [
                    p
                    for p, v in enumerate(pos)
                    if reference.distance(mode, v, (k + j) % 5) <= 5
                ]
                grid_policy.consistent(
                    victims == [h[1] for h in hits if h[0] == k], "missed vent"
                )
            blows += 1
        else:
            a, b, actual, budget = move
            grid_policy.consistent(
                a == pos[i]
                and a <= b <= last + n - 1 - i
                and (not i or b < pos[i - 1])
                and actual == reference.price(mode, a, b)
                and actual <= budget
                and budget in (30, 60),
                "wrong price or collision",
            )
            pos[i] = b
    grid_policy.consistent(
        all(
            (t - r["atCliff"]) == blows * 6
            and (not ok or pos == [last + n - 1 - i for i in range(n)])
            for ok, t, *_ in r["passes"]
        ),
        "not at exit",
    )


def aggregate(trails, runs):
    source = json.loads((runs / "index.json").read_bytes())
    groups = defaultdict(Counter)
    samples = {}
    expect = dispatch.check()
    require(all(source[k] == v for k, v in expect.items()), "new source")
    previous = dispatch.parent
    runs_by_mode = {}
    for mode, _, rows in dispatch.batches(trails):
        record = source[mode]
        data = json.loads(gzip.decompress((runs / (mode + ".gz")).read_bytes()))
        require(
            digest(data) == record["results"] and len(rows) == record["rows"],
            "old result",
        )
        pending = iter(data)
        schedule = []
        shots = {}
        for key, prior, why in rows:
            seed, policy, guard, slot, ending = key
            wave = "a" if seed < previous.study.SEEDS[previous.N // 2] else "b"
            for rule in dispatch.POLICIES:
                q = dispatch.prepare(mode, key, prior, rule)
                schedule.append(q)
                res = next(pending) if type(q) is dict else None
                stats = verify_plan(q, res)
                if res:
                    tag = mode, rule, why, bool(res.get("stop")), ending
                    samples.setdefault(tag, [key, why, rule, q, res])
                shots[tuple(key) + (rule,)] = (q, res) if stats["charted"] else None
                for ix in (wave, "all"):
                    groups[
                        mode, ix, policy, guard, previous.SUBS[slot], why, rule
                    ].update(stats)
                    groups[mode, ix, "all", "all", "all", why, rule].update(stats)
        require(
            next(pending, None) is None and digest(schedule) == record["plans"],
            "lost case",
        )
        runs_by_mode[mode] = shots
    return source, groups, list(samples.values()), runs_by_mode


def panel(groups):
    return [
        dict(zip(COLS, k, strict=True))
        | {field: count[field] for field in OUTPUTS}
        | {
            "denominator": count["eligible"] * 80,
            "protected": Fraction(count["atRidge"], count["eligible"] * 80),
            "screened": Fraction(count["afterExit"], count["eligible"] * 80),
            "rankEligible": False,
        }
        for k, count in sorted(groups.items())
    ]


def windows(groups):
    table = []
    for v in data(dispatch.parent.PUBLIC / "effects.csv"):
        if v["wave"] != "all":
            continue
        for strategy in dispatch.POLICIES:
            a = [
                groups.get(
                    (v["grid"], "all", v["policy"], v["custody"], name, why, strategy),
                    Counter(),
                )
                for name in ("original", v["replace"])
                for why in ("aid", "no-group-spell")
            ]
            den = int(v["fivePerSeed"]) * 16
            left, right = 16 * int(v["confirmedA"]), 16 * int(v["confirmedB"])
            add_a = a[0]["atRidge"] + a[1]["atRidge"]
            add_b = a[2]["atRidge"] + a[3]["atRidge"]
            require(left + add_a <= den and right + add_b <= den, "double receipt")
            table.append(
                {
                    "grid": v["grid"],
                    "policy": v["policy"],
                    "carry": v["custody"],
                    "substitute": v["replace"],
                    "option": strategy,
                    "denominator": den,
                    "confirmedA": left,
                    "confirmedB": right,
                    "mayAddA": add_a,
                    "mayAddB": add_b,
                    "minIfUsed": Fraction(left + add_a - den, den),
                    "maxIfUsed": Fraction(den - right - add_b, den),
                    "rankEligible": False,
                }
            )
    return table


def audit(folder=dispatch.PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    require(
        meta["rankEligible"] is False
        and meta["audit"] == sha(Path(__file__).read_bytes())
        and all(meta["inputs"].get(k) == v for k, v in dispatch.check().items()),
        "changed program",
    )
    names = {"parts.csv", "conditional.csv"}
    for f, n, h in meta["tables"]:
        require(
            f in names
            and n == len(data(folder / f))
            and sha((folder / f).read_bytes()) == h,
            "different rows",
        )
        names.remove(f)
    require(not names, "omitted records")
    samples = json.loads((folder / "samples.json").read_bytes())
    require(meta["samples"] == digest(samples), "changed example")
    for k, why, rule, q, r in samples:
        verify_plan(q, r)
    return meta


def publish(trails, runs, out):
    require(
        not any(p.resolve().is_relative_to(ROOT) for p in (trails, runs, out)),
        "external workspace",
    )
    out.mkdir()
    info, groups, samples, modes = aggregate(trails, runs)
    require(modes["square"].keys() == modes["alternating"].keys(), "different starts")
    # Audit both runs, without changing the already checked grid decision.
    marker = grid_policy.choose(modes, geometry)
    require(marker == dispatch.parent.audit()["grid"], "reconsider both samples")
    tables = [
        save(out, "parts", panel(groups)),
        save(out, "conditional", windows(groups)),
    ]
    (out / "samples.json").write_bytes(encode(samples))
    (out / "evidence.json").write_bytes(
        encode(
            {
                "inputs": info,
                "samples": digest(samples),
                "tables": tables,
                "audit": sha(Path(__file__).read_bytes()),
                "grid": marker,
                "rankEligible": False,
            }
        )
    )
    return audit(out)


if __name__ == "__main__":
    audit() if len(sys.argv) == 1 else publish(*map(Path, sys.argv[1:]))
