"""Extract the two existing life-domain rotations. Never reconstruct an encounter or roll."""

import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from gap_records import DIST, need, read, sha

ROLES = ("Ref", "Cleric/Life Domain/XPHB", "Cleric")


def digest(x):
    return hashlib.sha256(
        json.dumps(
            x, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


def pull(folder, j):
    return json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))


def credit(z):
    post = z.get("post")
    delivered = z["summary"]["delivered"]
    if post:
        need(
            not delivered and {post[5], post[6]} <= set(post[7]),
            "unearned second receipt",
        )
        delivered = post[8]["delivered"]
    return delivered * 20


def inspect(fst, extra):
    if not extra:
        return credit(fst)
    need(
        not fst["summary"]["acquired"] and extra["spot"] == fst["summary"],
        "not a retry",
    )
    if "cases" not in extra:
        need(extra["recovered"][5] in ("dead", "expiry"), "missing day")
        return 0
    paths = extra["cases"]
    need(len(paths) in (1, 20), "unweighted check")
    return sum(credit(c["exit"]) if c["exit"] else 0 for c in paths) // len(paths)


def assemble(notes, crew, blast, again, dest):
    docs = notes / "life-20261230"
    station = read(docs / "triage.json")
    giant = read(docs / "shaft-retry.json")
    ca = read(crew / "accepted.json")
    sa = read(blast / "accepted.json")
    ea = read(again / "complete.json")
    profile = read(crew / "binding.json")
    need(
        not any(
            x.get("eligible") or x.get("smoke") for x in (ca, sa, ea, station, giant)
        ),
        "not a comparison",
    )
    need(
        ca["seal"]
        == sa["link"]
        == station["inputs"][-1]
        == profile["seal"]
        == digest(profile["control"])
        and digest(profile["meta"]) == profile["control"]["cards"],
        "treatment mismatch",
    )
    need(
        ea["prior"] == giant["old"] == digest(sa["evidence"])
        and digest(ea["records"]) == giant["new"],
        "changed withdrawal",
    )
    receipts = {j: code for _, _, data in ca["jobs"] for j, code in data}
    doors = dict(sa["evidence"])
    retries = dict(ea["records"])
    need(
        set(receipts) == set(doors) == set(range(572))
        and retries.keys() <= doors.keys(),
        "missing receipts",
    )
    records = []
    groups = Counter()
    totals = Counter()
    checklist = []
    for j in range(572):
        x = pull(crew, j)
        num, case, rows, events = x["batch"]
        need(
            num == j
            and len(events) == len(rows) == 68
            and x["proof"] == receipts[j] == digest(x["batch"])
            and case == profile["meta"]["world"][j],
            "wrong actors",
        )
        seed, slot, partners = profile["meta"]["opening"][j]
        need(
            seed == case[0]
            and slot == case[1].index(0)
            and partners[slot] is None
            and len(set(case[2])) == 3,
            "wrong position",
        )
        trio = sorted(case[2])
        need(sorted(q.split(":")[0] for q in partners if q) == trio, "not this team")
        landing = pull(blast, j)
        need(
            landing[:2] == [j, receipts[j]] and digest(landing) == doors[j],
            "wrong match",
        )
        if j in retries:
            later = pull(again, j)
            need(
                later[:2] == landing[:2]
                and digest(later) == retries[j]
                and len(later[-1]) == 34
                and all(
                    a[:3] == b[:3] for a, b in zip(later[2], landing[2], strict=True)
                ),
                "wrong masks",
            )
            visits = [q[-1] for q in later[2]]
        else:
            visits = [None] * 34
        states = {
            tuple(x[0]): (x[2], x[3], v)
            for x, v in zip(landing[2], visits, strict=True)
        }
        need(len(states) == 34, "duplicate exits")
        batch = 1 + j // 286
        parity = {}
        pay = Counter()
        mass = Counter()
        seen = set()
        for r in rows:
            role, wid, w, g, t = r[:5]
            k = (g, t, role)
            slot = tuple(r[:5])
            need(
                role in ROLES and slot not in seen and g in DIST and w > 0,
                "bad indexed hand",
            )
            seen.add(slot)
            road, end = r[6]
            detail = end[0] if end else None
            if t == "station":
                finished = end[1][5] if end else 0
                saved = road[0].bit_count()
                score5 = (saved + 9 * finished) * 5
                totals[g, t, role, batch, "delivered"] += finished * w
                totals[g, t, role, batch, "protected"] += saved * w
                stage = (
                    3
                    if finished
                    else 2
                    if detail and detail[1]
                    else 0
                    if end is None
                    else 1
                )
            else:
                proof, v, extra = states.pop(slot)
                need(
                    t == "colossus" and proof == digest(r) and road is None,
                    "not that loadout",
                )
                value = inspect(v, extra)
                score5 = value * 3
                totals[g, t, role, batch, "delivered"] += value * w
                s = v["summary"]
                stage = (
                    0
                    if not s["engine"]
                    else 1
                    if not s["acquired"]
                    else 2
                    if not s["pieceOut"]
                    else 3
                    if not s["delivered"]
                    else 4
                )
            if role == "Ref":
                parity[g, t] = stage
            mass[k] += w
            pay[k] += w * score5
        need(
            not states and len(mass) == 12 and set(mass.values()) == {10**12},
            "card shares",
        )
        checklist.append((j, receipts[j], doors[j], retries.get(j)))
        for g in DIST:
            for d in ("station", "colossus"):
                groups[g, d, batch] += 1
                records.append(
                    [j, g, d, trio, parity[g, d], *[pay[g, d, n] for n in ROLES]]
                )
    checked = Counter()
    for arm, g, t, n, b, x in station["totals"]:
        if arm == "care" and b != "all" and t == "station":
            for metric in ("protected", "delivered"):
                need(totals[g, t, n, int(b), metric] == x[metric], "wrong local scores")
                checked[t] += 1
    for g, n, b, x in giant["rows"]:
        if b != "all":
            need(
                totals[g, "colossus", n, int(b), "delivered"] == x["delivered"],
                "wrong target",
            )
            checked["colossus"] += 1
    need(
        len(groups) == 8
        and set(groups.values()) == {286}
        and checked == dict(station=24, colossus=12),
        "scope",
    )
    body = dict(
        formal=False,
        receipts=digest(checklist),
        crew=ca["seal"],
        mass=60 * 10**12,
        roles=ROLES,
        checks=checked,
        inputs={k: sha(docs / k) for k in ("triage.json", "shaft-retry.json")},
        columns=[
            "index",
            "grid",
            "task",
            "trio",
            "prior_node",
            "ref",
            "life",
            "cleric",
        ],
        data=records,
    )
    with dest.open("x", encoding="utf-8") as out:
        out.write(json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n")
    print("read", len(records), checked, sha(dest))


if __name__ == "__main__":
    assemble(*(Path(s) for s in sys.argv[1:]))
