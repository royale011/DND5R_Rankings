"""Denominator-preserving paired starts. These are not point scores or causal attributions."""

import gzip
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def read(p, name, j):
    return json.loads(gzip.decompress((p / name / f"{j}.gz").read_bytes()))


def inspect(r, t, v, a, l, s):
    k = "seat" + str(r["slot"])
    knocked = [z[4][0] for z in r["tape"] if z[3] == "harm" and z[4][-1]]
    wake = [
        (z[2], z[4][0])
        for z in r["tape"]
        if z[3] == "rescue" and z[4][4] > z[4][2] and not z[4][5]
    ]
    mode = v["q"]["mode"]
    driver = v["q"].get("driver")
    movers = [x for x in t.get("rested", {}).get("members", []) if x["id"] != driver]
    methods = {m["support"][0] for m in movers if m.get("support")}
    near = mode == "split" and not any(x["word"] for x in movers)
    require(not near or bool(methods), "no capacity")
    onSpot = bool(l.get("promises"))
    exposed = s["result"].get("stop") == "turn-two" if s.get("result") else False
    if mode == "split":
        require(driver not in a["crew"] and len(a["crew"]) == 3, "invalid handoff")
    return dict(
        mode=mode,
        driver=driver,
        roadKO=bool(knocked),
        subjectKO=k in knocked,
        partnerKO=any(x != k for x in knocked),
        roadHelp=bool(wake),
        otherHelp=any(by != k for by, target in wake),
        ownerHelp=any(by == k for by, target in wake),
        signed=bool(v["actual"] and v["actual"]["confirmed"]),
        robbed=mode == "robbed",
        frontier=a["stop"],
        reached=a["stop"] == "mouth",
        planInClose=near,
        inRange=onSpot,
        atPost=exposed,
        willFight=l.get("request") == "commit",
        forced=exposed and l.get("origin") != "chosen",
        extraOptions=onSpot and not l["atDistance"],
        away=not exposed and a["stop"] == "mouth",
    )


def main():
    root = Path(os.environ["LC"])
    branch = Path(os.environ["PHASE"]) / "near-travel"
    counts = defaultdict(Counter)
    links = defaultdict(Counter)
    change = defaultdict(Counter)
    details = []
    for j in range(572):
        current = read(root, "road-2", j)["rows"]
        require(
            current == read(branch, "road-2", j)["rows"], "changed dice before fork"
        )
        groups = {}
        for kind, home in [("ranged", root), ("near", branch)]:
            inp = [
                read(home, name, j)
                for name in (
                    "crossing-2",
                    "intake-2",
                    "to-entrance-3",
                    "scouting-2",
                    "shots-2",
                )
            ]
            groups[kind] = {}
            for r, t, v, a, l, s in zip(current, *inp, strict=True):
                line = inspect(r, t, v, a, l, s)
                key = r["edition"], r["ruler"], r["role"]
                require(
                    key not in groups[kind] and v["q"]["index"] == j, "duplicate seat"
                )
                groups[kind][key] = line
                for wave in ("all", 1 + j // 286):
                    value = counts[kind, *key, wave]
                    value["starts"] += 1
                    if line["mode"] != "robbed":
                        value[line["mode"]] += 1
                    value.update(
                        {k: int(v) for k, v in line.items() if type(v) is bool}
                    )
                    value["ownDriver"] += int(line["driver"] == "seat" + str(r["slot"]))
                    if line["planInClose"]:
                        value["nearInPlace"] += int(line["inRange"])
                        value["nearAtPost"] += int(line["atPost"])
                        value["nearReach"] += int(line["reached"])
            for (version, grid, owner), c in groups[kind].items():
                if owner != "Cleric":
                    continue
                ref = groups[kind][version, grid, "Ref"]
                for wave in ("all", 1 + j // 286):
                    b = links[kind, version, grid, wave]
                    b["starts"] += 1
                    for col in (
                        "signed",
                        "roadKO",
                        "partnerKO",
                        "robbed",
                        "atPost",
                        "roadHelp",
                    ):
                        b[f"{col}-{int(c[col])}{int(ref[col])}"] += 1
                    if c["signed"] != ref["signed"]:
                        b[
                            "onlyParty-" + ref["mode"]
                            if c["signed"]
                            else "onlyRef-" + c["mode"]
                        ] += 1
        for k, t in groups["ranged"].items():
            near = groups["near"][k]
            require(
                all(
                    t[i] == near[i]
                    for i in ("roadKO", "roadHelp", "partnerKO", "robbed")
                ),
                "unrelated changes",
            )
            a = change[k]
            a[t["mode"] + "-" + near["mode"]] += 1
            a["newSignature"] += int(near["signed"] and not t["signed"])
            a["otherPriority"] += int(t["signed"] and not near["signed"])
            details.append([j, k, t, near])
    output = dict(
        eligible=False,
        openings=572,
        rows=[[*k, dict(v)] for k, v in counts.items()],
        pairs=[[*k, dict(v)] for k, v in links.items()],
        changed=[[*k, dict(v)] for k, v in change.items()],
        source=digest(details),
    )
    require(
        len(details) == 4576
        and all(
            q["starts"] == (572 if k[-1] == "all" else 286)
            for coll in (counts, links)
            for k, q in coll.items()
        ),
        "wrong batch",
    )
    for k, v in counts.items():
        require(
            v["starts"]
            == sum(v[n] for n in ("robbed", "deliver", "pursue", "regroup", "split")),
            "mode totals",
        )
        require(v["signed"] == v["deliver"] + v["split"], "unsigned receipt")
    for k, v in links.items():
        if k[1:] == ("XMM", "square", "all"):
            print(k, dict(v))
    (branch / "links.json").write_bytes(encode(output))
    (branch / "links.json.gz").write_bytes(gzip.compress(encode(details), mtime=0))


if __name__ == "__main__":
    main()
