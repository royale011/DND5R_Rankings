"""Independent checks of the transition chain. Nothing here awards a complete day."""

import csv
import gzip
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from fork_options import planning

from strength.adventure import convoy_policy as policy
from strength.adventure.chain_catalog import require
from strength.adventure.mission_registry import current
from strength.adventure.validation import digest, encode

p = Path(os.environ["LC"])
ld = p / "level-one"
cohort = json.loads((p / "full-queue.json").read_bytes())
sheets = json.loads((ld / (ld / "address").read_text() / "packet.json").read_bytes())
control = sheets["control"]
ref = control["sourceId"]


def read(d, j):
    return json.loads(gzip.decompress((p / d / f"{j}.gz").read_bytes()))


def check(actual, after, q):
    if q["mode"] not in {"split", "deliver"}:
        require(actual is None, "early receipt")
        return False
    r = actual
    require(
        r["confirmed"] is True and r["signatures"] == 1 and r["witness"] == "e4",
        "no receipt",
    )
    require(
        r["site"]["holder"] == "barthen"
        and r["goods"]["holder"] == r["site"]["id"] == "supply-wagon"
        and r["goods"]["id"] == "provisions"
        and r["site"]["at"] == r["goods"]["at"] == "village",
        "cargo not physically delivered",
    )
    require(
        r["depart"] == after["end"]
        and r["arrival"] == r["depart"] + 14400
        and r["enters"] == r["depart"] + 60
        and r["finish"] == r["intake"] + 600
        and r["intake"] == r["arrival"]
        and r["finish"] <= 21600,
        "invalid business hour",
    )
    require(
        r["driver"] in r["team"]
        and len(r["team"]) == (1 if q["mode"] == "split" else 4),
        "no crew",
    )
    if q["mode"] == "split":
        require(
            r["driver"] == q["driver"]
            and r["driver"]
            in policy.candidates(
                planning(
                    after["rested"],
                    after["sheet"],
                    os.environ.get("LIFE_FORK") == "close",
                ),
                "regular",
            ),
            "bad assignment",
        )
    return True


totals = defaultdict(Counter)
traits = Counter()
record = []
basecase = None
for j in range(572):
    z = read("road-2", j)["rows"]
    obs = read("crossing-2", j)
    ships = read("intake-2", j)
    assert len(z) == len(obs) == len(ships) == 8
    assert len({(r["edition"], r["ruler"], r["role"]) for r in z}) == 8
    for index, (r, t, v) in enumerate(zip(z, obs, ships, strict=True)):
        party = r["picks"]
        seed, positions, trio = cohort["openings"][j]
        require(
            r["seed"] == seed
            and positions[r["slot"]] == 0
            and [s.split(":")[0] for s in party]
            == [trio[n - 1] if n else r["role"] for n in positions],
            "position",
        )
        require(
            z[index ^ 1]["seed"] == seed
            and all(
                z[index ^ 1]["picks"][k] == s
                for k, s in enumerate(party)
                if k != r["slot"]
            ),
            "companion changed",
        )
        q = v["q"]
        require(
            (q["index"], q["role"], q["grid"], q["book"])
            == (j, r["role"], r["ruler"], r["edition"])
            and q["initial"] == digest(r)
            and q["after"] == digest(t),
            "receipt association",
        )
        signed = check(v["actual"], t, q)
        roster = [
            sheets["selections"][s] if not s.startswith("Ref:") else control
            for s in party
        ]
        persons = {f"seat{k}": s for k, s in enumerate(roster)}
        balances = {k: list(s["profile"]["slots"]) for k, s in persons.items()}
        own = Counter()
        for when, who, target, spell, via, rank, prior, after, gid, channel in (
            r["bills"] + t["bills"]
        ):
            src = persons[who]
            actor, identity, grant = json.loads(gid)
            require(
                actor == who
                and src["sourceId"] == identity
                and identity != ref
                and grant in src["rules"]
                and via in src["rules"][grant]["families"],
                "unowned payment",
            )
            require(
                any(
                    a["resource"] == spell and a["id"] == grant
                    for a in src["access"]["planner"]["grants"] + src["direct"]
                ),
                "wrong grant",
            )
            require(
                prior == balances[who] and rank == (1 if via == "slot" else None),
                "broken payment",
            )
            if rank:
                balances[who][rank - 1] -= 1
            require(
                after == balances[who] and (not rank or after[0] >= 0), "wrong charge"
            )
            if who == f"seat{r['slot']}":
                own[spell] += 1
            traits[spell] += 1
        require(
            list(balances.values()) == [z[4] for z in r["after"]],
            "wrong closing balance",
        )
        for personal in t.get("recovery", []) + t["restData"]:
            name, faces, mod, before, dice, final = personal
            s = persons[name]["profile"]
            require(
                faces == s["hitDieFaces"]
                and before[2] == balances[name]
                and mod == s["stat"][2],
                "wrong die, resources or CON",
            )
            balances[name] = final[2]
            require(
                0 <= final[1] <= before[1] <= 1
                and all(1 <= value <= faces for value in dice),
                "unbound HD",
            )
        word = own["Healing Word"]
        restored = sum(
            amount[4] > amount[2]
            for rd, sec, actor, action, amount in r["tape"]
            if action == "rescue"
            and actor == f"seat{r['slot']}"
            and amount[1] == "Healing Word"
        )
        require(word == restored, "no effect record")
        for batch in ["all", "one" if j < 286 else "two"]:
            x = totals[r["edition"], r["ruler"], r["role"], batch]
            x.update(
                {
                    "starts": 1,
                    "cleared": int(t["won"]),
                    "arrived": int(signed),
                    "waiting": int(not signed),
                    "slotHealingWords": word,
                    "wordStarts": int(word > 0),
                    "blessStarts": int(own["Bless"] > 0),
                    "rest": int(bool(t["restData"])),
                    "hd": sum(len(z[4]) for z in t["restData"]),
                    q["mode"]: 1,
                    "testedDriving": int(q.get("driver") == f"seat{r['slot']}"),
                }
            )
        record.append(
            [
                j,
                seed,
                r["edition"],
                r["ruler"],
                r["role"],
                r["slot"],
                q["mode"],
                q.get("driver") or "",
                int(t["won"]),
                word,
                int(signed),
                (v["actual"] or {}).get("finish", ""),
                digest(r),
                digest(t),
                digest(v),
            ]
        )
        if j == 0 and index == 0:
            # An example at a fixed index can leave immediately or lose the
            # wagon. Never require, reconstruct or award a rest in that case.
            require(bool(t.get("rested"))==bool(t["restData"]),"missing or phantom rest")
            basecase = [r["picks"], r["slot"], r["bills"], t.get("rested"), v["actual"]]
report = [
    dict(version=k[0], grid=k[1], role=k[2], batch=k[3], **dict(v))
    for k, v in totals.items()
]
for row in report:
    if row["batch"] == "all":
        print(
            row["version"],
            row["grid"],
            row["role"],
            *[
                row[k]
                for k in (
                    "cleared",
                    "arrived",
                    "testedDriving",
                    "wordStarts",
                    "slotHealingWords",
                    "blessStarts",
                    "rest",
                    "hd",
                )
            ],
        )
with (p / "receipt-1a.csv").open("w", encoding="utf-8-sig") as fp:
    writer = csv.writer(fp)
    writer.writerow(
        [
            "开局下标",
            "开局种子",
            "怪物版",
            "量距",
            "参评席身份",
            "席位从零起",
            "当下决定",
            "分队车手",
            "脱离伏击",
            "参评席治愈真言",
            "已签收原车",
            "相对路口秒数",
            "交锋摘要",
            "照料与休整摘要",
            "交付摘要",
        ]
    )
    writer.writerows(record)
(p / "road.json").write_bytes(
    encode(
        dict(
            target=current(1, "1A").signature,
            all=report,
            example=basecase,
            receipts=digest(record),
            cost=traits,
            rankEligible=False,
        )
    )
)
print("bills", sum(traits.values()), len(record))
