"""How many paid journeys remain possible with no care, one round or up to six rounds?"""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import road_care as care
    from . import road_landing as trip
else:
    import road_care as care
    import road_landing as trip

PUBLIC = ROOT / "docs/work-notes/fork-care-20261225"
TAPE = "aid.jsonl.xz"
WATCH = (0, 1, 6)
VARIANTS = ("once", "studied", "linked")


def charge(old, after, steps, pax):
    (before, a), (stamp, b) = old, after
    require(len(a) == len(b) == 4 and stamp == before + 1, "one turn per cycle")
    pay = Counter()
    ledger = Counter()
    for t, helper, name, rank, who, increase in steps:
        require(
            t == stamp
            and helper in pax
            and who
            and set(who) <= set(pax)
            and len(set(who)) == len(who)
            and name
            in (
                "Second Wind",
                "Lay on Hands",
                "Mass Cure Wounds",
                "Heal",
                "Mass Healing Word",
                "Cure Wounds",
                "Healing Word",
            )
            and rank > 0
            and increase >= 0,
            "ineligible aid",
        )
        action = (
            "bonus"
            if name
            in ("Second Wind", "Lay on Hands", "Mass Healing Word", "Healing Word")
            else "action"
        )
        pay[helper, action] += 1
        require(pay[helper, action] == 1, "duplicate action")
        ledger["healed"] += increase
        if name == "Second Wind":
            ledger["wind"] += 1
        elif name == "Lay on Hands":
            ledger["lay"] += rank
        else:
            require(rank <= 6 and name in {v[0] for v in b[helper][17]}, "new spell")
            pay[helper, "spell"] += 1
            require(
                pay[helper, "spell"] == 1 and b[helper][17][-1] == [name, rank],
                "unpaid spell",
            )
            ledger["slots"] += 1
            ledger["ranks"] += rank
    for i, (original, now) in enumerate(zip(a, b, strict=True)):
        require(
            now[:2] == original[:2]
            and now[3] == original[3]
            and now[4] == original[4]
            and now[10:12] == original[10:12]
            and now[13] == original[13]
            and now[2] >= original[2]
            and now[2] <= now[3]
            and now[17][: len(original[17])] == original[17]
            and (i in pax or now == original),
            "unpaid restoration",
        )
        require(
            now[12] - original[12]
            == len(now[17]) - len(original[17])
            == pay[i, "spell"],
            "spell count",
        )
        spell_use = Counter()
        for _, rank in now[17][len(original[17]) :]:
            spell_use[rank - 1] += 1
        require(
            all(
                s - v == spell_use[k]
                for k, (s, v) in enumerate(zip(original[16], now[16], strict=True))
            ),
            "slot changed",
        )
        require(
            original[14] - now[14]
            == sum(
                n for _, op, what, n, *_ in steps if op == i and what == "Lay on Hands"
            )
            and original[15] - now[15]
            == sum(
                n for _, op, what, n, *_ in steps if op == i and what == "Second Wind"
            ),
            "unpaid feature",
        )
    require(
        sum(v[2] - s[2] for s, v in zip(a, b, strict=True)) == ledger["healed"],
        "unexplained HP",
    )
    return ledger


def fold(root, first):
    weighted = defaultdict(Counter)
    seats = defaultdict(Counter)
    checks = defaultdict(Counter)
    with (
        lzma.open(root / TAPE) as stream,
        lzma.open(first / trip.TAPE) as control,
        lzma.open(trip.road.PUBLIC / trip.road.TAPE) as road,
    ):
        for plan in trip.road.engine.replay.model.fresh():
            seed, cases = json.loads(next(stream))
            tag, arrivals = json.loads(next(control))
            start, raw = json.loads(next(road))
            require(tag == start == seed == plan[0], "different departure")
            field = {
                (row[0], row[2]): row
                for row in raw
                if row[3] == "respond" and row[4][5] + row[4][6]
            }
            for (i, h, g, sig, binding, initial, work), (
                ix,
                hand,
                grid,
                pin,
                prior,
            ) in zip(cases, arrivals, strict=True):
                require(
                    (i, h, g, sig, binding) == (ix, hand, grid, pin, digest(prior))
                    and len(work) <= 6,
                    "different aid",
                )
                begin, finish, pax, scroll, owner, locked = prior
                _, _, _, _, _status, early, (result, after), _, _ = field.pop((i, g))
                require(
                    initial[0] == finish
                    and [v[:14] for v in initial[1]] == [u[1] for u in locked]
                    and begin == early[0],
                    "changed payment",
                )
                previous = initial
                costs = Counter()
                sheet = [(initial, Counter())]
                for entries, now in work:
                    costs.update(charge(previous, now, entries, pax))
                    sheet.append((now, costs.copy()))
                    previous = now
                for depth in WATCH:
                    ((tick, roster), spend) = sheet[min(len(work), depth)]
                    current = [
                        begin,
                        tick,
                        pax,
                        scroll,
                        owner,
                        [[u[0], v[:14]] for u, v in zip(locked, roster, strict=True)],
                    ]
                    # Availability is tested after the last aid turn, not by
                    # resetting landing time or treating a recovered ally as fresh.
                    ready = [
                        j for j, v in enumerate(roster) if trip.check(v[:14], False)
                    ]
                    personal = [j for j in ready if roster[j][9] and roster[j][10]]
                    alive = all(v[6] for v in roster)
                    strong = all(v[2] * 2 > v[3] for v in roster)
                    eligible = bool(personal or scroll in ready)
                    possible = alive and eligible
                    who = seats[g, i, depth]
                    who.update(
                        n=1,
                        usable=int(eligible),
                        active=int(alive),
                        full=int(possible),
                        personal=int(bool(personal)),
                        fullNative=int(alive and bool(personal)),
                        strong=int(possible and strong),
                        strongNative=int(strong and alive and bool(personal)),
                        turns=tick - finish,
                        **{
                            k: spend[k]
                            for k in ("healed", "slots", "ranks", "lay", "wind")
                        },
                    )
                    if not possible:
                        continue
                    actor, method = (
                        (min(personal), "slot") if personal else (scroll, "scroll")
                    )
                    for familiarity in VARIANTS:
                        attempt = trip.landing(
                            grid, current, actor, method, seed, familiarity
                        )
                        eta = attempt[0]
                        at = attempt[5] == "on"
                        four = at and attempt[9] > 0
                        unresolved = result == "fallen" and bool(after[2])
                        window = eta < after[0]
                        same = eta == after[0]
                        target = checks[g, depth, familiarity]
                        target.update(
                            n=1,
                            slot=int(bool(personal)),
                            correct=int(at),
                            fourHP=int(four),
                            before=int(four and window),
                            same=int(four and same),
                            later=int(four and eta > after[0]),
                            laterStable=int(four and eta > after[0] and unresolved),
                            strong=int(four and strong),
                            strongNative=int(four and strong and bool(personal)),
                            firstLosses=int(bool(attempt[6])),
                            allWithoutHarm=int(at and not attempt[6]),
                        )
                        weighted[g, depth, familiarity].update(totalLag=eta - begin)
            require(not field, "omitted departures")
        require(
            not stream.read(1) and not control.read(1) and not road.read(1),
            "extra openings",
        )
    base = {(x["grid"], int(x["index"])): x for x in data(first / "arrival.csv")}
    members = []
    for (g, i, n), v in sorted(seats.items()):
        if not n:
            require(
                v["full"] == int(base[g, i]["readyFour"])
                and v["strong"] == int(base[g, i]["strongFour"]),
                "wrong starting ability",
            )
        members.append(dict(grid=g, index=i, depth=n, **v, rankEligible=False))
    profiles = []
    for (grid, depth, arm), t in sorted(checks.items()):
        require(
            t["fourHP"] == t["before"] + t["same"] + t["later"]
            and t["n"]
            == sum(
                x["full"] for x in members if (x["grid"], x["depth"]) == (grid, depth)
            ),
            "unmatched route",
        )
        profiles.append(
            dict(
                grid=grid,
                depth=depth,
                knowledge=arm,
                **t,
                **weighted[grid, depth, arm],
                rankEligible=False,
            )
        )
    return {"care": members, "timing": profiles}


def meta(folder, first):
    return {
        "schema": "no-rest-aid-v1",
        "rankEligible": False,
        "prior": sha((first / "evidence.json").read_bytes()),
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (__file__, care.__file__, trip.__file__, care.sortie_care.__file__),
            )
        },
        "raw": sha((folder / TAPE).read_bytes()),
    }


def publish(raw, out, first):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((raw / f"{j}.json").read_bytes() + b"\n")
    tables = fold(out, first)
    m = meta(out, first)
    m["files"] = [save(out, k, v) for k, v in tables.items()]
    (out / "evidence.json").write_bytes(encode(m) + b"\n")


def verify(root=PUBLIC, first=trip.PUBLIC):
    report = json.loads((root / "evidence.json").read_bytes())
    files = report.pop("files")
    require(report == meta(root, first), "changed route")
    results = fold(root, first)
    for (k, v), (name, n, check) in zip(results.items(), files, strict=True):
        require(
            name.split(".")[0] == k
            and n == len(v)
            and sha((root / name).read_bytes()) == check
            and [{q: str(w) for q, w in row.items()} for row in v] == data(root / name),
            "changed " + k,
        )
    return sum(x["n"] for x in results["care"] if x["depth"] == 0)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
