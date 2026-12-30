"""Export bounded aggregate evidence, never the raw plays or an official rank."""

import json
import os
import re
from pathlib import Path

from acid_check import references

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def build(base, posts, slope):
    def read(p):
        return json.loads(p.read_bytes())

    def post(label):
        return read(posts / (label + "-report.json"))

    first = read(base / "acid-road.json")
    frames = read(posts / "area-posts.json")
    route = read(base / "road.json")
    require(
        frames["earlier"] == digest(first) and not route["rankEligible"], "stale road"
    )
    trail = dict(
        eligible=False,
        acid=first,
        after=frames,
        contact=read(base / "contact.json"),
        road={k: v for k, v in route.items() if k != "example"},
        choices=read(base / "history-first/near-travel/links.json"),
        travel=post("travel"),
        meet=post("return-one"),
        again=post("revisit"),
        equal=post("symmetric"),
    )
    require(
        all(
            trail[a][field] == digest(trail[b])
            for a, b, field in [
                ("meet", "travel", "source"),
                ("again", "meet", "parent"),
                ("equal", "again", "parent"),
            ]
        ),
        "mixed continuation",
    )
    west = dict(
        eligible=False,
        ledger=read(slope / "lantern-report.json"),
        effect=read(slope / "area-slope.json"),
        geometry=read(slope / "geometry-final.json"),
        light=read(slope / "light-control.json"),
    )
    require(
        west["ledger"]["parent"] == digest(trail["equal"])
        and west["effect"]["parent"] == digest(west["ledger"])
        and west["effect"]["geometry"] == digest(west["geometry"]),
        "changed west",
    )
    cover = read(slope / "shelter-pooled.json")
    require(cover["predecessor"] == digest(west["ledger"]), "wrong branch")
    for data in (first, frames, west["effect"], west["geometry"], cover):
        require(
            data["eligible"] is False
            and data["primary"] == "square"
            and not data["quarantined"],
            "re-audit selected geometry",
        )
    require(
        first["sources"]
        == frames["sources"]
        == west["effect"]["sources"]
        == references(),
        "changed print",
    )
    raw = digest(cover)
    groups = cover.pop("groups")
    export = dict(trail=trail, west=west, shelter=dict(proof=raw, **cover))
    for mode in ("ranged", "close"):
        export[mode] = dict(eligible=False, groups=[v for v in groups if v[0] == mode])
    require(
        export["ranged"]["groups"] + export["close"]["groups"] == groups,
        "different order",
    )
    return export


if __name__ == "__main__":
    base = Path(os.environ["LC"])
    out = base / "area-public"
    data = build(base, Path(os.environ["WATCH_WORK"]), Path(os.environ["RIDGE"]))
    out.mkdir()
    for k, v in data.items():
        s = encode(v)
        require(
            not re.search(
                rb'(?i)(?:"(?:[a-z]:)?[/\\\\]|[a-z]+://|private|homebrews|api[_-]?key|bearer\s)',
                s,
            ),
            "local material",
        )
        print(k, len(s), digest(v))
        (out / ("area-" + k + ".json")).write_bytes(s + b"\n")
