"""Contrasts only. A team out of actions, a stopped program and a confirmed death are distinct."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import draw_cove_report as cove
from . import grid_policy as grid
from . import joined_archive as archive
from . import joined_report as hall
from . import joined_tail_report as after
from . import split_boundary as split
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode

PUBLIC = hall.PUBLIC.parent / "joined-limits-20261215"


def may_close(*, active, unsettled, threat, independent, delayed):
    """Only a proposed end of this continuous attempt. No survival claim."""
    require(
        type(active) is int
        and 0 <= active <= 4
        and all(type(x) is bool for x in (unsettled, threat, independent, delayed)),
        "unknown end condition",
    )
    return active == 0 and threat and not (unsettled or independent or delayed)


def rows(p):
    with p.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def catalogue(p):
    meta = json.loads((p / "summary.json").read_bytes())
    for f, v in meta["outputs" if p == cove.PUBLIC else "files"].items():
        require(sha((p / f).read_bytes()) == v, "changed " + f)
    return meta


def spare():
    # These are necessary resources for specific spells, never a rescue.
    paths = archive.restore(hall.PUBLIC, lambda q: q["variant"] in ("follow", "swift"))[
        1
    ]
    result = []
    for x in paths:
        q, r = x["input"], x["observation"]
        who = r["end"]
        W, C = who[:2]
        stable = all(p[3] or p[4] for p in who)
        if not stable or all(t[3] for t in who) or r["views"][-1]["cleared"]:
            continue
        require(
            not r["gap"]
            and not r["views"][-1]["paused"]
            and not (r["dragon"]["alive"] and r["dragon"]["bonds"] == "unbound"),
            "pending source",
        )
        wizard = bool(W[4] and W[7][8] and "Wish" in r["begin"]["prepared"][0])
        cleric = bool(
            C[4]
            and C[1] == "Cleric"
            and "Raise Dead" in r["begin"]["prepared"][1]
            and not any(
                e["kind"] == "return-attempt" and e["route"] == "intervention"
                for e in r["events"]
            )
        )
        result.append(
            {
                "grid": q["mode"],
                "seed": q["seed"],
                "variant": q["variant"],
                "seat": "Ref" if q["control"] else "Cleric",
                "settledAt": r["now"],
                "stable": sum(t[4] for t in who),
                "dragonDead": int(not r["dragon"]["alive"]),
                "wizard9": int(wizard),
                "clericFeatureUnused": int(cleric),
                "oneOfThese": int(wizard or cleric),
            }
        )
    return result


def chamber():
    extra = {
        (r["grid"], r["seed"], r["variant"]): r
        for r in rows(after.PUBLIC / "cases.csv")
        if r["duration"] == "14460" and r["willing"] == "1"
    }
    pairs = defaultdict(dict)
    for r in rows(hall.PUBLIC / "cases.csv"):
        down = int(r["noActive"])
        awake = int(r["positive"])
        living = int(r["alive"])
        require(
            down == int(not awake) and living == int(r["stable"]) + awake,
            "outstanding death save",
        )
        # No source-faithful disposition is assumed. The two extremes
        # differ ONLY at a surviving, completely inactive, contested stop.
        end = may_close(
            active=awake,
            unsettled=bool(r["gap"] or r["stop"] == "observation"),
            threat=bool(int(r["totalThreat"])),
            independent=bool(int(r["stillFree"])),
            delayed=bool(int(r["waitEligible"])),
        )
        field, cap = int(r["low"]), int(r["high"])
        safe = int(r["lowWithWatch"])
        if int(r["pendingDelivery"]):
            require(r["seat"] == "Cleric", "missed reference return")
            a = extra.pop((r["grid"], r["seed"], r["variant"]))
            safe = int(a["conditional"])
        require(
            field <= safe <= cap and (not end or safe == field),
            "changed confirmed credit",
        )
        index = r["panel"], r["grid"], r["variant"], r["seed"]
        require(r["seat"] not in pairs[index], "duplicate team")
        pairs[index][r["seat"]] = (
            field,
            cap,
            field if end else cap,
            safe,
            int(end and living > 0),
            int(r["openWithoutThreat"]),
            int(r["allDead"]),
        )
    require(not extra, "orphaned return")
    groups = defaultdict(Counter)
    for (panel, mode, variant, _), entries in pairs.items():
        require(set(entries) == {"Cleric", "Ref"}, "unpaired opening")
        (lo, hi, short, safe, stop, quiet, dead), (
            other,
            high,
            limited,
            conditional,
            refstop,
            refquiet,
            refdead,
        ) = (entries["Cleric"], entries["Ref"])
        groups[panel, mode, variant].update(
            n=1,
            current=lo - other,
            lower=lo - high,
            upper=hi - other,
            attemptLow=lo - limited,
            attemptHigh=short - other,
            conditionalNet=safe - conditional,
            exposed=stop,
            refExposed=refstop,
            secureWait=quiet,
            refSecureWait=refquiet,
            dead=dead,
            refDead=refdead,
        )
    require(all(g["n"] == 64 for g in groups.values()), "incomplete denominator")
    return [
        dict(panel=panel, grid=m, variant=v, **r)
        for (panel, m, v), r in sorted(groups.items())
    ]


def outside():
    # Use the corrected rolls and the actual watch. This deliberately does
    # not splice the earlier split-party intervention into these new cases.
    series = cove.original.restore(cove.PUBLIC)
    groups = defaultdict(Counter)
    tracks = []
    for m in grid.MODES:
        cases = series[m + "-0-1"]
        for r in cases:
            require(
                m == r["mode"] and r["roster"] == ["Wizard", "Guard", "Bard", "Guide"],
                "different example",
            )
            plan = r["battle"]["strategy"]
            group = groups[m, plan]
            group.update(n=1)
            if cove.original.outcome(r) != "stable":
                continue
            outside = split.external(r)
            active = sum(s[2] > 0 and not s[3] for s in r["slots"])
            require(
                active == len(outside)
                and len(r["slots"]) == 4
                and r["battle"]["combat"]["final"][4][1] > 0,
                "unknown crew",
            )
            cut = may_close(
                active=active,
                unsettled=False,
                threat=True,
                independent=False,
                delayed=False,
            )
            route = split.screen(r, m)
            require(cut == (route is not None), "split is not a full loss")
            room = bool(route and route[8] and route[11])
            tracks.append(
                {
                    "grid": m,
                    "plan": plan,
                    "seed": r["seed"],
                    "standingOutside": active,
                    "allInactive": int(cut),
                    "conditionalSoloSlot": int(room),
                }
            )
            group.update(
                local=1,
                activeOutside=int(active > 0),
                noActive=int(cut),
                conditionalSoloSlot=int(room),
            )
    require(all(g["n"] == 128 for g in groups.values()), "incomplete 2D group")
    return tracks, [dict(grid=m, plan=p, **r) for (m, p), r in sorted(groups.items())]


def render():
    titles = [hall.PUBLIC, after.PUBLIC, cove.PUBLIC]
    for p in titles:
        m = catalogue(p)
        require(m.get("rankEligible") is False, "unexpected score source")
    tracks, counts = outside()
    data = {
        "contrasts.csv": hall.csv(chamber()),
        "remaining.csv": hall.csv(spare()),
        "coast.csv": hall.csv(tracks),
        "outside.csv": hall.csv(counts),
    }
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "adopted": False,
            "inputs": {p.name: sha((p / "summary.json").read_bytes()) for p in titles},
            "files": {k: sha(v) for k, v in data.items()},
            "check": sha((HERE / "joined_limits.py").read_bytes()),
        }
    )
    return data


def verify():
    data = render()
    require(
        set(data) == {p.name for p in PUBLIC.iterdir()}
        and all((PUBLIC / n).read_bytes() == v for n, v in data.items()),
        "changed limits",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path)
    a = p.parse_args()
    if a.generate:
        require(
            not a.generate.exists() and not a.generate.resolve().is_relative_to(ROOT),
            "external output required",
        )
        for n, v in render().items():
            write(a.generate / n, v)
    else:
        print(verify()["adopted"])
