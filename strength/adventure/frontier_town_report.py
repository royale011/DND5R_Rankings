"""Keep unfinished civilian and party outcomes as intervals. Never assign an extrapolated grade."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import aftermath_audit as audit
from . import aftermath_evidence as old
from . import aftermath_scores as crew
from . import draw_report as archive
from . import frontier_town as town
from . import grid_policy as grid
from . import street_report as street
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/frontier-town-20261215"
NAMES = (*audit.NAMES, *(f"civil-{j}" for j in range(1, 9)))
AXES = ("residents", "relic", "message", "secure", "together")
STYLES = tuple(town.PLANS)
SIDES = (*town.STOCK, "reference")


def raw(work):
    root = work / "town"
    meta = town.label(False)
    seal = json.loads((root / "complete.json").read_bytes())
    require(
        (root / "design.json").read_bytes() == encode(meta)
        and (root / "town.mjs").read_bytes() == town.script()
        and seal["label"] == digest(meta),
        "changed encounter settings",
    )
    versions = json.loads((root / "actors.json").read_bytes())
    for *_, version in versions:
        verify_bundle(work / "bases/giants" / version, version)
    rows = []
    for q, pin in zip(town.inputs(), seal["records"], strict=True):
        item = town.draws.old.load(root / (digest(q) + ".json.gz"))
        require(digest(item) == pin, "changed play")
        rows.append(item)
    hist = old.condense("2A", rows)
    return versions, hist, rows


def protection(q, r):
    events = [e for e in r["events"] if e["action"] == "Aid"]
    payments = [
        (t, i, p, rank)
        for t, i, pay in r["paid"]
        for p, name, rank in pay
        if name == "Aid"
    ]
    require(
        len(events) <= 1
        and payments == [(e["at"], e["turn"], e["actorId"], e["rank"]) for e in events],
        "unpaid or repeated prevention",
    )
    normal = {x: n for x, n in zip(audit.NAMES, r["initialHP"], strict=True)}
    require(
        list(normal.values()) == [x[2] for x in r["begin"]["team"]], "changed opening"
    )
    normal.update({name: 4 for name in NAMES[4:]})
    final = normal.copy()
    when = None
    if events:
        (e,) = events
        when = e["at"]
        require(
            not q["control"]
            and q["priority"] != "without"
            and "Aid" in r["begin"]["prepared"][1]
            and e["actorId"] == "cleric"
            and e["turn"] == 1
            and e["rank"] in (2, 3)
            and e["grant"] == 5 * (e["rank"] - 1)
            and when <= r["now"] < e["expires"] == when + 28800,
            "unavailable or expired aid",
        )
        require(
            not any(
                t == when and i == 1 and any(s != "Aid" for _, s, v in paid)
                for t, i, paid in r["paid"]
            ),
            "double payment",
        )
        offers = e["menu"]
        require(
            len({v["id"] for v in offers}) == len(offers) >= 2
            and all(
                v["id"] in normal
                and v["civil"] == v["id"].startswith("civil-")
                and 0 <= v["feet"] <= 30
                for v in offers
            ),
            "bad targets",
        )
        selected = sorted(
            offers,
            key=lambda z: (
                z["civil"] != (q["priority"] == "residents"),
                z["feet"],
                z["id"],
            ),
        )[:3]
        for choice, row in zip(selected, e["changes"], strict=True):
            uid, x, y, a, b, d, hp, maximum, current, new = row
            require(
                uid == choice["id"]
                and choice["feet"] == d
                and 0 < hp <= maximum == normal[uid]
                and current - hp == new - maximum == e["grant"],
                "wrong grant",
            )
            grid.consistent(
                d == audit.span(q["mode"], [x - a, y - b, 0]) and d <= 30,
                "ignored reach",
            )
            final[uid] = new
    require([final[n] for n in audit.NAMES] == r["endHP"], "lost maximum HP")
    for at, name, cap, hp, damage, after, dead in r["damageCaps"]:
        valid = (
            {normal[name]}
            if when is None or at < when
            else {final[name]} if at > when else {normal[name], final[name]}
        )
        require(
            cap in valid
            and 0 <= after <= hp <= cap
            and damage >= 0
            and (not dead or after == 0),
            "stale HP ceiling",
        )
        if name.startswith("civil-") and hp > 0:
            require(
                after == max(0, hp - damage) and dead == (damage >= hp + cap),
                "incorrect damage threshold",
            )
    return events


def approach(mode, a):
    _, who, x, y, name, cx, cy, w, z, _seen = a
    require(
        who in audit.NAMES and name and w in (5, 10, 15) and z in (0, 5),
        "unidentified target",
    )
    # Independently enumerate actual occupied cells. No rounding of a centre.
    offsets = [j - (w - 5) / 2 for j in range(0, w, 5)]
    return min(
        audit.span(mode, [x - cx - dx, y - cy - dy, z])
        for dx in offsets
        for dy in offsets
    )


def inspect(mode, k, r):
    old.inspect(mode, k, r)
    if k == ("coverage",):
        return
    q = r["request"]
    for a in r["approaches"]:
        grid.consistent(approach(mode, a) == a[-1], "approach lost target footprint")
    street.check_events(q, r)
    protection(q, r)


def validate(versions, hist, rows):
    ref = {tuple(k): v for *k, v in versions}
    require(
        len(versions) == len(ref)
        and set(ref) == set(product(grid.MODES, STYLES, SIDES)),
        "missing variant",
    )
    pairs = {m: {} for m in grid.MODES}
    for q, row in zip(town.inputs(), rows, strict=True):
        town.validate(q, row, ref[town.key(q)])
        r = row["observation"]
        archive.verify_words(q, "separate", r["words"])
        key = q["seed"], q["style"], q["priority"]
        require(key not in pairs[q["mode"]], "repeated case")
        pairs[q["mode"]][key] = {**r, "request": q}
    return grid.choose(
        {m: {**pack, ("coverage",): (hist[m], pack)} for m, pack in pairs.items()},
        inspect,
    )


def census(r):
    """An arrival, remaining alive on the latest turn and being safe differ."""
    require(len(r["localVitals"]) == len(r["arriving"]) == 8, "missing residents")
    people = []
    for visitor, v in zip(r["arriving"], r["localVitals"], strict=True):
        name, at, place, hp, dead = visitor
        uid, stable, passed, failed, on_fire = v
        require(
            uid == name
            and hp >= 0
            and min(passed, failed) >= 0
            and not (stable and (dead or hp > 0))
            and not (dead and hp > 0),
            "invalid civilian status",
        )
        inside = place == "south-safe"
        certain = inside and not r["alive"] and not on_fire
        status = crew.score.end_state(
            hp, dead, stable, safe=certain, pending=not certain
        )
        people.append([name, at, place, hp, int(stable), int(on_fire), status])
    require(len({p[0] for p in people}) == 8, "duplicate civilian")
    for at, name, face, hp, dead, stable in r["residentSaves"]:
        require(
            0 <= at <= r["now"]
            and name in NAMES[4:]
            and 1 <= face <= 20
            and hp == int(face == 20)
            and not (dead and stable),
            "missing death save",
        )
    return people


def bounds(q, r):
    code, state, _life = crew.observation(q, r)
    # A clear street concerns these local foes only. An unconscious
    # person left in town has no automatic long-term outcome here.
    people = [v for v in census(r) if v[-1] != "D"]
    inside = sum(v[2] == "south-safe" for v in people)
    residents = (sum(v[-1] in ("A", "H") for v in people), len(people))
    relic = (int(state["preserved"]), int(not state["enemyEscapedWithFragment"]))
    delivered = int(state["reported"])
    message = (delivered, delivered if r["finished"] else 1)
    secure = (state["secure"], 4 - state["dead"])
    together = (int(state["partySafe"]), int(not state["dead"]))
    intervals = dict(
        zip(AXES, (residents, relic, message, secure, together), strict=True)
    )
    require(all(0 <= x <= y for x, y in intervals.values()), "inconsistent bounds")
    return intervals, code, inside


def dominates(a, b):
    """A sufficient condition even if every remaining question goes against a."""
    require(a.keys() == b.keys() and a, "mismatched goals")
    return all(a[k][0] >= b[k][1] for k in a) and any(a[k][0] > b[k][1] for k in a)


def combine(rows):
    return {k: tuple(sum(x[k][i] for x in rows) for i in range(2)) for k in AXES}


def contrast(a, b, n):
    return [(a[k][i] - b[k][1 - i]) / n for k in AXES for i in range(2)]


def render(versions, hist, rows):
    decision = validate(versions, hist, rows)
    labels = [axis + s for axis in AXES for s in ("Low", "High")]
    cases = [
        [
            "mode",
            "block",
            "seed",
            "inclination",
            "protection",
            "crew",
            "inside",
            "cast",
            "civilians",
            "deadline",
            "clock",
            "debits",
            *labels,
        ]
    ]
    residents = [
        [
            "mode",
            "seed",
            "inclination",
            "priority",
            "id",
            "arrived",
            "place",
            "hp",
            "stable",
            "burning",
            "localStatus",
        ]
    ]
    groups = defaultdict(dict)
    counts = defaultdict(Counter)
    casts = [
        [
            "mode",
            "seed",
            "inclination",
            "priority",
            "at",
            "rank",
            "insteadOf",
            "target",
            "distance",
            "hp",
            "maximum",
            "newHp",
            "newMaximum",
        ]
    ]
    for item in rows:
        q = item["input"]
        r = item["observation"]
        mode = q["mode"]
        if mode in decision["quarantined"]:
            continue
        effect = protection(q, r)
        civil = 0
        for e in effect:
            for name, *_, d, hp, before, now, after in e["changes"]:
                civil += int(name.startswith("civil-"))
                casts.append(
                    [
                        mode,
                        q["seed"],
                        q["style"],
                        q["priority"],
                        e["at"],
                        e["rank"],
                        e["displaced"],
                        name,
                        d,
                        hp,
                        before,
                        now,
                        after,
                    ]
                )
        values, code, inside = bounds(q, r)
        for resident in census(r):
            residents.append([mode, q["seed"], q["style"], q["priority"], *resident])
        fees = sum(int(v > 0) for _, _, p in r["paid"] for _, _, v in p)
        cases.append(
            [
                mode,
                q["block"],
                q["seed"],
                q["style"],
                q["priority"],
                code,
                inside,
                len(effect),
                civil,
                int(bool(r["gap"])),
                r["now"],
                fees,
                *[v for k in AXES for v in values[k]],
            ]
        )
        for block in (
            [q["block"], "confirmation"]
            if q["block"] != "calibration"
            else [q["block"]]
        ):
            tag = (mode, block, q["style"], q["priority"])
            groups[tag][q["seed"]] = values
            counts[tag].update(
                inside=inside,
                casts=len(effect),
                residents=civil,
                allSafe=int(code.count("A") + code.count("H") == 4),
                dead=code.count("D"),
                fees=fees,
                open=int(bool(r["gap"])),
            )
    summary = [
        [
            "mode",
            "block",
            "inclination",
            "protection",
            "n",
            "inside",
            "casts",
            "residents",
            "allSafe",
            "dead",
            "fees",
            "open",
            "dominatedBy",
            *labels,
        ]
    ]
    net = [["mode", "block", "inclination", "protection", "against", "pairs", *labels]]
    for tag, pack in sorted(groups.items()):
        mode, block, style, option = tag
        base = combine(pack.values())
        n = len(pack)
        require(
            n
            == {"calibration": 8, "first": 16, "second": 16, "confirmation": 32}[block],
            "unpaired street",
        )
        other = []
        for rival, paired in groups.items():
            if rival[:2] != tag[:2] or (rival[-1] == "reference") != (
                option == "reference"
            ):
                continue
            require(pack.keys() == paired.keys(), "different seeds")
            if dominates(combine(paired.values()), base):
                other.append("/".join(rival[2:]))
        metrics = counts[tag]
        summary.append(
            [
                *tag,
                n,
                *[
                    metrics[k]
                    for k in (
                        "inside",
                        "casts",
                        "residents",
                        "allSafe",
                        "dead",
                        "fees",
                        "open",
                    )
                ],
                "|".join(sorted(other)),
                *[v for k in AXES for v in base[k]],
            ]
        )
        if option == "reference":
            continue
        for peer in (
            ["reference"] if option == "without" else ["reference", "without"]
        ):
            paired = groups[mode, block, style, peer]
            require(pack.keys() == paired.keys(), "different starts")
            net.append([*tag, peer, n, *contrast(base, combine(paired.values()), n)])
    approaches = [
        [
            "mode",
            "seed",
            "style",
            "priority",
            "at",
            "who",
            "x",
            "y",
            "target",
            "cx",
            "cy",
            "width",
            "z",
            "distance",
        ]
    ]
    for rec in rows:
        q = rec["input"]
        for a in rec["observation"]["approaches"]:
            if a[7] != 5 or a[8] != 0:
                approaches.append([q["mode"], q["seed"], q["style"], q["priority"], *a])
    data = {
        "footprints.csv": table(approaches),
        "residents.csv": table(residents),
        **archive.pack("2A", versions, hist, rows),
        "cases.csv": table(cases),
        "targets.csv": table(casts),
        "groups.csv": table(summary),
        "net.csv": table(net),
        "design.json": encode(town.label(False)),
    }
    meta = {
        "rankEligible": False,
        "grid": decision,
        "runs": len(rows),
        "targets": len(casts) - 1,
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "frontier_town_report.py",
                "draw_report.py",
                "street_report.py",
                "aftermath_audit.py",
                "grid_policy.py",
            )
        },
        "files": {n: sha(b) for n, b in data.items()},
    }
    data["summary.json"] = encode(meta)
    return data


def verify(folder=PUBLIC):
    files = render(*archive.restore(folder, "2A"))
    require(
        set(files) == {p.name for p in folder.iterdir()}
        and all((folder / n).read_bytes() == v for n, v in files.items()),
        "different preventive care",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        root, where = a.generate
        require(
            not where.exists() and not where.resolve().is_relative_to(ROOT),
            "fresh report required",
        )
        data = render(*raw(root))
        for k, v in data.items():
            write(where / k, v)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.verify)
    print(result["runs"], result["grid"])
