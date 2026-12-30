"""Small view of exact study inputs. Only names are shared with the published ranking."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.mine_groups import CUES, PARTIES, PUBLIC
from strength.road_overview import NAMES
from strength.storage import ROOT

SOURCE = ROOT / "strength/weight-preview/goldwarren.html"
PAGE = ROOT / "docs/weight-preview/goldwarren.html"


def questioning(roster, unit):
    folder = ROOT / "docs/work-notes/testimony-20261226"
    profiles = {
        (t["identity"], t["variant"]): int(t["profile"])
        for t in data(folder / "profiles.csv")
    }
    require(profiles.keys() == roster.keys(), "other cohort")
    stages = {}
    for pos in data(folder / "paths.csv"):
        g, k = pos["mode"], pos["location"]
        require(unit[g][k] == int(pos["cost"]), "different route")
        stages.setdefault(g, {})[k] = int(pos["stage"])
    require(
        {g: set(t) for g, t in stages.items()} == {g: set(t) for g, t in unit.items()},
        "unpriced path",
    )
    mapping = [profiles[key] for key in roster]
    stock = json.loads(
        (ROOT / "docs/work-notes/questions-20261226/grants.json").read_bytes()
    )
    labels = {(k[0], k[2]): [status, *pack[:4]] for k, _, status, pack in stock}
    result = {}
    for t in data(folder / "results.csv.gz"):
        j = int(t["profile"])
        target = result.setdefault(t["simbon"] + t["stock"], {}).setdefault(
            t["stage"] + t["plan"], {}
        )
        require(
            j not in target
            and t["rankEligible"] == "False"
            and 0 <= F(t["detained"]) <= F(t["admission"]) <= 1
            and F(t["net"]) == F(t["detained"]) - F(t["ref"]),
            "invalid receipt",
        )
        target[j] = [
            round(float(F(t[field])) * 100, 8)
            for field in (
                "admission",
                "detained",
                "checks",
                "offer",
                "die",
                "react",
                "wind",
                "reused",
            )
        ]
    wanted = {"0one", "0two", "0four"} | {
        str(i) + k
        for values in stages.values()
        for i in values.values()
        for k in ("take", "pass", "returned", "follow")
    }
    require(
        set(result) == {"00", "10", "01", "11"}
        and all(
            set(arm) == wanted and all(set(p) == set(mapping) for p in arm.values())
            for arm in result.values()
        ),
        "incomplete decisions",
    )
    return {
        "actors": mapping,
        "grants": [labels[k] for k in roster],
        "stages": stages,
        "board": result,
    }


def payload():
    lookup = {
        r["身份"]: r["中文名"] or r["英文名"]
        for src in ("本职", "T2-子职")
        for r in data(NAMES / (src + ".csv"))
    }
    roster = {}
    for v in data(PUBLIC / "roster.csv"):
        k = v["identity"]
        if k in lookup:
            name = lookup[k]
        elif v["role"] == "build":
            name = k.removeprefix("build:")
            if "微元素炮台" in name:
                name += (
                    " · 战士二级" if v["variant"] == "Fighter2_turret" else " · 原案"
                )
        else:
            require(k == "Ref", "unlabelled actor")
            name = "普通替补"
        if v["role"] == "subclass":
            name += " · " + k.rsplit("/", 1)[-1]
        rec = (k, v["variant"])
        require(rec not in roster, "repeated identity")
        roster[rec] = [name, k, v["role"], int(v["profile"]), v["variant"]]
    values = {}
    unit = {}
    for x in data(PUBLIC / "routes.csv.gz"):
        subject = roster[x["identity"], x["variant"]]
        require(
            subject[3] == int(x["profile"])
            and x["team"] in PARTIES
            and x["rankEligible"] == "False",
            "invalid actor",
        )
        target = (
            values.setdefault(x["mode"], {})
            .setdefault(x["case"], {})
            .setdefault(x["team"], {})
        )
        unit.setdefault(x["mode"], {})[x["case"]] = int(x["feet"])
        fields = [F(x[k]) for k in CUES]
        require(all(0 <= p <= 1 for p in fields), "probability")
        percentages = [float(p * 100) for p in fields]
        require(
            target.setdefault(subject[3], percentages) == percentages,
            "over-compressed choice",
        )
    profiles = {v[3] for v in roster.values()}
    require(
        len(roster) == 566
        and len(profiles) == 80
        and all(
            len(v) == 6
            and all(
                set(c) == set(PARTIES) and all(set(t) == profiles for t in c.values())
                for c in v.values()
            )
            for v in values.values()
        ),
        "partial options",
    )
    return {
        "profiles": list(roster.values()),
        "charts": values,
        "feet": unit,
        "fields": list(CUES),
        "talk": questioning(roster, unit),
    }


def render():
    s = SOURCE.read_text()
    require(s.count("@@DATA@@") == 1, "source")
    return s.replace(
        "@@DATA@@",
        json.dumps(payload(), separators=(",", ":"), ensure_ascii=False).replace(
            "<", "\\u003c"
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "old comparison")
