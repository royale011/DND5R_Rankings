"""Take receipts from a new, unpublished rebuild. Never use a score release for this subject."""

from pathlib import Path
import json, gzip, sys, lzma, sqlite3
from time import perf_counter_ns as tick
from strength.damage.rebuild import verify
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from sheets import SUB
from roster import read


def collect(base, out):
    dmg = base / "damage"
    [clock] = dmg.glob("damage-rebuild-run-*.json")
    meta = read(clock)
    stamp = meta["edition"]
    begin = tick()
    with sqlite3.connect(
        (dmg / "damage.sqlite3").as_uri() + "?mode=ro", uri=True
    ) as db:
        db.row_factory = sqlite3.Row
        rows = [
            dict(q)
            for q in db.execute(
                "select i.identity,i.shelf,c.lane,c.level,q.* from current_cell q join cell c on c.id=q.cell join identity i on i.id=c.who where q.edition=? order by c.lane",
                (stamp,),
            )
        ]
        weights = [
            list(r)
            for r in db.execute(
                "select profile,weight,count(*) from current_fixed where edition=? group by profile,weight order by profile",
                (stamp,),
            )
        ]
    expected = [
        (SUB, "same", 13, lane)
        for lane in (
            "close_burst",
            "close_sustained",
            "close_aoe",
            "ranged_burst",
            "ranged_sustained",
            "ranged_aoe",
        )
    ]
    status = verify(dmg, stamp, expected)
    require(
        status["complete"] and status["fixed_cards"] == 18 and len(rows) == 6,
        "loss of fixed cards",
    )
    span = tick() - begin
    plan = read(dmg / "damage-rebuild-inputs.json")
    require(plan["expected_cells"] == 240, "changed selection")
    guards = [json.loads(r) for r in (base / "guard.ndjson").read_text().splitlines()]
    intervals = []
    for a, b in zip(guards, guards[1:]):
        if a[2]:
            if intervals and intervals[-1][1] == a[0]:
                intervals[-1][1] = b[0]
            else:
                intervals.append([a[0], b[0]])
    n = base / "seat1"
    group = read(n / "profiles.json")
    require(len(group) == len(set(tuple(r[:4]) for r in group)) == 864, "duplicate")
    labels = read(n / "active.json")
    require(
        len(labels) == 20
        and labels[2][2][-1] == "Remarkable Athlete"
        and labels[17][2][-1] == "Survivor",
        "unbound",
    )
    export = dict(
        damageSpec=plan,
        version=stamp,
        algorithm=meta["algorithm"],
        measured=meta["counts"],
        runS=meta["seconds"],
        pause=intervals,
        physical=rows,
        weights=weights,
        status=status,
        verifyNS=span,
        cards=read(n / "times.json"),
        roster=read(base / "insert1/preparation.json"),
        ruleTrace=labels,
        cardProof=digest(group),
        groups=len(group),
        admission=read(base / "gate/result.json"),
        paired=[
            (s, [read(base / folder / s / f"{i}.json")["seal"] for i in range(4)])
            for folder, s in (
                ("kept13", "regular"),
                ("kept13", "lean"),
                ("style13", "defense"),
            )
        ],
        rankEligible=False,
    )
    require(export["paired"][0][1] == export["paired"][1][1], "different histories")
    data = json.loads(gzip.decompress((out / "full.json.gz").read_bytes()))
    first = data["timers"][0]["start"]
    export["pause"] = [[x - first, y - first] for x, y in intervals]
    for timer in data["timers"]:
        timer["start"] -= first
        for v in timer["workers"]:
            for key in ("start", "prepared", "solve", "finished", "closed"):
                v[key] -= first
    export["field"] = data
    dest = out / "records.json.xz"
    dest.write_bytes(lzma.compress(encode(export)))
    print(
        status["signed"],
        span,
        export["runS"],
        sum(b - a for a, b in intervals) / 1e9,
        flush=True,
    )


if __name__ == "__main__":
    collect(*map(Path, sys.argv[1:3]))
