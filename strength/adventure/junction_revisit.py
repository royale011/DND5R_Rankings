"""One more visit after an H8 withdrawal? Check time, not success.

We retain the actual terminal journey. No spare resource, permission,
hostage location or second success is credited to the party.
"""

import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import captive_report
from . import mouth_report as evidence
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .turn_tables import dose
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/junction-20261223"
H = 3600
LIMIT = 72 * H
TRAIL = 6000
ROAD = 4 * H
TRIP = TRAIL * 2 + ROAD
QUEST = "/adventureData/0/data/1/entries/7/entries/4/entries/"
EDITION = "h8-second-approach-time-v1"


def facts():
    return {
        "schema": EDITION,
        "rankEligible": False,
        "scoresWritten": False,
        "parent": sha((evidence.PUBLIC / "evidence.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "clock": sha(Path(__file__).with_name("wagon_rules.mjs").read_bytes()),
        "source": {
            QUEST + p: digest(read("adventure/adventure-pabtso.json", QUEST + p))
            for p in (
                "7/entries/4",
                "7/entries/5",
                "7/entries/6",
                "7/entries/9",
                "9/entries/7",
            )
        },
    }


def timing(last, eight, cut):
    # Four elapsed hours to town. Another four consume the rest of
    # today's 8-hour allowance on a return to the fork. At that point
    # ignore actual delays, watch costs and danger to get a lower bound.
    require(last <= eight and eight + ROAD <= cut <= LIMIT, "impossible camp")
    direct = eight + TRIP
    via = max(last + 16 * H, cut + ROAD) + 8 * H + TRIP
    return direct, via


def interval(v, x):
    require(
        digest(x) == v["archive"]
        and not x["delivered"]
        and int(v["openHostage"])
        and int(v["safe"]) <= 4
        and x["parley"] == "returned-from-base",
        "changed journey",
    )
    fork, village = x["legs"][-2:]
    require(
        (fork["from"], fork["to"], fork["seconds"]) == ("threshold", "junction", TRAIL)
        and (village["from"], village["to"], village["seconds"])
        == ("junction", "village", ROAD),
        "different route",
    )
    rest = x["rest"][-1]
    site, begin, end, _, party = rest
    paid = bool(x["cargo"] and x["cargo"] <= int(v["entry"]))
    stayed = site == "junction" and fork["at"] <= begin and end <= village["at"] - ROAD
    fit = sum(p[0] > 0 and not p[1] for p in party) if stayed else 0
    allHere = (
        fit == 4
        and len(party) == len(x["crew"]) == 4
        and all(p[0] in fork["roster"] for p in x["crew"])
    )
    guide = x["guide"]
    require(
        not guide["dead"]
        and not guide["rescuedAt"]
        and guide["at"] == "h6"
        and any(t["type"] == "terms" for t in x["trace"])
        and x["trace"][0]["signs"]["hostage"],
        "wrong commission",
    )
    base = {
        k: v[k]
        for k in (
            "study",
            "group",
            "leaf",
            "seed",
            "level",
            "grid",
            "side",
            "face",
            "mode",
            "life",
            "cut",
            "signed",
        )
    }
    early = late = direct = via = ""
    if stayed:
        require(
            end - begin in (8 * H, 10 * H)
            and village["spent"] == ROAD
            and fork["spent"] + ROAD > 8 * H,
            "incorrect travel debt",
        )
        early, late = timing(begin + 8 * H, end, x["cut"])
        direct = LIMIT - early
        via = LIMIT - late
    assessed = bool(paid and allHere and direct > 0)
    return base | {
        "prior": int(paid),
        "fork": fork["at"],
        "marched": fork["spent"],
        "restHere": int(stayed),
        "began": begin if stayed else "",
        "ready": end if stayed else "",
        "capable": fit if stayed else "",
        "allFour": int(allHere),
        "directAt": early,
        "viaAt": late,
        "directLeft": direct,
        "viaLeft": via,
        "past": digest({key: value for key, value in x.items() if key != "q"}),
        "window": int(assessed),
        "viaPossible": int(assessed and via > 0),
        "remaining": json.dumps(party if stayed else [], separators=(",", ":")),
        "stock": json.dumps(
            x["trace"][-1]["stock"], sort_keys=True, separators=(",", ":")
        ),
        "archive": v["archive"],
    }


def collect(home):
    raw = load(home, "verified")
    ids = {(c["group"], c["leaf"]): c["version"] for c in raw["cases"]}
    selected = [
        v
        for v in evidence.rows("records")
        if v["mode"] != "follow"
        and v["end"] == "returned-from-base"
        and v["study"] == "base"
    ]
    result = []
    cache = {}
    for v in selected:
        g, k = v["group"], v["leaf"]
        if (g, k) not in cache:
            path = home / "results" / g / ids[g, k] / (k + ".gz")
            cache[g, k] = json.loads(gzip.decompress(path.read_bytes()))
        result.append(interval(v, cache[g, k][v["mode"]]))
    return result


def totals(rows):
    groups = defaultdict(Counter)
    for t in rows:
        k = (t["level"], t["grid"], t["side"], t["mode"])
        w = dose(t["face"])
        q = groups[k]
        q["reached"] += w
        for key in ("restHere", "prior", "allFour", "window", "viaPossible"):
            q[key] += w * int(t[key])
        if int(t["window"]):
            for kind in ("directLeft", "viaLeft"):
                v = int(t[kind])
                q[kind + "Min"] = min(q.get(kind + "Min", v), v)
                q[kind + "Max"] = max(q.get(kind + "Max", v), v)
    return [
        dict(
            level=l,
            grid=g,
            side=s,
            mode=m,
            **{
                k: t.get(k, 0 if not k.endswith(("Min", "Max")) else "")
                for k in (
                    "reached",
                    "restHere",
                    "prior",
                    "allFour",
                    "window",
                    "viaPossible",
                    "directLeftMin",
                    "directLeftMax",
                    "viaLeftMin",
                    "viaLeftMax",
                )
            },
        )
        for (l, g, s, m), t in sorted(groups.items())
    ]


def effect(rows):
    # Leave common continuations untouched. Only vary the unconfirmed
    # escort on newly available routes, never the previous cargo.
    present = {
        (t["level"], t["grid"], t["side"], t["leaf"], t["past"], t["mode"]): dose(
            t["face"]
        )
        for t in rows
        if int(t["window"])
    }
    out = []
    for c in evidence.rows("changes"):
        if (
            c["batch"] != "main"
            or c["part"] != "all"
            or (c["mode"], c["other"])
            not in (
                ("listen", "noise"),
                ("listen", "follow"),
                ("correct", "react"),
                ("correct", "listen"),
            )
        ):
            continue
        l, g, a, b = (c[t] for t in ("level", "grid", "mode", "other"))
        counts = Counter()
        for (lv, grid, s, k, past, arm), w in present.items():
            if lv != l or grid != g or arm not in (a, b):
                continue
            if (lv, g, s, k, past, b if arm == a else a) in present:
                if arm == a:
                    counts["shared" + s] += w
                continue
            counts[("first" if arm == a else "second") + s] += w
        low = counts["firstref"] + counts["secondfull"]
        high = counts["firstfull"] + counts["secondref"]
        gap = F(c["delta"])
        out.append(
            {
                "level": l,
                "grid": g,
                "mode": a,
                "other": b,
                **{
                    k: counts[k]
                    for k in (
                        "sharedfull",
                        "sharedref",
                        "firstfull",
                        "firstref",
                        "secondfull",
                        "secondref",
                    )
                },
                "confirmedDelta": gap,
                "minus": gap - F(25) * low / int(c["n"]),
                "plus": gap + F(25) * high / int(c["n"]),
            }
        )
    return out


def verified(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    manifest = h.pop("tables")
    require(
        h == facts()
        and len(manifest) == 3
        and {x[0] for x in manifest}
        == {"routes.csv.gz", "clock.csv", "sensitivity.csv"},
        "different junction",
    )
    for name, n, code in manifest:
        require(
            sha((folder / name).read_bytes()) == code
            and len(captive_report.data(folder / name)) == n > 0,
            "stale " + name,
        )
    return h


def emit(home, out):
    require(
        not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (home, out)),
        "external only",
    )
    evidence.verified()
    rows = collect(home)
    out.mkdir(parents=True)
    h = facts()
    h["tables"] = [
        save(out, "routes", rows, compress=True),
        save(out, "clock", totals(rows)),
        save(out, "sensitivity", effect(rows)),
    ]
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verified(out)
    print(len(rows), len(totals(rows)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
