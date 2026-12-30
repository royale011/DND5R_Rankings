"""Use existing regular policy and the currently observed party. No score or future statements."""

import gzip
import json
import os
import sys
from collections import Counter
from pathlib import Path

from fork_options import junction, planning, verify

from strength.adventure import convoy_policy as policy
from strength.adventure import wagon_edition
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

close = os.environ.get("LIFE_FORK") == "close"
p = Path(os.environ["LC"])
route = Path(sys.argv[1]) if len(sys.argv) > 1 else p / "crossing-2"
out = p / (route.name + "-plans")
out.mkdir(exist_ok=True)
tallies = {}
authority = json.loads(Path("strength/adventure/wagon_sources.json").read_bytes())
require(wagon_edition.sources() == authority, "wagon source mismatch")
for j in range(572):
    originals = (p / "road-2" / f"{j}.gz").read_bytes()
    raw = (route / f"{j}.gz").read_bytes()
    plans = []
    for a, x in zip(
        json.loads(gzip.decompress(originals))["rows"],
        json.loads(gzip.decompress(raw)),
        strict=True,
    ):
        role, grid, book = a["role"], a["ruler"], a["edition"]
        k = book + "-" + grid + "-" + role
        t = tallies.setdefault(k, Counter())
        require(
            (x["won"] == (a["result"] == "road-clear"))
            and x["at"] == a["now"] - a["arrival"],
            "lost continuity",
        )
        ask = None
        if not x["won"]:
            mode = "robbed"
            reason = "lost"
            require(not x["restData"] and all(r[3] for r in a["after"]), "lost record")
            require(
                len(x["immobile"]) == 4 and len(x["recovery"]) == 4,
                "missing lost recovery",
            )
            for start, period, usage in zip(
                a["after"], x["immobile"], x["recovery"], strict=True
            ):
                require(
                    start[0] == period[0] == usage[0]
                    and period[1] == start[3] - 3600 <= period[2] == a["now"] + 6
                    and period[3] == period[2] + 3600,
                    "short rest without KO",
                )
                require(
                    usage[3][:2] == [1, 1]
                    and len(usage[4]) == 1
                    and usage[5][1] == 0
                    and usage[5][0]
                    == min(
                        a["before"][int(start[0][-1])][1],
                        1 + max(1, usage[4][0] + usage[2]),
                    ),
                    "KO bill",
                )
        else:
            pre = x["pre"]
            if close:
                verify(a, [pre] + ([x["rested"]] if "rested" in x else []))
            early = junction(pre, close)
            require(x["initial"] == early, "different program")
            require(pre["at"] == x["events"][-1][0] or x.get("rested"), "clock")
            if early == "deliver":
                require(not x["restData"] and "rested" not in x, "observed future")
                mode, reason = early, "together"
            else:
                require(
                    early == "short"
                    and x["rested"]["at"] - pre["at"] == 3600
                    and len(x["restData"]) == 4,
                    "short rest",
                )
                for before, rec, after in zip(
                    pre["members"], x["restData"], x["rested"]["members"], strict=True
                ):
                    who, faces, mod, was, rolls, now = rec
                    require(
                        who == before["id"] == after["id"]
                        and was == [before["hp"], before["hd"], before["slots"]]
                        and now == [after["hp"], after["hd"], after["slots"]],
                        "recovery chronology",
                    )
                    require(
                        len(rolls)
                        == int(was[1] > 0 and was[0] + 2 < after["max"])
                        == was[1] - now[1]
                        and all(1 <= n <= faces for n in rolls),
                        "HD spent",
                    )
                    require(
                        now[0]
                        == min(
                            before["max"], was[0] + sum(max(1, r + mod) for r in rolls)
                        ),
                        "unpaid HP",
                    )
                    if a["picks"][int(who[-1])].startswith("Ref:"):
                        require(faces == 8 and mod == 2, "false reserve")
                fork = planning(x["rested"], x["sheet"], close)
                baseline = junction(x["rested"], close)
                require(baseline == x["route"], "rested choice")
                choice, reason = policy.decide(fork, baseline)
                mode = choice
                if reason == "split":
                    ask = choice
                    mode = "split"
                    require(
                        any(v.heal for v in fork.people if v.name != ask),
                        "all rescuers left",
                    )
                    t["driver-" + a["picks"][int(ask[-1])].split(":")[0]] += 1
        t[mode] += 1
        plans.append(
            dict(
                index=j,
                role=role,
                grid=grid,
                book=book,
                mode=mode,
                reason=reason,
                driver=ask,
                initial=digest(a),
                after=digest(x),
            )
        )
    require(len(plans) == 8, "unmatched opening")
    (out / f"{j}.json").write_bytes(encode(plans))
for k, v in tallies.items():
    print(
        k,
        {m: n for m, n in v.items() if not m.startswith("driver-")},
        v["driver-Cleric"],
    )
(out / "counts.json").write_bytes(encode(tallies))
